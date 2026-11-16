"""Paid A-only entry boundaries using a fake provider and no simulator."""
import json

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments import run_a_only as diagnostic


@pytest.mark.parametrize('extra_call', [False, True])
def test_a_diagnostic_records_one_call_and_refuses_a_second(tmp_path, monkeypatch, extra_call):
    provider = FakeProvider()
    root = tmp_path/'run'
    monkeypatch.setattr(diagnostic, 'runtime_sources', lambda: {'current.py': b'fixed source'})

    def fake_unit(directory, data, task_id, request, bounded, settings, **options):
        assert task_id == 'O01' and options['a_only'] is True
        assert options['should_act'] is True
        directory.mkdir(parents=True)
        bounded([], settings)
        if extra_call:
            bounded([], settings)
        return dict(status='completed', generation_invocations=1, repair_invocations=0,
                    execution_invocations=1, verification_rehearsals=0,
                    conditions={'A': {'status': 'completed'}})

    monkeypatch.setattr(diagnostic, 'run_conditions_v2', fake_unit)
    monkeypatch.setattr(diagnostic, 'validate_bundle_v2', lambda _: dict(
        status='valid', evaluations={'A': {'task_success': True}}, diagnostics={'A': {}}))
    if extra_call:
        with pytest.raises(RuntimeError, match='One-call allowance'):
            diagnostic.run_a_only(root, 'O01', provider, ModelSettings())
    else:
        result = diagnostic.run_a_only(root, 'O01', provider, ModelSettings())
        assert result['condition'] == 'A' and result['repair_invocations'] == 0
        assert result['evaluation']['task_success'] is True
    assert provider.calls == 1
    plan = json.loads((root/'plan.json').read_text())
    assert plan['budget']['initial_calls'] == 1 and plan['budget']['repair_calls'] == 0
    ledger = json.loads((root/'call_ledger.json').read_text())
    assert len(ledger['calls']) == 1 and ledger['calls'][0]['status'] == 'returned'
