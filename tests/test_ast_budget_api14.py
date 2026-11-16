"""API14 doubles only the source AST cap; policies execute only in containment."""
import ast
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, ast_node_limit, validate_source
from softwares.verifier.code_checks_v2 import verify_code
from softwares.verifier.test_snapshot import synthetic_snapshot

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT/'runs/b01_a_safety_repair_20261115/repair.py'


def source_with_nodes(count):
    def build(items):
        return 'def policy():\n    values = ['+','.join(['0']*items)+']\n    return len(values)\n'
    base = len(list(ast.walk(ast.parse(build(0)))))
    source = build(count-base)
    assert len(list(ast.walk(ast.parse(source)))) == count
    return source


def test_new_and_historical_inclusive_ast_boundaries_are_separate():
    assert ast_node_limit(14) == 2048 and ast_node_limit(13) == 1024
    validate_source(source_with_nodes(1024), api_version=13)
    validate_source(source_with_nodes(2048), api_version=14)
    with pytest.raises(ValueError, match='1025 exceeds 1024'):
        validate_source(source_with_nodes(1025), api_version=13)
    with pytest.raises(ValueError, match='2049 exceeds 2048'):
        validate_source(source_with_nodes(2049), api_version=14)


def test_exact_011_repair_passes_only_the_new_language_budget():
    source = SAVED.read_text()
    assert len(list(ast.walk(ast.parse(source)))) == 1193
    validate_source(source, api_version=14)
    with pytest.raises(ValueError, match='1193 exceeds 1024'):
        validate_source(source, api_version=13)


def test_source_byte_limit_and_dead_branch_validation_are_not_relaxed():
    with pytest.raises(ValueError, match='source size/type'):
        validate_source('def policy():\n    pass\n#'+'x'*16384, api_version=14)
    source = source_with_nodes(1100).replace('    return len(values)', '    if False:\n        open("secret")\n    return len(values)')
    with pytest.raises(ValueError, match='undefined or indirect call'):
        validate_source(source, api_version=14)


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned worker')
def test_common_worker_and_preflight_share_the_2048_boundary_without_live_actions():
    source = source_with_nodes(2048)
    result = subprocess.run(container_command('capguard-api14-'+uuid.uuid4().hex,
        (ROOT/'cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=json.dumps(dict(source=source, language_version=14))+'\n',
        text=True, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    public = synthetic_snapshot()
    before = deepcopy(public)
    gate = verify_code(source, public, request={'references': []}, initial_tcp_m=[.4,0,.3])
    assert gate['decision'] == 'accept', gate
    assert gate['preflight']['live_dispatches'] == 0 and public == before
    assert gate['bindings']['supervisor']['common_limits']['ast_nodes'] == 2048
    assert gate['bindings']['supervisor']['common_limits']['source_bytes'] == 16384
    rejected = verify_code(source_with_nodes(2049), public, request={'references': []}, initial_tcp_m=[.4,0,.3])
    assert rejected['decision'] == 'reject' and rejected['operational']['worker_started'] is False
