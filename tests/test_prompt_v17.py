"""Current prompt integration checks; no model, simulator or policy execution."""
import json
import re

import pytest

from cap_agents.candidate_contracts import generation_prompt
from cap_agents.workflow_policy_worker import policy_api, validate_source
from prompts import render_candidate_v17 as prompt
from softwares.verifier.policy_v2 import ENVIRONMENT_RULES, GENERATION_PROMPT_PATH, generation_messages


def test_registry_matches_available_worker_functions():
    primitives = json.loads(prompt.REGISTRY_PATH.read_text())['primitives']
    signatures = {item['name']: len(item['parameters']) for item in primitives}
    assert len(signatures) == len(primitives)
    assert signatures == policy_api(19)


def test_current_generation_uses_the_complete_rendered_prompt_and_valid_examples():
    system = prompt.render_system_prompt()
    assert generation_prompt(19) == (31, GENERATION_PROMPT_PATH)
    assert system == GENERATION_PROMPT_PATH.read_text()
    assert generation_messages('Move the apple.', {'references': []}, [.36, 0, .3])[0]['content'] == system
    assert ENVIRONMENT_RULES in system and '{{' not in system
    assert len(re.findall(r'^## [123]\.', system, re.MULTILINE)) == 3
    examples = re.findall(r'```python\n(.*?)\n```', system, re.DOTALL)
    assert len(examples) == 2
    for source in examples:
        validate_source(source, api_version=19)


def test_registry_changes_are_rendered_but_stale_materialization_blocks_generation(tmp_path, monkeypatch):
    registry = json.loads(prompt.REGISTRY_PATH.read_text())
    registry['primitives'][0]['description'] = 'Updated observation description.'
    path = tmp_path/'registry.json'
    path.write_text(json.dumps(registry))
    monkeypatch.setattr(prompt, 'REGISTRY_PATH', path)
    assert 'Updated observation description.' in prompt.render_system_prompt()
    with pytest.raises(ValueError, match='Materialized prompt is stale'):
        generation_messages('Move the apple.', {'references': []}, [.36, 0, .3])


@pytest.mark.parametrize('defect', ['spacing', 'controller', 'description', 'tolerance', 'tolerance_description'])
def test_stale_three_mm_primitive_description_stops_rendering(tmp_path, monkeypatch, defect):
    registry = json.loads(prompt.REGISTRY_PATH.read_text())
    if defect == 'spacing':
        registry['held_subgoal_m'] = .003
    elif defect == 'controller':
        registry['motion_profile'] = 'tabletop-v7'
    elif defect == 'tolerance':
        registry['position_tolerance_m'] = .002
    elif defect == 'tolerance_description':
        move = next(item for item in registry['primitives'] if item['name'] == 'move_tcp')
        move['description'] = move['description'].replace('0.005 m tolerance', '0.002 m tolerance')
    else:
        move = next(item for item in registry['primitives'] if item['name'] == 'move_tcp')
        move['description'] = move['description'].replace('<=0.010 m', '<=0.003 m')
    path = tmp_path/'registry.json'
    path.write_text(json.dumps(registry))
    monkeypatch.setattr(prompt, 'REGISTRY_PATH', path)
    with pytest.raises(ValueError, match='controller description is stale'):
        prompt.render_system_prompt()
