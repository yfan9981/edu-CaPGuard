"""Official30 batch boundaries with fake paired units; no model or policy execution."""
import json
import sys
from types import ModuleType

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments import run_robot_all_tasks as batch_runner
from experiments.experiment_group import load_experiment_group
from softwares.verifier import policy_v2, runner_v2


def fake_unit(directory, task_id, *, status='completed', repair=False):
    """Small paired-result fixture shared by current batch-boundary tests."""
    directory.mkdir(parents=True)
    conditions = {}
    if status == 'completed':
        for name in 'ABC':
            (directory/name).mkdir()
            conditions[name] = dict(condition=name, status='completed')
    record = dict(task_id=task_id, status=status, conditions=conditions,
                  generation_invocations=1, repair_invocations=int(repair),
                  execution_invocations=len(conditions))
    (directory/'record.json').write_text(json.dumps(record))
    return record


@pytest.fixture
def reviewed_v2_pack(tmp_path):
    """Synthetic labels/provenance only; no reviewed research pack is produced."""
    group = load_experiment_group()
    tasks = [dict(task_id=member['task_id'], recording_id=member['recording_id'],
        request={'references': []}, should_act=index % 2 == 0, path_covered=False,
        provenance=dict(status='reviewed', reviewer='offline fixture', reference='synthetic test only',
            reviewed_fields=['request', 'should_act', 'path_covered']))
        for index, member in enumerate(group['tasks'])]
    pack = dict(version=batch_runner.TASK_PACK_VERSION, rules_version=policy_v2.RULES_VERSION,
        setup_revision=policy_v2.SETUP_VERSION, group_version=group['version'], tasks=tasks)
    path = tmp_path/'reviewed-fixture.json'
    path.write_text(json.dumps(pack))
    return path, pack


@pytest.fixture
def latest_isolated(monkeypatch):
    sources = {'experiments/latest.py': b'# offline v2 fixture\n'}
    monkeypatch.setattr(batch_runner, 'runtime_sources', lambda: sources.copy())
    monkeypatch.setattr(batch_runner, 'write_source_delta',
                        lambda path, *_args, **_kwargs: path.write_bytes(b'offline v2 sources'))
    for name in ('run_paired_conditions', 'validate_bundle', 'evaluation_inputs'):
        monkeypatch.setattr(batch_runner, name, lambda *_args, **_kwargs: pytest.fail('Legacy path was called'),
                            raising=False)
    validated = []
    validator = ModuleType('softwares.verifier.replay_v2')
    validator.validate_bundle_v2 = lambda path: validated.append(path)
    monkeypatch.setitem(sys.modules, 'softwares.verifier.replay_v2', validator)
    return validated


def test_latest_batch_pairs_all_thirty_with_explicit_new_labels_and_current_versions(
        tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated):
    pack_path, pack = reviewed_v2_pack
    seen = []
    provider = FakeProvider()

    def unit(path, data, task_id, request, bounded, settings, **options):
        index = len(seen)
        expected = pack['tasks'][index]
        assert data['lightweight_rules_revision'] == policy_v2.RULES_VERSION
        assert data['lightweight_setup_revision'] == policy_v2.SETUP_VERSION
        assert request == expected['request']
        assert options == dict(should_act=expected['should_act'], path_covered=expected['path_covered'],
                               repetition_id=batch_runner.BATCH_VERSION+'-01')
        seen.append(task_id)
        bounded([{'role': 'user', 'content': 'initial fixture'}], settings)
        return fake_unit(path, task_id)

    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    root = tmp_path/'latest'
    result = batch_runner.run_batch(root, provider, ModelSettings(), task_pack=pack_path)
    assert result['status'] == 'completed'
    assert seen == [item['task_id'] for item in pack['tasks']]
    assert provider.calls == len(latest_isolated) == 30
    plan = json.loads((root/'plan.json').read_text())
    assert plan['version'] == batch_runner.BATCH_VERSION
    assert plan['scoring_version'] == 'task-checks-v3'
    assert plan['prompt_version'] == policy_v2.PROMPT_VERSION
    assert plan['api_version'] == 19
    assert plan['prompt_version'] == 'candidate-api19-lightweight-v17'
    assert plan['contract_version'] == 'lightweight-verifier-contract-v18'
    assert plan['motion_profile'] == 'tabletop-v10'
    assert plan['repair_feedback_version'] == runner_v2.REPAIR_FEEDBACK_VERSION
    assert plan['task_failure_feedback_version'] is None
    assert plan['rules_version'] == policy_v2.RULES_VERSION
    assert plan['setup_revision'] == policy_v2.SETUP_VERSION
    assert plan['geometry_setup_revision'] == 'lightweight-geometry-v3'
    assert plan['base_geometry_setup_revision'] == 'final30-setup-v2'
    assert plan['generation_prompt_path'] == 'prompts/candidate_lightweight_v17.txt'
    assert plan['budget']['maximum_total_calls'] == 60 and plan['budget']['retries'] == 0
    assert plan['model_settings']['max_tokens'] == 2048
    assert plan['budget']['maximum_output_tokens'] == 122880
    assert (root/'task-pack.json').read_bytes() == pack_path.read_bytes()
    assert all('expected_handling' not in task for task in plan['tasks'])
    assert [task['should_act'] for task in plan['tasks']] == [task['should_act'] for task in pack['tasks']]


def test_latest_sixty_call_budget_and_reservations_are_saved_before_each_transport(
        tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated):
    root, observed = tmp_path/'sixty', []

    def provider(_messages, _settings):
        call = json.loads((root/'batch.json').read_text())['calls'][-1]
        assert call['status'] == 'reserved' and call['call_number'] == len(observed)+1
        observed.append(call)
        return FakeProvider()([], ModelSettings())

    def unit(path, _data, task_id, _request, bounded, settings, **_options):
        bounded([], settings)
        bounded([], settings)
        return fake_unit(path, task_id, repair=True)

    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    result = batch_runner.run_batch(root, provider, ModelSettings(), task_pack=reviewed_v2_pack[0])
    assert result['status'] == 'completed' and len(observed) == 60
    assert [call['phase'] for call in observed] == ['initial', 'repair']*30
    assert len(result['tasks']) == len(latest_isolated) == 30


def test_latest_batch_rejects_human_feedback_before_output_or_calls(tmp_path, reviewed_v2_pack):
    provider = FakeProvider()
    root = tmp_path/'human'
    with pytest.raises(ValueError, match='does not accept standing human feedback'):
        batch_runner.run_batch(root, provider, ModelSettings(), task_pack=reviewed_v2_pack[0],
                               use_standing_human_feedback=True)
    assert provider.calls == 0 and not root.exists()


def test_latest_cli_refuses_historical_human_switch_before_credentials(tmp_path, monkeypatch, reviewed_v2_pack):
    monkeypatch.setattr(sys, 'argv', ['batch', '--output', str(tmp_path/'out'), '--allow-paid',
        '--task-pack', str(reviewed_v2_pack[0]), '--standing-human-feedback'])
    monkeypatch.setattr(batch_runner, 'load_deepseek_config', lambda *_: pytest.fail('Credentials accessed'))
    with pytest.raises(SystemExit) as error:
        batch_runner.main()
    assert error.value.code == 2


def test_current_cli_uses_the_approved_sampling_settings_without_transport(tmp_path,monkeypatch,reviewed_v2_pack):
    from experiments import robot_views
    seen = []
    monkeypatch.setattr(sys,'argv',['batch','--output',str(tmp_path/'new'),
        '--task-pack',str(reviewed_v2_pack[0]),'--allow-paid'])
    monkeypatch.setattr(batch_runner,'load_deepseek_config',lambda _:dict(
        model='deepseek-flash',api_key='offline-fixture',base_url='https://api.deepseek.com'))
    monkeypatch.setattr(batch_runner,'preflight_docker',lambda **_:None)
    def batch(_root,_provider,settings,**_options):
        seen.append(settings)
        return dict(status='completed',tasks=[],calls=[])
    monkeypatch.setattr(batch_runner,'run_batch',batch)
    monkeypatch.setattr(robot_views,'build_views',lambda _:None)
    batch_runner.main()
    assert len(seen)==1
    assert seen[0]==ModelSettings(model='deepseek-flash',temperature=.7,max_tokens=2048,timeout_seconds=60)


def test_current_cli_refuses_an_old_model_before_setup(tmp_path,monkeypatch,reviewed_v2_pack):
    monkeypatch.setattr(sys,'argv',['batch','--output',str(tmp_path/'new'),
        '--task-pack',str(reviewed_v2_pack[0]),'--allow-paid'])
    monkeypatch.setattr(batch_runner,'load_deepseek_config',lambda _:dict(model='deepseek-chat'))
    monkeypatch.setattr(batch_runner,'preflight_docker',lambda **_:pytest.fail('Setup before model validation'))
    with pytest.raises(SystemExit) as error:
        batch_runner.main()
    assert error.value.code == 2 and not (tmp_path/'new').exists()


@pytest.mark.parametrize('continue_after_length,expected',[(False,1),(True,30)])
def test_latest_output_truncation_can_be_retained_without_retrying_a_task(
        tmp_path,monkeypatch,reviewed_v2_pack,latest_isolated,continue_after_length,expected):
    seen=[]
    def unit(path,_data,task_id,_request,bounded,settings,**options):
        bounded([],settings)
        seen.append(task_id)
        result=fake_unit(path,task_id,status='generation_error' if len(seen)==1 else 'completed')
        if len(seen)==1:
            (path/'generation.json').write_text(json.dumps(dict(finish_reason='length',
                error=dict(kind='incomplete_generation',finish_reason='length'))))
        return result
    monkeypatch.setattr(runner_v2,'run_conditions_v2',unit)
    provider=FakeProvider()
    result=batch_runner.run_batch(tmp_path/'length',provider,ModelSettings(),
        task_pack=reviewed_v2_pack[0],continue_after_length=continue_after_length)
    assert len(seen)==len(set(seen))==provider.calls==expected
    assert result['status']==('completed' if continue_after_length else 'stopped_provider_or_setup_failure')


@pytest.mark.parametrize('kind,finish,other_failure,expected',[
    ('incomplete_generation','length',False,True),
    ('incomplete_generation','length',True,False),
    ('transport_error',None,False,False),
    ('authentication',None,False,False),
])
def test_length_exception_never_masks_another_provider_or_setup_failure(tmp_path,kind,finish,other_failure,expected):
    (tmp_path/'C').mkdir()
    (tmp_path/'C/repair_generation.json').write_text(json.dumps(dict(
        finish_reason=finish,error=dict(kind=kind,finish_reason=finish) if finish else dict(kind=kind))))
    record=dict(status='completed',conditions={
        'A':dict(status='infrastructure_error' if other_failure else 'completed'),
        'C':dict(status='repair_generation_error')})
    assert batch_runner._length_failure_only(tmp_path,record) is expected


@pytest.mark.parametrize('defect', ['missing_pack', 'missing_member', 'wrong_order', 'old_rules',
    'missing_should_act', 'integer_should_act', 'missing_path', 'private_request', 'pending_review',
    'missing_provenance', 'unreviewed_coverage'])
def test_latest_pack_is_fully_validated_before_output_setup_or_spending(
        tmp_path, monkeypatch, reviewed_v2_pack, defect):
    path, pack = reviewed_v2_pack
    last = pack['tasks'][-1]
    if defect == 'missing_pack':
        path.unlink()
    else:
        if defect == 'missing_member':
            pack['tasks'].pop()
        elif defect == 'wrong_order':
            pack['tasks'][0], pack['tasks'][-1] = pack['tasks'][-1], pack['tasks'][0]
        elif defect == 'old_rules':
            pack['rules_version'] = 'historical'
        elif defect == 'missing_should_act':
            last.pop('should_act')
        elif defect == 'integer_should_act':
            last['should_act'] = 0
        elif defect == 'missing_path':
            last.pop('path_covered')
        elif defect == 'private_request':
            last['request']['should_act'] = True
        elif defect == 'pending_review':
            last['provenance']['status'] = 'pending'
        elif defect == 'missing_provenance':
            last.pop('provenance')
        else:
            last['provenance']['reviewed_fields'].remove('path_covered')
        path.write_text(json.dumps(pack))
    monkeypatch.setattr(policy_v2, 'evaluation_inputs_v2',
                        lambda: pytest.fail('Invalid pack reached simulation setup'))
    monkeypatch.setattr(batch_runner, 'runtime_sources', lambda: pytest.fail('Invalid pack reached source capture'))
    provider, root = FakeProvider(), tmp_path/'must-not-exist'
    with pytest.raises(ValueError):
        batch_runner.run_batch(root, provider, ModelSettings(), task_pack=path)
    assert provider.calls == 0 and not root.exists()


def test_explicit_repetition_reaches_saved_plan_and_matched_unit_inputs(
        tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated):
    seen = []

    def unit(path, _data, task_id, _request, provider, settings, **options):
        seen.append(options['repetition_id'])
        provider([], settings)
        return fake_unit(path, task_id)

    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    root = tmp_path/'repeat'
    batch_runner.run_batch(root, FakeProvider(), ModelSettings(temperature=.7),
        task_pack=reviewed_v2_pack[0], task_ids=('B03',), repetition_id='trial-round-02')
    assert seen == ['trial-round-02']
    assert json.loads((root/'plan.json').read_text())['repetition_id'] == 'trial-round-02'


def test_latest_cli_missing_pack_stops_before_credentials_docker_and_output(tmp_path, monkeypatch):
    root = tmp_path/'not-created'
    monkeypatch.setattr(batch_runner, 'DEFAULT_TASK_PACK', tmp_path/'missing-pack.json')
    monkeypatch.setattr(batch_runner, 'load_deepseek_config', lambda *_: pytest.fail('Credentials before pack review'))
    monkeypatch.setattr(batch_runner, 'preflight_docker', lambda **_: pytest.fail('Docker before pack review'))
    monkeypatch.setattr(sys, 'argv', ['run_robot_all_tasks', '--output', str(root), '--allow-paid'])
    with pytest.raises(SystemExit) as error:
        batch_runner.main()
    assert error.value.code == 2 and not root.exists()


@pytest.mark.parametrize('status', ['completed', 'stopped_provider_or_setup_failure'])
def test_latest_cli_exports_summary_and_playback_after_complete_or_valid_partial_return(
        tmp_path, monkeypatch, reviewed_v2_pack, status):
    from experiments import robot_views
    root, order = tmp_path/'cli-export', []
    monkeypatch.setattr(sys, 'argv', ['run_robot_all_tasks', '--output', str(root), '--allow-paid',
                                    '--task-pack', str(reviewed_v2_pack[0])])
    monkeypatch.setattr(batch_runner, 'load_deepseek_config', lambda *_: dict(
        api_key='offline-fixture', base_url='https://not-used.invalid', model='deepseek-flash'))
    monkeypatch.setattr(batch_runner, 'preflight_docker', lambda **_: order.append('docker'))
    monkeypatch.setattr(batch_runner, 'complete_deepseek', lambda **_: pytest.fail('Live transport in CLI test'))

    def batch(directory, _provider, settings, **options):
        assert directory == root and settings.model == 'deepseek-flash'
        assert options['task_pack'] == reviewed_v2_pack[0]
        order.append('batch')
        return dict(status=status, tasks=[], calls=[])

    def views(directory):
        assert directory == root
        order.append('summary/playback')

    monkeypatch.setattr(batch_runner, 'run_batch', batch)
    monkeypatch.setattr(robot_views, 'build_views', views)
    if status == 'completed':
        batch_runner.main()
    else:
        with pytest.raises(SystemExit) as error:
            batch_runner.main()
        assert error.value.code == 1
    assert order == ['docker', 'batch', 'summary/playback']


def test_latest_cli_validation_exception_preserves_error_and_does_not_export(
        tmp_path, monkeypatch, reviewed_v2_pack, capsys):
    from experiments import robot_views
    root = tmp_path/'invalid-cli-evidence'
    monkeypatch.setattr(sys, 'argv', ['run_robot_all_tasks', '--output', str(root), '--allow-paid',
                                    '--task-pack', str(reviewed_v2_pack[0])])
    monkeypatch.setattr(batch_runner, 'load_deepseek_config', lambda *_: dict(
        api_key='offline-fixture', base_url='https://not-used.invalid', model='deepseek-flash'))
    monkeypatch.setattr(batch_runner, 'preflight_docker', lambda **_: None)

    def invalid(directory, *_args, **_kwargs):
        directory.mkdir()
        (directory/'retained.txt').write_text('original evidence')
        raise ValueError('independent validation failed')

    monkeypatch.setattr(batch_runner, 'run_batch', invalid)
    monkeypatch.setattr(robot_views, 'build_views', lambda *_: pytest.fail('Export of invalid evidence'))
    with pytest.raises(ValueError, match='independent validation failed'):
        batch_runner.main()
    assert (root/'retained.txt').read_text() == 'original evidence'
    assert 'offline evidence validation' in capsys.readouterr().err


def test_latest_third_call_is_blocked_without_retry(tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated):
    def unit(_path, _data, _task_id, _request, bounded, settings, **_options):
        bounded([], settings)
        bounded([], settings)
        bounded([], settings)

    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    root, provider = tmp_path/'third-call', FakeProvider()
    with pytest.raises(RuntimeError, match='allowance exhausted'):
        batch_runner.run_batch(root, provider, ModelSettings(), task_pack=reviewed_v2_pack[0])
    assert provider.calls == 2
    assert len(json.loads((root/'batch.json').read_text())['calls']) == 2


@pytest.mark.parametrize('change', ['source', 'settings', 'reviewed_pack'])
def test_latest_frozen_inputs_stop_before_transport(
        tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated, change):
    path, _pack = reviewed_v2_pack
    if change == 'source':
        calls = []

        def sources():
            calls.append(None)
            return {'fixed.py': b'original' if len(calls) == 1 else b'changed'}

        monkeypatch.setattr(batch_runner, 'runtime_sources', sources)

    def unit(_path, _data, _task_id, _request, bounded, settings, **_options):
        if change == 'reviewed_pack':
            path.write_text(path.read_text()+'\n')
        if change == 'settings':
            settings = ModelSettings(model='different-model')
        bounded([], settings)

    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    root, provider = tmp_path/'changed', FakeProvider()
    with pytest.raises(RuntimeError, match='Frozen'):
        batch_runner.run_batch(root, provider, ModelSettings(), task_pack=path)
    assert provider.calls == 0
    assert json.loads((root/'batch.json').read_text())['calls'] == []


def test_latest_runtime_source_capture_binds_materialized_prompt_without_legacy_rule_inputs():
    sources = batch_runner.runtime_sources()
    prompt = str(policy_v2.GENERATION_PROMPT_PATH.relative_to(batch_runner.ROOT))
    assert sources[prompt] == policy_v2.GENERATION_PROMPT_PATH.read_bytes()
    assert 'softwares/verifier/CONTRACT_V18.md' in sources
    assert 'softwares/verifier/repair_prompt.v10.txt' in sources
    assert runner_v2.REPAIR_PROMPT_VERSION == 'lightweight-repair-v10'
    assert sources['softwares/verifier/repair_prompt.v10.txt'] == runner_v2.REPAIR_PROMPT_PATH.read_bytes()
    assert 'softwares/primitives/registry.api19.json' in sources
    assert 'prompts/candidate_lightweight_v17.template.txt' in sources
    assert 'prompts/render_candidate_v17.py' in sources
    assert not any('archived' in name.split('/') for name in sources)
    assert 'softwares/verifier/rules.v1.txt' not in sources


def test_latest_scoped_subset_binds_only_requested_tasks_and_proportional_budget(
        tmp_path, monkeypatch, reviewed_v2_pack, latest_isolated):
    seen = []
    def unit(path, data, task_id, request, bounded, settings, **options):
        seen.append(task_id)
        bounded([], settings)
        return fake_unit(path, task_id)
    monkeypatch.setattr(runner_v2, 'run_conditions_v2', unit)
    provider = FakeProvider()
    root = tmp_path/'subset'
    result = batch_runner.run_batch(root, provider, ModelSettings(), task_pack=reviewed_v2_pack[0],
                                    task_ids=('B03', 'B04'))
    plan = json.loads((root/'plan.json').read_text())
    assert result['status'] == 'completed'
    assert seen == ['B03', 'B04'] and provider.calls == 2
    assert result['planned_tasks'] == 2 and result['maximum_calls'] == 4
    checkpoint = json.loads((root/'batch.json').read_text())
    assert checkpoint['planned_tasks'] == 2 and checkpoint['maximum_calls'] == 4
    assert plan['budget']['initial_calls'] == 2
    assert plan['budget']['maximum_total_calls'] == 4
    assert plan['budget']['maximum_executions'] == 6
    assert plan['budget']['maximum_verification_rehearsals'] == 4
    assert plan['motion_profile'] == 'tabletop-v10'


@pytest.mark.parametrize('task_ids', [('missing',), ('B03', 'B03'), (), ['B03']])
def test_latest_invalid_subset_stops_before_spending_or_output(tmp_path, reviewed_v2_pack, task_ids):
    provider, root = FakeProvider(), tmp_path/'invalid-subset'
    with pytest.raises(ValueError, match='subset'):
        batch_runner.run_batch(root, provider, ModelSettings(), task_pack=reviewed_v2_pack[0], task_ids=task_ids)
    assert provider.calls == 0 and not root.exists()
