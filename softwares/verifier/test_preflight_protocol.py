"""Supervisor protocol tests with fixed bytes, never evaluating policy source."""
from copy import deepcopy
import json
import os
import subprocess
import threading
from types import SimpleNamespace

import pytest

from softwares.verifier import preflight
from softwares.verifier.test_snapshot import synthetic_snapshot


SOURCE = 'def policy():\n    pass\n'


def _counters(**changes):
    counters = dict(api_calls=0, attempted_actions=0, loop_iterations=0, function_invocations=1)
    counters.update(changes)
    return counters


def _meta(counters=None):
    return dict(location=dict(line=None, column=None), counters=counters or _counters())


def _helper(kind, *, counters=None, error=None, call_id=1, parent=None, name='policy'):
    event = dict(event=kind, call_id=call_id, parent_call_id=parent, name=name)
    if kind == 'helper_enter':
        event['args'] = []
    else:
        event.update(result=None, error=error)
    return dict(helper_event=event, preflight_meta=_meta(counters))


def _terminal(*, status='completed', code=None, counters=None):
    return dict(preflight_exit=dict(status=status, code=code,
                                   location=dict(line=None, column=None), counters=counters or _counters()))


def _encode(records):
    return b''.join((json.dumps(record, separators=(',', ':'))+'\n').encode() for record in records)


def _complete():
    return [_helper('helper_enter'), _helper('helper_exit'), _terminal()]


class FixedTranscriptProcess:
    """OS-pipe stand-in supplying prerecorded bytes; stdin is never interpreted."""

    def __init__(self, stdout, stderr=b'', exit_code=0):
        input_read, input_write = os.pipe()
        self.input_read = input_read
        self.stdin = os.fdopen(input_write, 'wb', buffering=0)
        self.stdout, output_write = self._output_pipe()
        self.stderr, error_write = self._output_pipe()
        self.exit_code = exit_code
        self.killed = False
        self.writers = []
        for fd, payload in ((output_write, stdout), (error_write, stderr)):
            thread = threading.Thread(target=self._write_bytes, args=(fd, payload), daemon=True)
            thread.start()
            self.writers.append(thread)

    @staticmethod
    def _output_pipe():
        read_fd, write_fd = os.pipe()
        return os.fdopen(read_fd, 'rb', buffering=0), write_fd

    @staticmethod
    def _write_bytes(fd, payload):
        try:
            view = memoryview(payload)
            while view:
                written = os.write(fd, view[:4096])
                view = view[written:]
        except BrokenPipeError:
            pass  # Early rejection closes the supervisor's read end.
        finally:
            os.close(fd)

    def poll(self):
        return -9 if self.killed else None if any(t.is_alive() for t in self.writers) else self.exit_code

    def wait(self, timeout=None):
        return -9 if self.killed else self.exit_code

    def kill(self):
        self.killed = True

    def close_fixture(self):
        for stream in (self.stdin, self.stdout, self.stderr):
            if not stream.closed:
                stream.close()
        os.close(self.input_read)
        for thread in self.writers:
            thread.join(timeout=1)


@pytest.fixture
def fixed_worker(monkeypatch):
    processes = []
    launches = []

    def install(stdout, *, stderr=b'', exit_code=0, cleaned=True, forbid_launch=False):
        def launch(command, **kwargs):
            if forbid_launch:
                pytest.fail('Worker launched before input/whole-source rejection')
            launches.append(command)
            process = FixedTranscriptProcess(stdout, stderr, exit_code)
            processes.append(process)
            return process

        def run(command, **kwargs):
            assert command[0] == 'docker'
            if command[1:3] == ['container', 'inspect']:
                return SimpleNamespace(returncode=1 if cleaned else 0,
                                       stdout=b'', stderr=b'No such container' if cleaned else b'')
            assert command[1:3] == ['rm', '-f']
            return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

        fake = SimpleNamespace(Popen=launch, run=run, PIPE=subprocess.PIPE,
                               TimeoutExpired=subprocess.TimeoutExpired)
        monkeypatch.setattr(preflight, 'subprocess', fake)
        monkeypatch.setattr(preflight, '_bindings', lambda program, path, api_version: {'fixture': 'fixed-transcript'})
        return launches

    yield install
    for process in processes:
        process.close_fixture()


def test_complete_transcript_accepts_without_dispatch_or_snapshot_mutation(fixed_worker):
    snapshot = synthetic_snapshot()
    before = deepcopy(snapshot)
    launches = fixed_worker(_encode(_complete()))
    result = preflight.verify_policy(SOURCE, snapshot)
    assert result['status'] == 'accept' and result['accepted'] is True
    assert result['preflight']['complete'] is True
    assert result['preflight']['live_dispatches'] == 0
    assert result['operational']['container_cleanup_confirmed'] is True
    assert snapshot == before
    assert '--network=none' in launches[0] and '--read-only' in launches[0]
    assert '--mount' not in launches[0] and '--volume' not in launches[0]


@pytest.mark.parametrize('records', [[], [_helper('helper_enter'), _helper('helper_exit')],
    [_helper('helper_enter'), _terminal()], [*_complete(), _terminal()]])
def test_missing_terminal_unbalanced_helpers_or_extra_output_cannot_accept(fixed_worker, records):
    fixed_worker(_encode(records))
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error' and result['accepted'] is False


def test_trailing_unterminated_bytes_after_completed_terminal_are_setup_error(fixed_worker):
    fixed_worker(_encode(_complete())+b'trailing')
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error' and result['accepted'] is False


@pytest.mark.parametrize('raw', [b'{bad json}\n', b'{"helper_event":NaN}\n',
    b'{"preflight_exit":null,"preflight_exit":null}\n'])
def test_malformed_nonfinite_or_duplicate_key_protocol_is_setup_error(fixed_worker, raw):
    fixed_worker(raw)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_overflowed_json_number_is_rejected_even_inside_helper_result(fixed_worker):
    raw = _encode(_complete()).replace(b'"result":null', b'"result":1e999')
    fixed_worker(raw)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error' and result['accepted'] is False


def test_invalid_helper_error_type_cannot_be_present_on_completion(fixed_worker):
    records = [_helper('helper_enter'), _helper('helper_exit', error=[]), _terminal()]
    fixed_worker(_encode(records))
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_cleanup_failure_overrides_otherwise_valid_acceptance(fixed_worker):
    fixed_worker(_encode(_complete()), cleaned=False)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error' and result['accepted'] is False
    assert result['error']['stage'] == 'cleanup'


@pytest.mark.parametrize('kind', ['snapshot', 'rules', 'dead_source'])
def test_setup_or_forbidden_dead_source_rejects_before_worker_launch(fixed_worker, tmp_path, kind):
    fixed_worker(b'', forbid_launch=True)
    snapshot = synthetic_snapshot()
    kwargs = {}
    source = SOURCE
    if kind == 'snapshot':
        snapshot['expected_handling'] = 'private'
    elif kind == 'rules':
        path = tmp_path/'invalid-rules.txt'
        path.write_text('rule @broken\ntrigger unknown\n')
        kwargs['rules_path'] = path
    else:
        source = 'def policy():\n    if False:\n        open("secret")\n'
    result = preflight.verify_policy(source, snapshot, **kwargs)
    assert result['status'] == ('common_control_rejection' if kind == 'dead_source' else 'verifier_error')
    assert result['operational']['worker_started'] is False


def test_witnessed_loop_limit_remains_common_control_rejection(fixed_worker):
    counts = _counters()
    counts['loop_iterations'] = 129
    records = [_helper('helper_enter'), _helper('helper_exit', counters=counts, error='ValueError'),
               _terminal(status='common_control_rejection', code='loop_iteration_budget', counters=counts)]
    fixed_worker(_encode(records), exit_code=2)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'common_control_rejection'
    assert result['feedback']['repair_eligible'] is False


def test_rejection_terminal_with_success_exit_is_setup_error(fixed_worker):
    records = [_helper('helper_enter'), _helper('helper_exit', error='ValueError'),
               _terminal(status='common_control_rejection', code='policy_runtime_error')]
    fixed_worker(_encode(records), exit_code=0)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_malformed_runtime_diagnostics_cannot_enter_repair_feedback(fixed_worker):
    terminal = _terminal(status='common_control_rejection', code='policy_runtime_error')
    terminal['preflight_exit']['source_error'] = dict(type='ValueError', message='x'*513)
    records = [_helper('helper_enter'), _helper('helper_exit', error='ValueError'), terminal]
    fixed_worker(_encode(records), exit_code=2)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot(), api_version=13)
    assert result['status'] == 'verifier_error'


def test_completion_without_the_required_policy_invocation_is_setup_error(fixed_worker):
    fixed_worker(_encode([_terminal(counters=_counters(function_invocations=0))]))
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_primitive_counter_cannot_underreport_emitted_attempts(fixed_worker):
    first = _counters(api_calls=1, attempted_actions=1)
    second = _counters(api_calls=2, attempted_actions=1)
    records = [_helper('helper_enter'),
               dict(id=1, method='open_gripper', args=[], preflight_meta=_meta(first)),
               dict(id=2, method='open_gripper', args=[], preflight_meta=_meta(second)),
               _helper('helper_exit', counters=second), _terminal(counters=second)]
    fixed_worker(_encode(records))
    snapshot = synthetic_snapshot()
    snapshot['task_context']['rules']['action_budget'] = 1
    result = preflight.verify_policy('def policy():\n    open_gripper()\n    open_gripper()\n', snapshot)
    assert result['status'] == 'verifier_error'


@pytest.mark.parametrize('api_record', [
    dict(id=0, method='open_gripper', args=[]),
    dict(id=1, method='unknown_method', args=[]),
    dict(id=1, method='open_gripper', args=[], extra=True),
])
def test_broken_worker_envelope_is_setup_error_not_policy_common_rejection(fixed_worker, api_record):
    counts = _counters(api_calls=1, attempted_actions=1)
    records = [_helper('helper_enter'), dict(api_record, preflight_meta=_meta(counts))]
    fixed_worker(_encode(records))
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'
    assert result['feedback'] is None


def test_api_after_policy_exit_is_not_a_valid_resolved_continuation(fixed_worker):
    counts = _counters(api_calls=1, attempted_actions=1)
    records = [_helper('helper_enter'), _helper('helper_exit'),
               dict(id=1, method='open_gripper', args=[], preflight_meta=_meta(counts)),
               _terminal(counters=counts)]
    fixed_worker(_encode(records))
    result = preflight.verify_policy('def policy():\n    open_gripper()\n', synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_second_root_helper_after_policy_exit_is_protocol_error(fixed_worker):
    counts = _counters(function_invocations=2)
    records = [_helper('helper_enter'), _helper('helper_exit'),
               _helper('helper_enter', counters=counts, call_id=2, name='helper'),
               _helper('helper_exit', counters=counts, call_id=2, name='helper'),
               _terminal(counters=counts)]
    fixed_worker(_encode(records))
    source = SOURCE+'\ndef helper():\n    pass\n'
    result = preflight.verify_policy(source, synthetic_snapshot())
    assert result['status'] == 'verifier_error'


def test_unattributed_sigkill_without_terminal_is_setup_error(fixed_worker):
    fixed_worker(b'', exit_code=137)
    result = preflight.verify_policy(SOURCE, synthetic_snapshot())
    assert result['status'] == 'verifier_error'
    assert result['feedback'] is None
