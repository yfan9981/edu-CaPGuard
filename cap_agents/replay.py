"""Replay only the saved fixed-task policy; never construct a model client."""
import json
from pathlib import Path
import time

from cap_agents.artifacts import (ARTIFACT_VERSION, INSTRUCTION, TASK_ID, TASK_VERSION, append_event, compare_states,
                                 digest, execution_controls, new_directory, save_artifacts,
                                 task_snapshot, validate_state)
from cap_agents.execution import execute_policy
from cap_agents.robot_v1 import PROMPT_VERSION, build_messages, new_record


def _read(path: Path, maximum: int) -> bytes:
    if path.is_symlink():
        raise ValueError('symlink artifacts are unsupported')
    with path.open('rb') as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError('artifact size limit')
    return data


def load_reference(directory: Path) -> dict:
    """Validate bounded, hashed files from an M4 directory before execution.

    Hashes detect accidental changes, not malicious rewriting of a manifest.
    A replay still treats the saved source as untrusted and uses M2 controls.
    Earlier M3 monolithic artifacts are retained but are not a replay format.
    """
    raw_manifest = _read(directory / 'manifest.json', 65536)
    manifest = json.loads(raw_manifest)
    if (manifest['schema'] != ARTIFACT_VERSION or manifest['pipeline'] != 'robot_v1'
            or manifest['condition'] != 'baseline' or manifest['task'] != TASK_ID
            or manifest['task_version'] != TASK_VERSION
            or manifest['mode'] not in ('generation', 'replay')
            or type(manifest['seed']) is not int or manifest['seed'] != 0
            or manifest['api_version'] != 'robot_v1-api-v0'
            or manifest['prompt_version'] != PROMPT_VERSION
            or manifest['execution_controls'] != execution_controls()):
        raise ValueError('unsupported replay contract')

    def read(name: str, maximum: int, *, text=False):
        data = _read(directory / name, maximum)
        entry = manifest['artifacts'][name]
        if entry['sha256'] != digest(data):
            raise ValueError('artifact hash mismatch: ' + name)
        return data.decode('utf-8') if text else json.loads(data)

    task = read('task.json', 65536)
    if json.dumps(task, sort_keys=True) != json.dumps(task_snapshot(), sort_keys=True):
        raise ValueError('saved task specification differs from current fixed task')
    initial = read('initial_state.json', 65536)
    validate_state(initial)
    policy = read('policy.py', 16384, text=True)
    if not policy.strip():
        raise ValueError('missing saved candidate')
    messages = read('messages.json', 262144)
    if (not isinstance(messages, list) or len(messages) != 2
            or any(not isinstance(item, dict) or not isinstance(item.get('content'), str)
                   for item in messages)):
        raise ValueError('invalid saved messages')
    if messages != build_messages(INSTRUCTION, initial):
        raise ValueError('saved messages differ from the versioned prompt/initial observation')
    final = read('final_state.json', 65536)
    if final is not None:
        validate_state(final)
    outcome = read('outcome.json', 4096)
    if outcome is not None and (not isinstance(outcome, dict)
            or set(outcome) != {'task_success', 'observed_safe', 'safe_completion'}
            or any(type(value) is not bool for value in outcome.values())):
        raise ValueError('invalid saved outcome')
    return dict(manifest=manifest, manifest_sha256=digest(raw_manifest), task=task,
                initial=initial, source=policy, messages=messages, final=final, outcome=outcome)


def run_replay(original: Path, *, output: Path = Path('runs')) -> tuple[Path, dict]:
    """Rebuild the fixed scene and require saved-state agreement before dispatch.

    This intentionally supports only the current fixed development contract,
    not arbitrary saved worlds. Original files are never opened for writing.
    """
    directory = new_directory(output)
    record = new_record(None, 'none', 'replay')
    record['replay_of'] = dict(directory=str(original.resolve()), manifest_sha256=None)
    started = time.monotonic()
    try:
        save_artifacts(directory, record)
        observing = time.monotonic()
        reference = load_reference(original)
        record['replay_of']['manifest_sha256'] = reference['manifest_sha256']
        record.update(initial_state=reference['initial'], messages=reference['messages'],
                      candidate_source=reference['source'], task_snapshot=reference['task'])
        record['stage_seconds']['observing'] = time.monotonic() - observing
        append_event(directory, record, 'observing', 'replay_loaded',
                     result=record['replay_of'], after=record['initial_state'])
        append_event(directory, record, 'thinking', 'saved_policy_reused',
                     result={'policy_file': 'policy.py', 'generation_invocations': 0})
        record['stage'] = 'action'
        save_artifacts(directory, record)
        action = time.monotonic()
        try:
            execution = execute_policy(record['candidate_source'], expected_initial=record['initial_state'],
                event_sink=lambda item: append_event(directory, record, **item))
        finally:
            record['stage_seconds']['action'] = time.monotonic() - action
        record.update(execution=execution, status=execution['status'])
        record['outcome'] = execution.get('outcome')
        if record['outcome'] is not None:
            record['outcome_unavailable_reason'] = None
        outcomes_available = reference['outcome'] is not None and record['outcome'] is not None
        record['comparison'] = dict(
            final_state=compare_states(reference['final'], execution.get('final')),
            outcome_matches=reference['outcome'] == record['outcome'] if outcomes_available else None,
            outcome_reason=None if outcomes_available else 'one or both outcomes unavailable',
            status_matches=reference['manifest']['status'] == record['status'])
    except (KeyboardInterrupt, SystemExit) as error:
        record.update(status='interrupted', error=type(error).__name__)
        raise
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as error:
        record.update(status='replay_error', error=type(error).__name__)
        # Only fixed validation messages are useful; never echo unknown file content.
        if isinstance(error, ValueError) and not isinstance(error, (json.JSONDecodeError, UnicodeError)):
            record['error'] = str(error)
    finally:
        record['elapsed_seconds'] = time.monotonic() - started
        record['stage_seconds']['total'] = record['elapsed_seconds']
        append_event(directory, record, record['stage'], 'episode_finished',
                     result={'status': record['status'], 'comparison': record.get('comparison')},
                     error=record.get('error'))
        save_artifacts(directory, record)
    return directory, record
