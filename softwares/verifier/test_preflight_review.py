"""Private command checks reuse containment/protocol without legacy state rules."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from softwares.verifier import preflight
from softwares.verifier.snapshot import CommonRejection, UnresolvedObservation, copied_reply
from softwares.verifier.test_preflight_protocol import (
    SOURCE, _complete, _counters, _encode, _helper, _meta, _terminal, fixed_worker,
)
from softwares.verifier.test_snapshot import synthetic_snapshot


class CommandChecks:
    """Trusted fixed replies for protocol tests; no policy code is evaluated."""

    def __init__(self, snapshot):
        self.snapshot = deepcopy(snapshot)
        self.calls = []

    def reply(self, method, arguments):
        self.calls.append(('reply', method, deepcopy(arguments)))
        return copied_reply(self.snapshot, method, arguments, after_action=False)

    def check(self, event):
        self.calls.append(('check', event.name, event.attempted_actions))
        return None

    def finish(self, actions):
        self.calls.append(('finish', actions))
        return None


def action_then_query():
    first = _counters(api_calls=1, attempted_actions=1)
    second = _counters(api_calls=2, attempted_actions=1)
    records = [_helper('helper_enter'),
               dict(id=1, method='open_gripper', args=[], preflight_meta=_meta(first)),
               dict(id=2, method='get_object_info', args=['red_ball'], preflight_meta=_meta(second)),
               _helper('helper_exit', counters=second), _terminal(counters=second)]
    source = 'def policy():\n    open_gripper()\n    get_object_info("red_ball")\n'
    return source, _encode(records)


def test_private_adapter_handles_queries_actions_and_finish_without_snapshot_mutation(
        fixed_worker, monkeypatch):
    source, transcript = action_then_query()
    launches = fixed_worker(transcript)
    snapshot = synthetic_snapshot()
    before = deepcopy(snapshot)
    adapter = CommandChecks(snapshot)
    monkeypatch.setattr(preflight, 'load_core_rules', lambda *_: pytest.fail('Legacy DSL loaded'))
    monkeypatch.setattr(preflight, 'check_event', lambda *_a, **_k: pytest.fail('Legacy rule evaluated'))
    result = preflight.verify_policy(source, snapshot, _command_checks=adapter)
    assert result['status'] == 'accept' and result['accepted'] is True
    assert adapter.calls == [('reply', 'open_gripper', []), ('check', 'open_gripper', 1),
                             ('reply', 'get_object_info', ['red_ball']),
                             ('check', 'get_object_info', 1), ('finish', 1)]
    assert snapshot == before
    assert result['preflight']['live_dispatches'] == 0
    assert result['operational']['container_cleanup_confirmed'] is True
    assert '--network=none' in launches[0] and '--read-only' in launches[0]


def test_omitting_adapter_preserves_post_action_unknown_behavior(fixed_worker):
    source, transcript = action_then_query()
    fixed_worker(transcript)
    result = preflight.verify_policy(source, synthetic_snapshot())
    assert result['status'] == 'unverifiable'
    assert result['feedback']['evidence']['code'] == 'post_action_object_info'


def test_adapter_cannot_bypass_complete_source_validation(fixed_worker):
    fixed_worker(b'', forbid_launch=True)
    adapter = CommandChecks(synthetic_snapshot())
    source = 'def policy():\n    if False:\n        open("secret")\n'
    result = preflight.verify_policy(source, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == 'common_control_rejection'
    assert not adapter.calls
    assert result['operational']['worker_started'] is False


def test_adapter_cannot_bypass_common_coordinate_validation(fixed_worker):
    counts = _counters(api_calls=1, attempted_actions=1)
    fixed_worker(_encode([_helper('helper_enter'),
        dict(id=1, method='move_tcp', args=[[.9, 0, .2]], preflight_meta=_meta(counts))]))
    adapter = CommandChecks(synthetic_snapshot())
    result = preflight.verify_policy('def policy():\n    move_tcp([.9,0,.2])\n',
                                     synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == 'common_control_rejection'
    assert not adapter.calls
    assert result['preflight']['live_dispatches'] == 0


@pytest.mark.parametrize('kind', ['rule_violation', 'unverifiable'])
def test_adapter_finding_stops_without_finish_or_live_dispatch(fixed_worker, kind):
    source, transcript = action_then_query()
    fixed_worker(transcript)
    adapter = CommandChecks(synthetic_snapshot())
    finding = dict(rejection_kind=kind, reason='fixed command finding')
    adapter.check = lambda event: finding
    result = preflight.verify_policy(source, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == kind and result['accepted'] is False
    assert result['feedback'] == finding
    assert adapter.calls == [('reply', 'open_gripper', [])]
    assert result['preflight']['live_dispatches'] == 0
    assert result['operational']['container_cleanup_confirmed'] is True


def test_finish_can_require_human_review_for_a_zero_action_policy(fixed_worker):
    fixed_worker(_encode(_complete()))
    adapter = CommandChecks(synthetic_snapshot())
    adapter.finish = lambda actions: dict(rejection_kind='unverifiable', reason='needs intent confirmation')
    result = preflight.verify_policy(SOURCE, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == 'unverifiable'
    assert result['preflight']['complete'] is True
    assert result['preflight']['counters']['attempted_actions'] == 0


@pytest.mark.parametrize('error,status', [
    (CommonRejection('missing_object'), 'common_control_rejection'),
    (UnresolvedObservation('contact_required', 'red_ball'), 'unverifiable'),
])
def test_reply_preserves_common_and_unresolved_protocol_outcomes(fixed_worker, error, status):
    source, transcript = action_then_query()
    fixed_worker(transcript)
    adapter = CommandChecks(synthetic_snapshot())

    def reply(*_):
        raise error

    adapter.reply = reply
    result = preflight.verify_policy(source, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == status and result['accepted'] is False


@pytest.mark.parametrize('method', ['reply', 'check', 'finish'])
def test_adapter_implementation_failure_is_setup_error(fixed_worker, method):
    source, transcript = action_then_query()
    fixed_worker(transcript)
    adapter = CommandChecks(synthetic_snapshot())

    def broken(*_):
        raise RuntimeError('trusted implementation defect')

    setattr(adapter, method, broken)
    result = preflight.verify_policy(source, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == 'verifier_error' and result['accepted'] is False
    assert result['feedback'] is None
    assert result['error']['code'] == 'VerifierSetupError'


@pytest.mark.parametrize('finding', [{}, False, {'rejection_kind': 'accept'},
                                    {'rejection_kind': 'verifier_error'}])
def test_malformed_adapter_findings_cannot_authorize_execution(fixed_worker, finding):
    fixed_worker(_encode(_complete()))
    adapter = CommandChecks(synthetic_snapshot())
    adapter.finish = lambda actions: finding
    result = preflight.verify_policy(SOURCE, synthetic_snapshot(), _command_checks=adapter)
    assert result['status'] == 'verifier_error' and result['accepted'] is False


def test_missing_adapter_methods_are_setup_error_before_worker_launch(fixed_worker):
    fixed_worker(b'', forbid_launch=True)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot(),
                                     _command_checks=SimpleNamespace(reply=lambda *_: None))
    assert result['status'] == 'verifier_error'
    assert result['operational']['worker_started'] is False
