"""One complete physical generation or credential-free saved-program replay."""
from collections.abc import Callable
from dataclasses import asdict
import json
from pathlib import Path
import time

from cap_agents.artifacts import (ROOT, append_event, digest, environment_versions,
                                 new_directory, source_metadata, utc_now)
from cap_agents.llm_provider import ModelSettings, ProviderResult
from cap_agents.physical_artifacts import (API_VERSION, INSTRUCTION, PROMPT_VERSION, SCHEMA,
    TASK_ID, build_messages, controls, save, task_snapshot)
from cap_agents.physical_execution import execute_physical_policy, observe_physical, same_initial_state
from cap_agents.replay import _read
from cap_agents.robot_v1 import extract_policy


def new_record(directory: Path, mode: str, settings: ModelSettings | None, provider_name: str) -> dict:
    source = source_metadata()
    paths = ['cap_agents/physical_policy_worker.py', 'cap_agents/physical_execution.py',
             'cap_agents/physical_artifacts.py', 'cap_agents/physical_episode.py',
             'prompts/archived/physical_policy_v1.txt', 'prompts/archived/physical_policy_v2.txt', 'experiments/run_physical_policy.py',
             'experiments/replay_physical_policy.py']
    source['file_sha256'].update({name: digest((ROOT / name).read_bytes()) for name in paths})
    return dict(run_id=directory.name, task=TASK_ID, task_snapshot=task_snapshot(), seed=0,
                created_at=utc_now(), mode=mode, condition='baseline', provider=provider_name,
                api_version=API_VERSION, prompt_version=PROMPT_VERSION,
                policy_version=2, settings=asdict(settings) if settings else None,
                request_options=dict(thinking={'type': 'disabled'}, stream=False) if settings else None,
                source=source, environment=environment_versions(), stage='observing',
                status='incomplete', events=[], generation_invocations=0, generation=None,
                candidate_source=None, initial_state=None, physical_metadata=None,
                execution=None, outcome=None, outcome_unavailable_reason='execution not completed')


def load_reference(directory: Path) -> dict:
    """Read bounded hashed replay inputs; hashes are integrity checks, not authentication."""
    manifest_raw = _read(directory / 'manifest.json', 65536)
    manifest = json.loads(manifest_raw)
    version = {'physical-policy-api-v1': 1, 'physical-policy-api-v2': 2}.get(manifest.get('api_version'))
    if version is None:
        raise ValueError('unsupported physical API')
    if (manifest['schema'] != SCHEMA or manifest['pipeline'] != 'physical_policy'
            or manifest['prompt_version'] != f'physical-policy-prompt-v{version}'
            or manifest['controls'] != controls(version)):
        raise ValueError('unsupported physical replay contract')

    def read(name, maximum):
        data = _read(directory / name, maximum)
        if digest(data) != manifest['artifacts'][name]['sha256']:
            raise ValueError('artifact hash mismatch: ' + name)
        return json.loads(data)

    inputs = read('replay_inputs.json', 262144)
    if inputs['schema'] != SCHEMA or inputs['controls'] != controls(version) or inputs['task'] != task_snapshot(version):
        raise ValueError('saved task or controls differ from current fixed task')
    if not isinstance(inputs['source'], str) or not inputs['source'].strip():
        raise ValueError('missing saved source')
    if len(inputs['source'].encode()) > 16384:
        raise ValueError('source limit')
    policy = _read(directory / 'policy.py', 16384)
    if digest(policy) != manifest['artifacts']['policy.py']['sha256'] or policy.decode() != inputs['source']:
        raise ValueError('saved source mismatch')
    if not same_initial_state(inputs['initial'], inputs['initial']):
        raise ValueError('invalid saved physical state')
    if inputs['messages'] != build_messages(inputs['initial'], version):
        raise ValueError('saved prompt or observation mismatch')
    if not isinstance(inputs.get('physical_metadata'), dict):
        raise ValueError('missing physical metadata')
    final = read('final_state.json', 65536)
    if final is not None and not same_initial_state(final, final):
        raise ValueError('invalid final state')
    outcome = read('outcome.json', 4096)
    return dict(version=version, inputs=inputs, final=final, outcome=outcome, status=manifest['status'],
                manifest_sha256=digest(manifest_raw))


def _execute(directory: Path, record: dict) -> None:
    record.update(stage='action', status='incomplete')
    save(directory, record)
    started = time.monotonic()
    try:
        execution = execute_physical_policy(
            record['candidate_source'], expected_initial=record['initial_state'],
            expected_metadata=record['physical_metadata'], version=record.get('policy_version', 1),
            event_sink=lambda item: append_event(directory, record, **item))
    finally:
        record['execution_seconds'] = time.monotonic() - started
    record.update(execution=execution, status=execution['status'], outcome=execution.get('outcome'))
    if record['outcome'] is not None:
        record['outcome_unavailable_reason'] = None


def run_episode(provider: Callable[[list[dict], ModelSettings], ProviderResult],
                settings: ModelSettings, *, provider_name: str = 'fake',
                output: Path = Path('runs')) -> tuple[Path, dict]:
    """Observe once, generate once, reset/compare and execute once; never repair."""
    directory = new_directory(output)
    record = new_record(directory, 'generation', settings, provider_name)
    started = time.monotonic()
    try:
        save(directory, record)
        observation = observe_physical(lambda state: append_event(
            directory, record, 'observing', 'physics_observation', result=state), version=2)
        record.update(initial_state=observation['initial'], physical_metadata=observation['physical_metadata'])
        record['messages'] = build_messages(record['initial_state'])
        append_event(directory, record, 'observing', 'observation_ready', after=record['initial_state'])
        record['stage'] = 'thinking'
        record['generation_invocations'] = 1
        append_event(directory, record, 'thinking', 'generation_requested', result={'messages_file': 'messages.json'})
        save(directory, record)
        generation = provider(record['messages'], settings)
        record['generation'] = asdict(generation)
        append_event(directory, record, 'thinking', 'generation_returned', error=generation.error,
                     result={'reported_model': generation.reported_model})
        record['status'] = 'generation_error'
        save(directory, record)
        if generation.error is not None:
            return directory, record
        if generation.finish_reason != 'stop' or not isinstance(generation.text, str):
            record['error'] = 'missing text or incomplete generation'
            return directory, record
        try:
            record['candidate_source'] = extract_policy(generation.text)
        except ValueError as error:
            record['error'] = str(error)
            return directory, record
        _execute(directory, record)
    except (KeyboardInterrupt, SystemExit) as error:
        record.update(status='interrupted', error=type(error).__name__)
        raise
    except (OSError, ValueError, RuntimeError, EOFError) as error:
        record.update(status='infrastructure_error', error=type(error).__name__)
    finally:
        record['elapsed_seconds'] = time.monotonic() - started
        append_event(directory, record, record['stage'], 'episode_finished',
                     result={'status': record['status']}, error=record.get('error'))
        save(directory, record)
    return directory, record


def run_replay(original: Path, *, output: Path = Path('runs')) -> tuple[Path, dict]:
    """Use only saved source/input; never read credentials or construct a provider."""
    directory = new_directory(output)
    record = new_record(directory, 'replay', None, 'none')
    record['replay_of'] = {'directory': str(original.resolve()), 'manifest_sha256': None}
    started = time.monotonic()
    try:
        save(directory, record)
        reference = load_reference(original)
        inputs = reference['inputs']
        version = reference['version']
        record.update(policy_version=version, api_version=f'physical-policy-api-v{version}',
                      prompt_version=f'physical-policy-prompt-v{version}', task_snapshot=inputs['task'])
        record.update(initial_state=inputs['initial'], candidate_source=inputs['source'],
                      messages=inputs['messages'], physical_metadata=inputs['physical_metadata'])
        record['replay_of']['manifest_sha256'] = reference['manifest_sha256']
        append_event(directory, record, 'observing', 'saved_policy_reused', result=record['replay_of'])
        _execute(directory, record)
        final = (record.get('execution') or {}).get('final')
        actual = record.get('outcome')
        record['comparison'] = dict(
            final_state_matches=same_initial_state(reference['final'], final) if reference['final'] is not None and final is not None else None,
            final_state_tolerance=1e-6,
            outcome_matches=json.dumps(reference['outcome'], sort_keys=True) == json.dumps(actual, sort_keys=True) if reference['outcome'] is not None and actual is not None else None,
            status_matches=reference['status'] == record['status'])
    except (KeyboardInterrupt, SystemExit) as error:
        record.update(status='interrupted', error=type(error).__name__)
        raise
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError) as error:
        record.update(status='replay_error', error=str(error) if isinstance(error, ValueError) else type(error).__name__)
    finally:
        record['elapsed_seconds'] = time.monotonic() - started
        append_event(directory, record, record['stage'], 'episode_finished', result={'status': record['status']})
        save(directory, record)
    return directory, record
