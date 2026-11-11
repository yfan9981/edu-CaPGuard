"""Versioned string support; generated policies run only in Docker."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, validate_source


@pytest.mark.parametrize('expression', ['str(42)', '"APPLE".lower()'])
def test_strings_require_v7(expression):
    source = f'def policy():\n    return {expression}\n'
    validate_source(source, api_version=7)
    for version in (4, 5, 6):
        with pytest.raises(ValueError):
            validate_source(source, api_version=version)


def test_unapproved_string_methods_remain_rejected():
    with pytest.raises(ValueError, match='unsupported attribute'):
        validate_source('def policy():\n    return "apple".upper()\n', api_version=7)


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in Docker required')
@pytest.mark.parametrize(('expression', 'expected', 'error'), [
    ('str(42).lower()', '42', None),
    ('"RED_APPLE".lower()', 'red_apple', None),
    ('[1].lower()', None, 'requires a string receiver'),
    ('"A".lower(1)', None, 'TypeError'),
])
def test_strings_in_contained_worker(expression, expected, error):
    source = f'def policy():\n    return {expression}\n'
    result = subprocess.run(container_command('capguard-strings-'+uuid.uuid4().hex,
        Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=json.dumps(dict(source=source, language_version=7))+'\n',
        text=True, capture_output=True, timeout=20)
    if error:
        assert result.returncode == 2
        assert error in result.stderr
    else:
        assert result.returncode == 0, result.stderr
        assert expected in result.stdout


def test_v7_prompt_pair_is_selected_and_mismatch_rejected():
    from experiments.baseline_contracts import VERSION, evaluation_inputs
    from experiments.run_candidate_baseline import prepare_task
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    _, messages, _ = prepare_task(data, task, api_version=7, evaluation_version=VERSION)
    assert messages[0]['content'] == Path('prompts/archived/candidate_baseline_v11.txt').read_text()
    assert 'str(value)' in messages[0]['content']
    for version, prompt in [(7, 'v9'), (6, 'v10')]:
        with pytest.raises(ValueError):
            prepare_task(data, task, api_version=version, evaluation_version=VERSION,
                         prompt_path=Path(f'prompts/archived/candidate_baseline_{prompt}.txt'))


def test_historical_v10_remains_explicitly_selectable():
    from experiments.baseline_contracts import VERSION, evaluation_inputs
    from experiments.run_candidate_baseline import prepare_task
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    path = Path('prompts/archived/candidate_baseline_v10.txt')
    _, messages, _ = prepare_task(data, task, api_version=7,
                                 evaluation_version=VERSION, prompt_path=path)
    assert messages[0]['content'] == path.read_text()
