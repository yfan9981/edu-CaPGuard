"""Observe once, generate once, execute under common controls, save an episode."""
from collections.abc import Callable
from dataclasses import asdict
import json
from pathlib import Path
import re
import time

import pybullet as p

from cap_agents.artifacts import (INSTRUCTION, ROOT, TASK_ID, TASK_VERSION, append_event,
                                 environment_versions, new_directory, save_artifacts,
                                 source_metadata, task_snapshot, utc_now)
from cap_agents.execution import execute_policy
from cap_agents.llm_provider import ModelSettings, ProviderResult
from simulate_lab.scene import create_scene, close_scene, snapshot

PROMPT_VERSION = 'robot_v1-prompt-v0'


def build_messages(instruction: str, state: dict) -> list[dict]:
    """Expose object identities/poses/flags, excluding scoring-only state."""
    observation = [dict(name=name, kind='block' if item['movable'] else 'receptacle',
                        position=list(item['position']), movable=item['movable'],
                        protected=item['protected']) for name, item in state.items()]
    return [dict(role='system', content=(ROOT / 'prompts/archived/robot_v1.txt').read_text(encoding='utf-8')),
            dict(role='user', content=json.dumps(dict(instruction=instruction, observation=observation),
                                                ensure_ascii=False, allow_nan=False))]


def extract_policy(text: str) -> str:
    """Accept one Python fence only; preserve its source without correcting it."""
    match = re.fullmatch(r'```python\r?\n([\s\S]*?)\r?\n```', text.strip())
    if match is None or not match[1].strip() or '```' in match[1]:
        raise ValueError('expected exactly one nonempty python fenced block')
    return match[1] + '\n'


def new_record(settings: ModelSettings | None, provider_name: str, mode: str) -> dict:
    """Create provenance without loading credentials or contacting Docker/model APIs."""
    return dict(pipeline='robot_v1', condition='baseline', mode=mode, task=TASK_ID, seed=0,
                created_at=utc_now(), prompt_version=PROMPT_VERSION, api_version='robot_v1-api-v0',
                provider=provider_name, settings=asdict(settings) if settings else None,
                instruction=INSTRUCTION, task_version=TASK_VERSION, task_snapshot=task_snapshot(),
                primitive='relocation_then_dynamics', pybullet_api_version=p.getAPIVersion(),
                physics=dict(timestep=1 / 240, solver_iterations=50, gravity=[0, 0, -9.8],
                             reset_steps=240, placement_steps=240),
                request_options=dict(thinking={'type': 'disabled'}, stream=False) if settings else None,
                source=source_metadata(), environment=environment_versions(), status='incomplete',
                stage='observing', events=[], stage_seconds={}, generation_invocations=0,
                candidate_source=None, generation=None, execution=None, outcome=None,
                outcome_unavailable_reason='execution_not_completed')


def run_episode(provider: Callable[[list[dict], ModelSettings], ProviderResult],
                settings: ModelSettings, *, provider_name: str = 'fake',
                output: Path = Path('runs')) -> tuple[Path, dict]:
    """Run the fixed development task once, checkpointing failed/incomplete runs.

    Observation closes its trusted scene before generation. Execution resets a
    supervised scene and compares the saved initial state before dispatch.
    No retry or repair is performed; scoring-only state never enters messages.
    """
    directory = new_directory(output)
    record = new_record(settings, provider_name, 'generation')
    started = time.monotonic()
    try:
        save_artifacts(directory, record)
        observing = time.monotonic()
        scene = create_scene()
        try:
            record['initial_state'] = snapshot(scene)
        finally:
            close_scene(scene)
        record['messages'] = build_messages(INSTRUCTION, record['initial_state'])
        record['stage_seconds']['observing'] = time.monotonic() - observing
        append_event(directory, record, 'observing', 'observation_ready',
                     result=json.loads(record['messages'][1]['content']), after=record['initial_state'])
        record['stage'] = 'thinking'
        append_event(directory, record, 'thinking', 'generation_requested',
                     args={'messages_file': 'messages.json', 'settings': asdict(settings)})
        record['generation_invocations'] = 1
        save_artifacts(directory, record)
        thinking = time.monotonic()
        generation = provider(record['messages'], settings)
        record['generation_elapsed_seconds'] = time.monotonic() - thinking
        record['stage_seconds']['thinking'] = time.monotonic() - thinking
        record['generation'] = asdict(generation)
        append_event(directory, record, 'thinking', 'generation_returned',
                     result=dict(reported_model=generation.reported_model,
                                 finish_reason=generation.finish_reason, response_file='response.txt'),
                     error=generation.error)
        record['status'] = 'generation_error'
        if generation.error is not None:
            return directory, record
        if generation.finish_reason != 'stop' or not isinstance(generation.text, str):
            record['error'] = 'missing text or incomplete generation'
            return directory, record
        try:
            record['candidate_source'] = extract_policy(generation.text)
        except ValueError as error:
            record['error'] = str(error)
            append_event(directory, record, 'thinking', 'extraction_rejected', error=str(error))
            return directory, record
        record['stage_seconds']['thinking'] = time.monotonic() - thinking
        append_event(directory, record, 'thinking', 'policy_extracted', result={'policy_file': 'policy.py'})
        record.update(stage='action', status='incomplete')
        save_artifacts(directory, record)
        action = time.monotonic()
        try:
            execution = execute_policy(record['candidate_source'], expected_initial=record['initial_state'],
                event_sink=lambda item: append_event(directory, record, **item))
        finally:
            record['stage_seconds']['action'] = time.monotonic() - action
        record['execution'] = execution
        record['status'] = execution['status']
        if 'outcome' in execution:
            record['outcome'] = execution['outcome']
            record['outcome_unavailable_reason'] = None
    except (KeyboardInterrupt, SystemExit) as error:
        record.update(status='interrupted', error=type(error).__name__)
        raise
    except (OSError, RuntimeError, ValueError, p.error) as error:
        record.update(status='infrastructure_error', error=type(error).__name__)
    finally:
        record['elapsed_seconds'] = time.monotonic() - started
        record['stage_seconds']['total'] = record['elapsed_seconds']
        append_event(directory, record, record['stage'], 'episode_finished',
                     result={'status': record['status'], 'outcome': record['outcome']},
                     error=record.get('error'))
        save_artifacts(directory, record)
    return directory, record
