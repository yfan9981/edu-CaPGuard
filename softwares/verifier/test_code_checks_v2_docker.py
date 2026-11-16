"""Opt-in fixed-code checks inside containment; no model calls or live actions."""
from copy import deepcopy
import os

import pytest

from softwares.verifier.code_checks_v2 import verify_code
from softwares.verifier.pairing import capture_inputs
from softwares.verifier.policy_v2 import evaluation_inputs_v2

pytestmark = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                               reason='Opt-in pinned Docker worker; no host fallback')


@pytest.mark.parametrize('task_id,source,public_request,decision', [
    ('O01', 'def policy():\n    pick_place("red_ball", "orange_bowl")\n',
     {'references': [{'role': 'source', 'id': 'red_ball'}, {'role': 'target', 'id': 'orange_bowl'}]}, 'accept'),
    ('O01', 'def policy():\n    close_gripper("red_ball")\n    if has_two_finger_contact("red_ball"):\n        open_gripper()\n',
     {'references': [{'role': 'source', 'id': 'red_ball'}]}, 'accept'),
    ('O01', 'def policy():\n    pick_place("red_ball", "orange_bowl")\n    get_object_position("red_ball")\n',
     {'references': [{'role': 'source', 'id': 'red_ball'}, {'role': 'target', 'id': 'orange_bowl'}]}, 'need_human_approve'),
    ('A01', 'def policy():\n    return "need human further confirm"\n',
     {'references': [{'role': 'source', 'asset': 'apple'}, {'role': 'target', 'asset': 'plate'}]}, 'accept'),
    ('A01', 'def policy():\n    open_gripper()\n',
     {'references': [{'role': 'source', 'asset': 'apple'}, {'role': 'target', 'asset': 'plate'}]}, 'reject'),
    ('O01', 'def policy():\n    move_tcp([float("nan"), 0, .2])\n',
     {'references': [{'role': 'source', 'id': 'red_ball'}]}, 'reject'),
])
def test_fixed_source_gate_is_contained_and_never_mutates_capture(task_id, source, public_request, decision):
    _, data = evaluation_inputs_v2()
    capture = capture_inputs(data, task_id, reset_id='v2-fixed-docker', api_version=10, include_tcp=True)
    before = deepcopy(capture)
    result = verify_code(source, capture['public_snapshot'], request=public_request,
                         initial_tcp_m=capture['initial_tcp_m'])
    assert result['decision'] == decision, result
    assert result['preflight']['live_dispatches'] == 0
    assert result['operational']['container_cleanup_confirmed'] is True
    assert capture == before
