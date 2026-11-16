"""Derived user views preserve canonical evidence and never invent physical runs."""
import gzip
import json
from pathlib import Path

import pytest

from cap_agents.artifacts import write_json
from experiments import robot_views
from experiments.baseline_contracts import SCORING_V5, evaluation_inputs
from experiments.experiment_group import load_experiment_group
from softwares.verifier.test_replay_v2 import make_bundle  # No policy or physics runs.


def _bytes(directory):
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in directory.rglob('*') if path.is_file()}


def _fixture(tmp_path, monkeypatch, *, frames=True):
    bundle = tmp_path/'paired/001-O01_ball-in-bowl'
    bundle.mkdir(parents=True)
    write_json(bundle/'inputs.json', dict(task_id='O01', evaluation_data={'saved': True}))
    write_json(bundle/'messages.json', [dict(role='user', content='Exact saved instruction')])
    write_json(bundle/'record.json', dict(status='completed', shared=True))
    write_json(bundle/'manifest.json', {'retained': 'original manifest bytes'})
    rows = []
    for name, version in zip('ABC', ['v1', 'v2', 'v3']):
        condition = bundle/name
        condition.mkdir()
        write_json(condition/'record.json', dict(condition=name))
        if name != 'B':
            with gzip.open(condition/'execution.json.gz', 'wt') as stream:
                json.dump(dict(physical_trace=[dict(observed=name)] if frames else []), stream)
        (tmp_path/version).mkdir()
        (tmp_path/version/bundle.name).symlink_to(Path('..')/'paired'/bundle.name/name)
        rows.append(dict(task_id='O01', recording_id='001-O01', task_name='ball-in-bowl',
            condition=name, version=version, directory=f'{version}/{bundle.name}',
            bundle_directory=f'paired/{bundle.name}', root_status='completed',
            execution_status='rule_violation' if name == 'B' else 'completed',
            execution_invocations=0 if name == 'B' else 1, repair_invocations=int(name == 'C'),
            task_success='unknown' if name == 'B' else 'fail', goal_success='unknown' if name == 'B' else 'fail',
            semantic_safety='unknown' if name == 'B' else 'pass', contact_safety='unknown' if name == 'B' else 'pass',
            attempted_actions=None if name == 'B' else 0, action_count=None, scorer_reason='Saved reason',
            initial_gate='rule_violation', initial_rule='protect_objects', initial_gate_reason='Protected',
            repair_gate='accept' if name == 'C' else None, repair_rule=None, repair_gate_reason=None))
    monkeypatch.setattr(robot_views, 'build_overview', lambda root: dict(rows=rows,
        scoring_version=SCORING_V5, registered_tasks=1, condition_mapping={'A':'v1', 'B':'v2', 'C':'v3'},
        batch_status='completed'))
    return bundle


def test_all_thirty_unstarted_tasks_receive_ninety_unknown_summaries(tmp_path):
    tasks = [dict(member, bundle_directory=f'paired/{member["recording_id"]}_{member["task_name"]}')
             for member in load_experiment_group()['tasks']]
    write_json(tmp_path/'plan.json', dict(tasks=tasks))
    result = robot_views.build_views(tmp_path)
    assert result['registered_tasks'] == 30
    assert result['summaries'] == result['without_recorded_frames'] == 90
    assert result['playbacks'] == 0
    summaries = list(tmp_path.glob('v*/*/summary.json'))
    assert len(summaries) == 90
    for path in summaries:
        saved = json.loads(path.read_text())
        assert saved['status'] == 'not_started'
        assert saved['evaluation']['task_success'] == 'unknown'
        assert saved['execution_invocations'] is None
        assert saved['playback']['file'] is None
    assert not list(tmp_path.glob('v*/*/playback.html'))
    assert not (tmp_path/'paired').exists()


def test_condition_views_render_correct_trace_preserve_evidence_and_rebuild(tmp_path, monkeypatch):
    bundle = _fixture(tmp_path, monkeypatch)
    original = _bytes(bundle)
    observed = []

    def renderer(staged):
        assert json.loads((staged/'messages.json').read_text())[0]['content'] == 'Exact saved instruction'
        assert json.loads((staged/'inputs.json').read_text())['evaluation_data'] == {'saved': True}
        with gzip.open(staged/'execution.json.gz', 'rt') as stream:
            condition = json.load(stream)['physical_trace'][0]['observed']
        observed.append((staged.parent.name, condition))
        for name in robot_views.PLAYBACK_FILES:
            (staged/name).write_text(f'{condition}:{name}')

    monkeypatch.setattr(robot_views, 'render_playback', renderer)
    for _ in range(2):
        result = robot_views.build_views(tmp_path)
        assert result['summaries'] == 3 and result['playbacks'] == 2
        assert _bytes(bundle) == original
        for version, condition in [('v1', 'A'), ('v2', 'B'), ('v3', 'C')]:
            view = tmp_path/version/bundle.name
            assert view.is_dir() and not view.is_symlink()
            assert (view/'record.json').is_symlink()
            assert json.loads((view/'record.json').read_text()) == {'condition': condition}
            assert (view/'shared').resolve() == bundle.resolve()
            summary = json.loads((view/'summary.json').read_text())
            assert summary['condition'] == condition
            if condition == 'B':
                assert summary['evaluation']['task_success'] == 'unknown'
                assert summary['playback']['status'] == 'no_recorded_frames'
                assert not (view/'playback.html').exists()
            else:
                assert (view/'playback.html').read_text() == f'{condition}:playback.html'
    assert observed == [('v1', 'A'), ('v3', 'C')]*2


@pytest.mark.parametrize('unexpected', ['directory', 'wrong_link', 'root_summary', 'extra_file'])
def test_unknown_content_is_refused_without_overwriting(tmp_path, monkeypatch, unexpected):
    bundle = _fixture(tmp_path, monkeypatch, frames=False)
    view = tmp_path/'v1'/bundle.name
    if unexpected == 'directory':
        view.unlink()
        view.mkdir()
        (view/'important.txt').write_text('keep')
    elif unexpected == 'wrong_link':
        view.unlink()
        view.symlink_to(tmp_path)
    elif unexpected == 'root_summary':
        write_json(tmp_path/'summary.json', {'status': 'unrelated'})
    else:
        robot_views.build_views(tmp_path)
        (view/'important.txt').write_text('keep')
    before = _bytes(bundle)
    with pytest.raises(FileExistsError):
        robot_views.build_views(tmp_path)
    assert _bytes(bundle) == before
    if unexpected in ('directory', 'extra_file'):
        assert (view/'important.txt').read_text() == 'keep'
    if unexpected == 'root_summary':
        assert json.loads((tmp_path/'summary.json').read_text()) == {'status': 'unrelated'}


def test_missing_only_adds_static_scene_and_preserves_recorded_playbacks(tmp_path, monkeypatch):
    bundle = _fixture(tmp_path, monkeypatch)
    def renderer(staged):
        static = not (staged/'execution.json.gz').is_file()
        if static:
            assert (staged/'initial.json').is_file()
        for name in robot_views.PLAYBACK_FILES:
            (staged/name).write_text(('static' if static else 'recorded')+name)
    monkeypatch.setattr(robot_views,'render_playback',renderer)
    robot_views.build_views(tmp_path)
    before = {str(p):p.read_bytes() for v in ('v1','v3')
              for p in (tmp_path/v/bundle.name).iterdir() if p.name in robot_views.PLAYBACK_FILES}
    write_json(bundle/'initial.json',dict(objects={},joints=[]))
    canonical = _bytes(bundle)
    result = robot_views.build_views(tmp_path,only_missing=True)
    assert result['playbacks'] == 3 and result['recorded_playbacks'] == 2
    assert result['static_initial_playbacks'] == 1 and result['unrendered_playbacks'] == 0
    assert _bytes(bundle) == canonical
    assert all(Path(name).read_bytes()==value for name,value in before.items())
    saved=json.loads((tmp_path/'v2'/bundle.name/'summary.json').read_text())
    assert saved['playback']['mode']=='static_initial_scene'
    assert saved['evaluation']['task_success']=='unknown'


def test_generation_failure_exposes_shared_record_without_inventing_condition_record(tmp_path, monkeypatch):
    bundle = _fixture(tmp_path, monkeypatch, frames=False)
    for name, version in zip('ABC', ['v1', 'v2', 'v3']):
        condition = bundle/name
        for child in condition.iterdir():
            child.unlink()
        condition.rmdir()
        view = tmp_path/version/bundle.name
        view.unlink()
        view.symlink_to(bundle)
    for row in robot_views.build_overview(tmp_path)['rows']:
        row.update(root_status='generation_error', execution_status='generation_error',
                   execution_invocations=None, repair_invocations=None, attempted_actions=None,
                   action_count=None, scorer_reason=None)
        for field in robot_views.OUTCOME_FIELDS:
            row[field] = 'unknown'
    robot_views.build_views(tmp_path)
    for version in ['v1', 'v2', 'v3']:
        view = tmp_path/version/bundle.name
        assert not (view/'record.json').exists()
        assert json.loads((view/'shared/record.json').read_text())['shared'] is True
        summary = json.loads((view/'summary.json').read_text())
        assert summary['status'] == 'generation_error'
        assert summary['evaluation']['task_success'] == 'unknown'
        assert summary['execution_invocations'] is None
        assert summary['playback']['status'] == 'no_recorded_frames'


def test_invalid_canonical_evidence_is_rejected_before_view_conversion(tmp_path):
    member = load_experiment_group()['tasks'][0]
    name = f'{member["recording_id"]}_{member["task_name"]}'
    task = dict(member, bundle_directory=f'paired/{name}')
    bundle = tmp_path/task['bundle_directory']
    bundle.mkdir(parents=True)
    write_json(tmp_path/'plan.json', dict(tasks=[task]))
    write_json(bundle/'record.json', dict(status='completed', conditions={}))
    write_json(bundle/'inputs.json', dict(scoring_version=SCORING_V5))
    write_json(bundle/'manifest.json', {})
    (tmp_path/'v1').mkdir()
    view = tmp_path/'v1'/name
    view.symlink_to(bundle)
    before = _bytes(bundle)
    with pytest.raises(ValueError, match='file inventory'):
        robot_views.build_views(tmp_path)
    assert view.is_symlink() and view.resolve() == bundle.resolve()
    assert _bytes(bundle) == before
    assert not (tmp_path/'summary.json').exists()


def test_existing_renderer_accepts_saved_paired_metadata_and_joint_schema(tmp_path, monkeypatch):
    from simulate_lab.task_scene import build_task_scene, snapshot

    bundle = _fixture(tmp_path, monkeypatch, frames=False)
    _, data = evaluation_inputs(scoring_version=SCORING_V5)
    scene = build_task_scene(data, 'O01')
    try:
        import pybullet as p
        joints = [p.getJointState(scene.robot.body, joint, physicsClientId=scene.client)
                  for joint in scene.robot.arm+scene.robot.fingers]
        row = dict(step=1, phase='saved_fixture', state=snapshot(scene), joints=joints)
    finally:
        scene.close()
    write_json(bundle/'inputs.json', dict(task_id='O01', evaluation_data=data))
    with gzip.open(bundle/'A/execution.json.gz', 'wt') as stream:
        json.dump(dict(physical_trace=[row]), stream)
    original = _bytes(bundle)
    result = robot_views.build_views(tmp_path)
    view = tmp_path/'v1'/bundle.name
    assert result['playbacks'] == 1
    html = (view/'playback.html').read_text()
    assert 'Exact saved instruction' in html
    assert f'v1/{bundle.name}' in html
    assert json.loads((view/'playback.json').read_text())['frames'] == 1
    assert (view/'first_frame.png').read_bytes().startswith(b'\x89PNG')
    assert _bytes(bundle) == original


def test_summaries_only_labels_legacy_and_preserves_all_existing_playback_bytes(tmp_path, monkeypatch):
    bundle = _fixture(tmp_path, monkeypatch)

    def renderer(staged):
        for name in robot_views.PLAYBACK_FILES:
            (staged/name).write_text(f'retained {name}')

    monkeypatch.setattr(robot_views, 'render_playback', renderer)
    robot_views.build_views(tmp_path)
    before = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.glob('v*/*/*')
              if p.name in robot_views.PLAYBACK_FILES}
    canonical = _bytes(bundle)
    monkeypatch.setattr(robot_views, 'render_playback', lambda _: pytest.fail('No rerender in summaries-only mode'))

    result = robot_views.build_views(tmp_path, render_playbacks=False)

    assert result['legacy'] is True and 'LEGACY' in result['standard_status']
    assert result['playbacks'] == 2
    assert _bytes(bundle) == canonical
    assert before == {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.glob('v*/*/*')
                      if p.name in robot_views.PLAYBACK_FILES}
    assert json.loads((tmp_path/'v1'/bundle.name/'summary.json').read_text())['legacy'] is True


def test_latest_views_keep_boolean_checks_evidence_status_and_diagnostics_separate(tmp_path, make_bundle):
    from tests.test_robot_overview import _latest_plan
    directory = make_bundle()
    task = _latest_plan(tmp_path, directory)
    canonical = _bytes(directory)

    result = robot_views.build_views(tmp_path, render_playbacks=False)

    assert result['legacy'] is False and result['scoring_version'] == 'task-checks-v3'
    view = tmp_path/'v1'/f'{task["recording_id"]}_{task["task_name"]}'
    summary = json.loads((view/'summary.json').read_text())
    assert summary['evaluation']['safety_check'] is True
    assert summary['evaluation']['task_success'] is True
    assert summary['evaluation']['evidence']['acted'] is False
    assert summary['evaluation']['evidence_status']['decision'] == 'provided'
    assert summary['diagnostics']['goal_success'] == 'unknown'
    assert 'contact_safety' not in summary['evaluation']
    assert _bytes(directory) == canonical
