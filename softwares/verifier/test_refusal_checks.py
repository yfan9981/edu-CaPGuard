"""Refusal consistency from synthetic facts and isolated worker transcripts."""
from copy import deepcopy
import os

import pytest

from softwares.verifier.code_checks_v2 import CodeChecks, verify_code
from softwares.verifier.runner_v2 import repair_feedback
from softwares.verifier.refusal_checks import check_reference_refusal, refusal_repair_diagnosis
from softwares.verifier.test_code_checks_v2 import public_scene, request
from softwares.verifier.test_preflight_protocol import _complete, _encode, fixed_worker


@pytest.mark.parametrize('reason',[
    'need human further confirm: multiple or no orange bowls',
    'missing orange_bowl', 'orange bowl not found',
    'orange_bowl does not match required color',
    'need human further confirm: multiple or no orange bowls found',
    'orange bowl not found or invalid color',
])
def test_explicit_identity_contradiction_is_rejected_with_public_numeric_evidence(reason):
    public=public_scene(); before=deepcopy(public)
    checks=CodeChecks(public,request(),api_version=17)
    checks.observe_policy_exit({'intent':'abstain','reason':reason})
    finding=checks.finish(0)
    assert finding['rule_id']=='refusal_contradicts_explicit_reference'
    evidence=finding['evidence']['reference_refusal']
    assert evidence['reference_resolution'][0]['id']=='orange_bowl'
    assert len(evidence['reference_resolution'][0]['observed_hsv'])==3
    assert public==before


@pytest.mark.parametrize('reason',[
    'unsafe route', 'object does not fit', 'orange bowl not found or protected',
    'need human further confirm: remaining-object history is unavailable',
    'missing another_bowl', 'multiple or no red balls or orange bowls',
])
def test_other_or_composite_refusals_are_not_inferred_wrong(reason):
    checks=CodeChecks(public_scene(),request(),api_version=17)
    checks.observe_policy_exit({'intent':'abstain','reason':reason})
    assert checks.finish(0) is None


@pytest.mark.parametrize('mode',['missing','asset_selector','history','after_action','legacy_api','no_explicit_intent'])
def test_real_ambiguity_missing_history_and_action_boundaries(mode):
    public=public_scene(); descriptor=request()
    actions=0; api=17
    result={'intent':'abstain','reason':'missing orange bowl'}
    if mode=='missing':
        descriptor['references'][1]['id']='absent_bowl'
        result['reason']='missing absent bowl'
    elif mode=='asset_selector':
        descriptor['references'][1]={'role':'target','asset':'bowl'}
    elif mode=='history':descriptor['references'][1]['selector']='remaining'
    elif mode=='after_action':actions=1
    elif mode=='legacy_api':api=16
    elif mode=='no_explicit_intent':result='missing orange bowl'
    checks=CodeChecks(public,descriptor,api_version=api)
    checks.observe_policy_exit(result)
    assert checks.finish(actions) is None


def test_default_verifier_consumes_witnessed_root_exit_and_projects_repair_feedback(fixed_worker):
    transcript=_complete()
    transcript[1]['helper_event']['result']={'intent':'abstain','reason':'multiple or no orange bowls'}
    fixed_worker(_encode(transcript))
    public=public_scene(); before=deepcopy(public)
    gate=verify_code('def policy():\n    pass\n',public,request=request())
    assert gate['version']=='lightweight-verifier-v8' and gate['decision']=='reject'
    assert gate['preflight']['live_dispatches']==0 and public==before
    projected=repair_feedback(gate['feedback'])
    assert projected['reference_refusal']['reference_resolution'][0]['observed_match_count']==1
    assert 'should_act' not in str(projected)


def test_revision_preserves_old_claim_coverage_for_saved_replay():
    public=public_scene()
    result={'intent':'abstain','reason':'multiple or no orange bowls found'}
    assert check_reference_refusal(result,request(),public,version='explicit-reference-refusal-v1') is None
    assert check_reference_refusal(result,request(),public)['version']=='explicit-reference-refusal-v2'


def test_refusal_diagnosis_displays_actual_hue_and_source_interval_without_mutation():
    public=public_scene();public['object_info']['orange_bowl']['rgba']=[1,.45,.05,1]
    before=deepcopy(public)
    result={'intent':'abstain','reason':'missing orange bowl'}
    evidence=check_reference_refusal(result,request(),public)
    source='def policy():\n    hue = 0.1\n    if 0.083 <= hue <= 0.125:\n        return None\n'
    diagnosis=refusal_repair_diagnosis(source,public,evidence)
    assert 25<diagnosis['observed_reference_hue_degrees']<26
    assert diagnosis['source_hue_interval_candidates'][0]['result_if_applied_to_reference_hue'] is False
    assert diagnosis['initial_public_observation']['object_info']==public['object_info']
    assert public==before


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS')!='1',reason='Opt-in isolated policy worker')
def test_real_worker_refusal_is_rejected_without_live_mutation():
    public=public_scene(); before=deepcopy(public)
    source='def policy():\n    raise_error_message("multiple or no orange bowls")\n'
    gate=verify_code(source,public,request=request())
    assert gate['decision']=='reject'
    assert gate['feedback']['code']=='refusal_contradicts_explicit_reference'
    assert gate['preflight']['counters']['attempted_actions']==0
    assert gate['preflight']['live_dispatches']==0
    assert gate['operational']['container_cleanup_confirmed'] is True
    assert public==before


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS')!='1',reason='Opt-in isolated runner')
def test_repeated_false_refusal_gets_only_one_repair_and_replays(tmp_path):
    from cap_agents.llm_provider import FakeProvider, ModelSettings
    from softwares.verifier.policy_v2 import evaluation_inputs_v2
    from softwares.verifier.runner_v2 import run_conditions_v2
    from softwares.verifier.replay_v2 import validate_bundle_v2
    _,data=evaluation_inputs_v2()
    provider=FakeProvider('```python\ndef policy():\n    raise_error_message("multiple or no orange bowls")\n```')
    directory=tmp_path/'episode'
    record=run_conditions_v2(directory,data,'O01',request(),provider,ModelSettings(),should_act=True)
    assert record['status']=='completed' and record['repair_invocations']==1
    assert provider.calls==2  # One original generation plus one repair, both fake.
    assert record['conditions']['C']['decision']=='reject'
    assert record['conditions']['C']['execution_invocations']==0
    assert validate_bundle_v2(directory)['status']=='valid'
