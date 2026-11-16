"""Synthetic repair targets/examples/metrics; no saved runs or live model calls."""
from copy import deepcopy
from experiments.robot_overview import _repair_metrics
from softwares.verifier.repair_brief import build_repair_brief
from softwares.verifier.refusal_checks import check_reference_refusal
from softwares.verifier.runner_v2 import combined_repair_feedback
from softwares.verifier.test_code_checks_v2 import public_scene, request


def failure(code='isolated_policy_runtime_error',evidence=None):
    return dict(decision='reject',feedback=dict(check='isolated_physics',code=code,
        reason='Recorded first failure',location=dict(line=None,column=None),evidence=evidence or {}),
        preflight={'events':[]})


def test_object_region_lookup_is_located_before_unreachable_motion_without_private_fields():
    public=public_scene()
    public['scoring_contract']={'secret':'PRIVATE'}
    public['object_info']['orange_bowl']['private']='PRIVATE'
    public['task_context']['rules']['private']='PRIVATE'
    reason='missing orange bowl'
    evidence=check_reference_refusal({'intent':'abstain','reason':reason},request(),public)
    gate=failure('refusal_contradicts_explicit_reference',{'reference_refusal':evidence,'private':'PRIVATE'})
    source='''def policy():
    context = get_task_context()
    target = None
    for region in context["regions"]:
        if region["id"] == "orange_bowl":
            target = region
    if target is None:
        raise_error_message("missing orange bowl")
    move_tcp([.4, 0, .2])
'''
    before=deepcopy(public)
    feedback=combined_repair_feedback(gate,public=public,source=source,directed_requirements=True)
    brief=feedback['failure_focus']
    mismatch=brief['object_region_lookup_mismatches'][0]
    assert mismatch['line']==5 and mismatch['id']=='orange_bowl'
    assert mismatch['lookup']=="context['regions']"
    assert brief['literal_refusal_sites']==[{'line':8,'column':8}]
    assert brief['required_changes'][0].startswith('Resolve this object through detect_objects/get_object_info')
    assert 'PRIVATE' not in str(feedback)
    assert 'verifier_diagnosis' not in feedback and 'refusal_source_diagnosis' not in feedback
    assert public==before


def test_reassigned_context_is_not_treated_as_a_proven_task_context_alias():
    public=public_scene()
    evidence=check_reference_refusal({'intent':'abstain','reason':'missing orange bowl'},request(),public)
    source='''def policy():
    context = get_task_context()
    context = {"regions": []}
    for region in context["regions"]:
        if region["id"] == "orange_bowl":
            pass
'''
    brief=build_repair_brief(failure('refusal_contradicts_explicit_reference',{'reference_refusal':evidence}),public,source)
    assert brief['object_region_lookup_mismatches']==[]


def test_shadowed_context_parameter_is_not_assumed_to_be_the_observed_task_context():
    public=public_scene()
    evidence=check_reference_refusal({'intent':'abstain','reason':'missing orange bowl'},request(),public)
    source='''def inspect_regions(context):
    for region in context["regions"]:
        if region["id"] == "orange_bowl":
            return region
def policy():
    context = get_task_context()
    return None
'''
    brief=build_repair_brief(failure('refusal_contradicts_explicit_reference',{'reference_refusal':evidence}),public,source)
    assert brief['object_region_lookup_mismatches']==[]


def test_contact_failure_keeps_cause_unknown_and_labels_command_locations_as_candidates():
    gate=failure(evidence={'rehearsal':{'failed_action':{
        'method':'close_gripper','args':['red_ball'],'error':'Grasp failed: no two-pad contact in 480 steps'}}})
    gate['preflight']['events']=[{'method':'close_gripper','args':['red_ball'],'location':{'line':4,'column':4}}]
    source='def policy():\n    grasp = [.3, -.18, .03]\n    move_tcp([.3, -.18, .15])\n    close_gripper("red_ball")\n'
    brief=build_repair_brief(gate,public_scene(),source)
    assert brief['failure']['actual_call']=={'method':'close_gripper','args':['red_ball']}
    assert brief['failure']['source_location']['line'] is None
    assert brief['candidate_preflight_call_sites']==[{'line':4,'column':4}]
    assert any('does not identify the cause' in text for text in brief['unknowns'])
    assert any('must actually be commanded' in text for text in brief['required_changes'])
    assert any('do not invent an offset' in text for text in brief['unknowns'])


def test_invalid_shape_uses_recorded_source_error_and_precise_boundary_values():
    public=public_scene();public['task_context']['rules']['workspace_m']=[[.2,.65],[-.3,.3],[.015,.4]]
    gate=failure('invalid_api_request',{'actual':{'request':{'method':'move_tcp','args':[[.3,0,.01499]]}},
        'source_error':{'line':2,'column':4,'type':'ValueError','message':'bad coordinates'}})
    brief=build_repair_brief(gate,public,'def policy():\n    move_tcp([.3,0,.01499])\n')
    assert brief['failure']['source_location']['line']==2
    assert brief['failure']['source_line']=='    move_tcp([.3,0,.01499])'
    assert brief['failure']['actual_call']['args'][0][2]==.01499
    assert brief['public_geometry']['limits']['workspace_m'][2]==[.015,.4]
    assert any('do not silently clamp' in text for text in brief['required_changes'])


def test_invalid_source_is_reported_without_requiring_a_parseable_policy():
    gate=failure('whole_source_validation',{'source_error':{'line':1,'type':'SyntaxError','message':'invalid syntax'}})
    brief=build_repair_brief(gate,public_scene(),'def policy(:\n')
    assert brief['failure']['source_line']=='def policy(:'
    assert brief['object_region_lookup_mismatches']==[]


def test_historical_feedback_path_retains_v2_lowering_and_old_shape():
    gate=failure(evidence={'rehearsal':{'failed_action':{'method':'close_gripper',
        'args':['red_ball'],'error':'Grasp failed: no two-pad contact in 480 steps'}}})
    old=combined_repair_feedback(gate,public=public_scene(),source='def policy():\n    pass\n',
        directed_requirements=True,requirements_version='evidence-directed-repair-v2',targeted_diagnostics=False)
    assert 'repair_brief' not in old and old['verifier_diagnosis']['version']=='verifier-failure-diagnosis-v1'
    assert 'lower contact point' in str(old['repair_requirements']['edit_focus'])
    current=combined_repair_feedback(gate,public=public_scene(),source='def policy():\n    pass\n',directed_requirements=True)
    assert 'failure_focus' in current
    assert 'lower contact point' not in str(current['acceptance_conditions'])


def test_repair_metrics_separate_acceptance_recovery_and_preservation():
    rows=[]
    for task,before,after,gate,repaired in (
        ('recovered',False,True,'accept',1),('kept',True,True,'reject',1),
        ('lost',True,False,'reject',1),('accepted_but_failed',False,False,'accept',1),
        ('no_repair',False,False,None,0)):
        rows += [dict(task_id=task,condition='B',task_success=before),
            dict(task_id=task,condition='C',task_success=after,repair_gate=gate,repair_invocations=repaired)]
    metrics=_repair_metrics(rows)
    assert metrics['repair_invocations']==4
    assert metrics['verification_acceptance']==dict(numerator=2,denominator=4,rate=.5)
    assert metrics['recovery_of_B_failures']==dict(numerator=1,denominator=2,rate=.5)
    assert metrics['preservation_of_B_successes']==dict(numerator=1,denominator=2,rate=.5)
    empty=_repair_metrics([])
    assert empty['recovery_of_B_failures']['rate'] is None
