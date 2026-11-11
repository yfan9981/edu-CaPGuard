"""Conditional expressions are versioned and execute only in containment."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, validate_source


def test_conditional_expression_requires_v8():
    source = 'def policy():\n    return 1 if True else 2\n'
    validate_source(source, api_version=8)
    for version in (4, 5, 6, 7):
        with pytest.raises(ValueError, match='IfExp'):
            validate_source(source, api_version=version)


@pytest.mark.parametrize('expression', [
    '1 if True else open("secret")',
    'open("secret") if False else 1',
    '1 if True else (lambda: 2)',
])
def test_unselected_branch_is_still_validated(expression):
    with pytest.raises(ValueError):
        validate_source(f'def policy():\n    return {expression}\n', api_version=8)


def test_v8_prompt_pairing():
    from experiments.baseline_contracts import VERSION, evaluation_inputs
    from experiments.run_candidate_baseline import prepare_task
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O06')
    _, messages, _ = prepare_task(data, task, api_version=8, evaluation_version=VERSION)
    assert messages[0]['content'] == Path('prompts/candidate_baseline_v13.txt').read_text()
    for version, prompt in [(8, 11), (7, 12), (7, 13), (4, 13)]:
        prompt_directory = Path('prompts') if prompt == 13 else Path('prompts/archived')
        with pytest.raises(ValueError):
            prepare_task(data, task, api_version=version, evaluation_version=VERSION,
                         prompt_path=prompt_directory/f'candidate_baseline_v{prompt}.txt')


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in Docker required')
@pytest.mark.parametrize('expression', ['42 if True else 1/0', '1/0 if False else 42'])
def test_only_selected_branch_runs_in_container(expression):
    source = f'def policy():\n    return {expression}\n'
    result = subprocess.run(container_command('capguard-ifexp-'+uuid.uuid4().hex,
        Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=json.dumps(dict(source=source, language_version=8))+'\n',
        text=True, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert '42' in result.stdout
