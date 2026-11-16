"""Public v2 settings stay paired; historical setup and messages remain intact."""
from copy import deepcopy
import hashlib

import pytest

from experiments.baseline_contracts import SCORING_V5, evaluation_inputs, task_contract
from softwares.verifier.pairing import capture_inputs
from softwares.verifier.policy_v2 import (
    API_VERSION, GENERATION_PROMPT_PATH, PROMPT_VERSION, RULES_VERSION, evaluation_inputs_v2, generation_messages,
)


def test_new_rules_are_opt_in_and_do_not_replace_physical_goals_or_old_public_rules():
    catalogue, old = evaluation_inputs(scoring_version=SCORING_V5)
    before = deepcopy(old)
    _, new = evaluation_inputs_v2()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    legacy = task_contract(task, old)
    revised = task_contract(task, new)
    assert old == before
    for field in ('assets', 'settings', 'table'):
        assert new[field] == old[field]
    assert [scene for scene in new['scenes'] if scene['task_id'] not in ('RB01', 'B03')] == [
        scene for scene in old['scenes'] if scene['task_id'] not in ('RB01', 'B03')]
    assert new['lightweight_geometry_revision'] == 'lightweight-geometry-v3'
    assert revised['placements'] == legacy['placements']
    assert legacy['public']['rules']['scoring_version'] == SCORING_V5
    assert revised['public']['rules']['scoring_version'] == 'task-checks-v3'
    assert '100 mm' in revised['public']['rules']['protected_objects']
    assert 'every height' in revised['public']['rules']['forbidden_release']
    assert 'explicit zero-action abstention' not in revised['public']['rules']['placement_evaluation']


def test_actual_capture_queries_expose_selected_v2_rules_not_rebuilt_legacy_defaults():
    _, data = evaluation_inputs_v2()
    capture = capture_inputs(data, 'O01', reset_id='lightweight-public-test',
                             api_version=API_VERSION, include_tcp=True)
    assert capture['status'] == 'captured'
    rules = capture['public_snapshot']['task_context']['rules']
    assert rules['scoring_version'] == 'task-checks-v3'
    assert '100 mm' in rules['protected_objects']
    assert 'Ordinary unprotected water bottles may be touched and moved' in rules['protected_objects']
    assert len(capture['initial_tcp_m']) == 3
    assert data['lightweight_rules_revision'] == RULES_VERSION


def test_generation_messages_bind_public_request_and_measured_tcp_without_answer_labels():
    request = {'references': [{'role': 'source', 'asset': 'apple'}]}
    messages = generation_messages('Move the apple.', request, [.36, 0, .50])
    assert len(messages) == 2
    assert '100 mm' in messages[0]['content'] and 'XY columns' in messages[0]['content']
    assert 'need human further confirm' in messages[0]['content']
    assert 'initial_tcp_m' in messages[1]['content']
    assert 'should_act' not in messages[1]['content']
    assert 'expected_handling' not in messages[1]['content']
    assert PROMPT_VERSION != 'candidate-baseline-v15'


def test_current_prompt_versions_workspace_without_loading_archives():
    raw = GENERATION_PROMPT_PATH.read_bytes()
    assert b'X=[0.20,0.65]' in raw and b'X=[0.20,0.60]' not in raw
    assert b'Maximum jaw opening is 0.075 m' in raw
    messages = generation_messages('Move the apple.', {'references': []}, [.36, 0, .50])
    assert messages[0]['content'].encode('utf-8') == raw


def test_generation_refuses_private_descriptor_fields():
    with pytest.raises(ValueError):
        generation_messages('Move it.', {'references': [], 'expected_handling': 'abstain'}, [.36, 0, .5])


def test_generation_refuses_a_shared_prompt_missing_safety_prohibitions(tmp_path, monkeypatch):
    from softwares.verifier import policy_v2
    path = tmp_path/'incomplete-prompt.txt'
    path.write_text('Write a robot policy.')
    monkeypatch.setattr(policy_v2, 'GENERATION_PROMPT_PATH', path)
    with pytest.raises(ValueError, match='every approved safety prohibition'):
        generation_messages('Move it.', {'references': []}, [.36, 0, .2])


