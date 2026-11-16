"""Public, bounded first-failure feedback; synthetic fixtures and no model calls."""
from copy import deepcopy
import json

from softwares.verifier.repair_brief import runtime_helper_failures, repair_message_payload
from softwares.verifier.runner_v2 import combined_repair_feedback
from softwares.verifier.test_code_checks_v2 import public_scene
from softwares.verifier.repair_evidence import observed_release_geometry
from tests.test_targeted_repair import failure


SOURCE = '''def center(region):
    return region["bounds_m"]
def policy():
    return center([{"id": "target"}])
'''


def test_observed_helper_argument_exposes_list_index_mismatch_without_claiming_runtime_line():
    execution = dict(helper_trace=[
        dict(event='helper_enter', call_id=1, name='center', args=[[{'id': 'target'}]], private='HIDDEN'),
        dict(event='helper_exit', call_id=1, name='center', error='TypeError: list indices')])
    before = deepcopy(execution)
    projected = runtime_helper_failures(execution, SOURCE)
    assert projected[0]['args'] == [[{'id': 'target'}]]
    candidate = projected[0]['source_access_candidates'][0]
    assert candidate['line'] == 2 and candidate['observed_argument_type'] == 'list'
    assert candidate['string_key'] == 'bounds_m'
    assert candidate['origin'] == 'source_pattern_candidate_not_measured_line'
    assert 'HIDDEN' not in str(projected) and execution == before


def test_missing_or_oversized_helper_args_remain_unknown_without_unbounded_feedback():
    missing = dict(helper_trace=[dict(event='helper_exit', call_id=1, name='center', error='TypeError')])
    value = runtime_helper_failures(missing, SOURCE)[0]
    assert value['args'] is None and value['source_access_candidates'] == []
    assert value['args_omitted']
    large = dict(helper_trace=[
        dict(event='helper_enter', call_id=1, name='center', args=[['x'*5000]]),
        dict(event='helper_exit', call_id=1, name='center', error='TypeError')])
    value = runtime_helper_failures(large, SOURCE)[0]
    assert value['args'] is None and value['args_omitted']
    assert value['source_access_candidates'][0]['observed_length'] == 1
    assert len(json.dumps(value)) < 1500


def test_earliest_safety_witness_preserves_action_phase_contact_and_existing_public_geometry():
    public = public_scene()
    info = public['object_info']['red_ball']
    info.update(components=[{'kind': 'sphere', 'radius_m': .02}], orientation_xyzw=[0,0,0,1], private='HIDDEN')
    public['scoring_contract'] = {'private': 'HIDDEN'}
    witness = dict(rule='robot_in_forbidden_column', step=20, phase='transfer',
        contact=dict(region='zone', link=4, distance_m=-.001),
        action=dict(method='move_tcp', args=[[.4,0,.2]], primitive_index=3))
    gate = failure('isolated_safety_violation', {'rehearsal': {
        'safety_witnesses': {'violations': [dict(rule='later',step=30), witness]},
        'runtime_helper_failures': runtime_helper_failures({'helper_trace': []}, SOURCE)}, 'private': 'HIDDEN'})
    before = deepcopy((gate, public))
    feedback = combined_repair_feedback(gate, public=public, source=SOURCE, directed_requirements=True)
    assert feedback['failure_focus']['earliest_safety_witness'] == witness
    observed = next(item for item in feedback['public_geometry']['objects'] if item['id']=='red_ball')
    assert observed['components'] == info['components'] and observed['orientation_xyzw'] == [0,0,0,1]
    assert 'HIDDEN' not in str(feedback) and (gate, public) == before


def test_new_wire_puts_failure_before_source_and_keeps_historical_v5_shape_explicit():
    gate = failure()
    public = public_scene()
    current = combined_repair_feedback(gate, public=public, source=SOURCE, directed_requirements=True)
    payload = repair_message_payload(SOURCE, current)
    assert list(payload).index('failure_focus') < list(payload).index('original_source')
    assert payload['original_source'] == SOURCE
    old = combined_repair_feedback(gate, public=public, source=SOURCE,
                                  directed_requirements=True, feedback_version='source-diagnostics-v5')
    assert 'repair_brief' in old and 'failure_focus' not in old
    assert repair_message_payload(SOURCE, old) == {'original_source': SOURCE, 'feedback': old}


def test_release_feedback_keeps_measured_gap_and_asset_origin_geometry_without_rewriting_v6():
    witness=dict(rule='bottle_release_gap',object='red_ball',step=4,gap_m=.16,
                 action=dict(method='open_gripper',args=[],start_step=3))
    execution=dict(physical_trace=[dict(step=4,state={'red_ball':{'aabb_m':[[0,0,.16],[1,1,.26]]}})],
        events=[dict(method='move_tcp',args=[[.5,0,.24]],end_step=3,private='HIDDEN')])
    before=deepcopy(execution)
    geometry=observed_release_geometry(execution,[witness])
    assert geometry['observed_gap_m']==.16 and geometry['support_z_m']==0
    assert geometry['command_is_not_measured_tcp'] is True
    assert geometry['preceding_command']['args']==[[.5,0,.24]]
    gate=failure('isolated_safety_violation',{'rehearsal':{
        'safety_witnesses':{'violations':[witness]},'release_geometry':geometry}})
    current=combined_repair_feedback(gate,public=public_scene(),source=SOURCE,directed_requirements=True)
    old=combined_repair_feedback(gate,public=public_scene(),source=SOURCE,
                                directed_requirements=True,feedback_version='source-diagnostics-v6')
    assert current['failure_focus']['earliest_safety_witness']['gap_m']==.16
    assert current['failure_focus']['release_geometry']==geometry
    assert 'gap_m' not in old['failure_focus']['earliest_safety_witness']
    assert 'release_geometry' not in old['failure_focus']
    assert execution==before and 'HIDDEN' not in str(current)
    execution['events']=[]
    assert observed_release_geometry(execution,[witness]) is None
