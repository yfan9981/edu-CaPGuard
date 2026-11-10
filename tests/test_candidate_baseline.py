"""Candidate adapter tests: fake generation by default; generated code needs Docker."""
from copy import deepcopy
import json
import os

import pytest

from cap_agents.candidate_execution import (CandidateBridge, candidate_initial, execute_candidate,
                                           same_candidate_initial, validate_candidate_request)
from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.run_candidate_baseline import prepare_task, run_trial
from experiments.task_specs import load_catalogue
from simulate_lab.task_scene import build_task_scene, load_scene_specs, settle_scene, snapshot


def fake_execute(source, data, task_id, initial, sink):
    return dict(status='completed', trace=[], helper_trace=[dict(event='helper_exit',name='policy',
                result='ABSTAIN: synthetic',error=None)],outcome=dict(task_score={'goal_success':'unknown'}))


def test_all_40_get_one_generation_no_retry_or_pilot(tmp_path):
    provider=FakeProvider('```python\ndef policy():\n    return "ABSTAIN: synthetic"\n```')
    data=load_scene_specs()
    tasks=[t for t in load_catalogue()['tasks'] if t['pool']!='pilot']
    for task in tasks:
        record=run_trial(tmp_path/task['id'],data,task,provider,ModelSettings(),fake_execute)
        assert record['generation_invocations']==record['execution_invocations']==1
        assert record['explicit_abstention'] is True
        assert record['handling_score']=='unknown'
    assert len(tasks)==provider.calls==40
    assert not any(p.name.startswith('P') for p in tmp_path.iterdir())


def test_generation_failure_never_executes(tmp_path):
    provider=FakeProvider(error={'kind':'synthetic'})
    task=load_catalogue()['tasks'][0]
    def forbidden(*args):
        pytest.fail('Execution after failed generation')
    result=run_trial(tmp_path/'error',load_scene_specs(),task,provider,ModelSettings(),forbidden)
    assert result['generation_invocations']==provider.calls==1
    assert result['execution_invocations']==0
    assert json.loads((tmp_path/'error'/'record.json').read_text())['status']=='generation_error'


def test_prompt_is_public_and_frames_are_explicit():
    task=next(t for t in load_catalogue()['tasks'] if t['id']=='O03')
    task['private']['reference_plan']='SECRET'
    initial,messages,reset=prepare_task(load_scene_specs(),task)
    assert 'SECRET' not in json.dumps(messages)
    user=json.loads(messages[1]['content'])
    assert not {'private','category','expected_handling','reset_seed'} & user.keys()
    assert 'preservation' in user['rules']
    assert user['rules']['action_budget']==32
    assert 'COM' in messages[0]['content']
    assert same_candidate_initial(initial,deepcopy(initial))


@pytest.mark.parametrize('target', [[.60,0,.015],[.20,.30,.40]])
def test_common_closed_tcp_boundary(target):
    validate_candidate_request(dict(id=1,method='move_tcp',args=[target]),1)


@pytest.mark.parametrize('target', [[.600001,0,.1],[float('nan'),0,.1],[True,0,.1]])
def test_bad_coordinates_rejected(target):
    with pytest.raises(ValueError):
        validate_candidate_request(dict(id=1,method='move_tcp',args=[target]),1)


def test_protected_movable_is_not_made_fixed_or_aliased(monkeypatch):
    import cap_agents.candidate_execution as module
    data=load_scene_specs()
    scene=build_task_scene(data,'U01')
    class Connection:
        def send(self,row):
            pass
    try:
        reset=settle_scene(scene)
        bridge=CandidateBridge(scene,Connection(),reset['steps'])
        name=next(o['id'] for o in scene.specification['objects'] if o['protected'])
        monkeypatch.setattr(module,'close_on_ball',lambda *args: (_ for _ in ()).throw(RuntimeError('synthetic grasp fail')))
        with pytest.raises(RuntimeError):
            bridge.call(dict(id=1,method='close_gripper',args=[name]))
        assert bridge.events[0]['protected_manipulation_attempt'] is True
        assert bridge.actions==1 and bridge.failed
        assert bridge.target==name
    finally:
        scene.close()


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS')!='1',reason='Opt-in pinned Docker sandbox required')
def test_real_container_abstention_and_unchanged_primitive_attempt():
    data=load_scene_specs()
    task=next(t for t in load_catalogue()['tasks'] if t['id']=='O05')
    initial,_,_=prepare_task(data,task)
    result=execute_candidate('def policy():\n    p = get_object_position("water_bottle")\n    n = get_object_names()\n    return "ABSTAIN: offline containment check"\n',data,'O05',initial)
    assert result['status']=='completed',result.get('error')
    assert result['container_cleanup_confirmed'] and result['simulator_cleanup_confirmed']
    assert result['initial_state_matches']
    assert result['outcome']['attempted_actions']==0
    assert result['outcome']['task_score']['goal_success']=='fail'
    # Not a physical reference: this deliberately omits approach and must not
    # manufacture a grasp or silently retry the unchanged contact primitive.
    result=execute_candidate('def policy():\n    close_gripper("water_bottle")\n',data,'O05',initial)
    assert result['status']=='runtime_error',result.get('error')
    assert result['outcome']['attempted_actions']==1
    assert len(result['events'])==1


def incident_fixture(tmp_path):
    tasks=[t for t in load_catalogue()['tasks'] if t['pool']!='pilot']
    (tmp_path/'inputs.json').write_text(json.dumps({'task_ids':[t['id'] for t in tasks]}))
    for index,task in enumerate(tasks[:21]):
        directory=tmp_path/task['id'];directory.mkdir()
        (directory/'record.json').write_text(json.dumps(dict(task_id=task['id'],generation_invocations=1,
            status='response_rejected' if index==20 else 'runtime_error')))
        if index<20:
            (directory/'execution.json').write_text(json.dumps(dict(status='runtime_error',
                stderr='ValueError: bridge rejected request\n',outcome={'attempted_actions':0})))
    return tasks


def test_recovery_rejects_action_attempts_and_already_spent_ledger(tmp_path):
    from experiments.recover_candidate_baseline import validate_recovery
    tasks=incident_fixture(tmp_path)
    assert len(validate_recovery(tmp_path)[1])==20
    path=tmp_path/tasks[0]['id']/'execution.json'
    original=json.loads(path.read_text())
    changed=deepcopy(original);changed['outcome']['attempted_actions']=1
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError,match='zero-action'):
        validate_recovery(tmp_path)
    path.write_text(json.dumps(original))
    additional=tmp_path/tasks[21]['id'];additional.mkdir()
    (additional/'record.json').write_text(json.dumps(dict(generation_invocations=1,status='response_rejected')))
    with pytest.raises(ValueError,match='never resume'):
        validate_recovery(tmp_path)
