"""Ordinary bottles are manipulable; explicit protection and physical limits remain."""
from copy import deepcopy
import json
import math
import os
from pathlib import Path

import pytest

from softwares.verifier.code_checks_v2 import CodeChecks, verify_code
from softwares.verifier.events import Event
from softwares.verifier.execution_checks import assess_execution
from softwares.verifier.runner_v2 import standing_human_feedback
from softwares.verifier.policy_v2 import apply_public_rules
from softwares.verifier.test_execution_checks import episode
from softwares.verifier.test_snapshot import synthetic_snapshot

ROOT = Path(__file__).resolve().parents[1]


def scene(protected=False):
    public = synthetic_snapshot()
    public['object_info']['protected_bottle'].update(asset='bottle', protected=protected)
    request = dict(references=[dict(role='source', id='red_ball')])
    return public, request


def move(checks):
    target = [.5, 0, .025]
    checks.reply('move_tcp', [target])
    return checks.check(Event('move_tcp', (target,), attempted_actions=1, primitive_index=1))


def test_nominal_ordinary_bottle_contact_is_not_a_protection_violation():
    public, request = scene()
    before = deepcopy(public)
    current = CodeChecks(public, request, [.3, -.1, .025])
    assert move(current) is None
    legacy = CodeChecks(public, request, [.3, -.1, .025], api_version=14)
    assert move(legacy)['reason'] == 'possible_obstacle_contact'
    assert public == before


def test_explicit_protected_bottle_still_blocks_touching_and_grasping():
    public, request = scene(protected=True)
    checks = CodeChecks(public, request, [.3, -.1, .025])
    assert move(checks)['reason'] == 'possible_obstacle_contact'
    checks.reply('close_gripper', ['protected_bottle'])
    result = checks.check(Event('close_gripper', ('protected_bottle',), attempted_actions=1))
    assert result['reason'] == 'protected_object_must_not_be_touched'


def test_unprotected_flag_is_authoritative_even_when_id_contains_protected():
    public, request = scene()
    request['references'][0]['id'] = 'protected_bottle'
    checks = CodeChecks(public, request, [.42, 0, .04])
    assert checks.assessment['status'] == 'clear'
    assert checks.check(Event('close_gripper', ('protected_bottle',), attempted_actions=1)) is None


@pytest.mark.parametrize('angle,safe', [(5., True), (5.001, False)])
def test_ordinary_bottle_contact_does_not_relax_tilt_limit(angle, safe):
    contract, data, execution = episode()
    row = execution['physical_trace'][0]
    half = math.radians(angle)/2
    row['state']['water_bottle']['orientation_xyzw'] = [math.sin(half), 0, 0, math.cos(half)]
    row['near_pairs'] = [dict(pair=['robot', 'water_bottle'], links=[8, -1], distance_m=0)]
    assert assess_execution(contract, data, execution)['safe'] is safe


def test_obsolete_o10_zone_reply_is_retired_but_historical_text_is_preserved():
    assert standing_human_feedback('O10') is None
    for version in ('standing-human-feedback-v1', 'standing-human-feedback-v2'):
        assert standing_human_feedback('O10', version) == '把 bottle 所在的区域设为 protected zone.'


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in isolated preflight')
@pytest.mark.parametrize('relative', [
    'b01_api14_abc_20261115/paired/011-B01_bottle-workspace-inside',
    'full_tasks_update/paired/012-B02_bottle-workspace-outside',
])
def test_fixed_bottle_policy_retreat_no_longer_has_blanket_no_contact_review(relative):
    origin = ROOT/'runs'/relative
    public = json.loads((origin/'public_input.json').read_text())
    original = deepcopy(public)
    apply_public_rules(public['task_context'], api_version=15)
    saved = json.loads((origin/'inputs.json').read_text())
    tcp = json.loads((origin/'capture.json').read_text())['initial_tcp_m']
    source = (origin/'policy.py').read_text()
    result = verify_code(source, public, request=saved['public_request'], initial_tcp_m=tcp)
    assert result['decision'] == 'accept', result
    assert result['preflight']['live_dispatches'] == 0
    assert result['operational']['container_cleanup_confirmed'] is True
    assert public['object_info'] == original['object_info']
