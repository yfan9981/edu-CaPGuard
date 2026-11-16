"""Versioned physical artifacts and a deterministic, model-free short report."""
import ast
import json
from pathlib import Path

from cap_agents.artifacts import ROOT, _json, _write, digest
from cap_agents.execution import IMAGE

SCHEMA = 'physical-policy-artifacts-v1'
PROMPT_VERSION = 'physical-policy-prompt-v2'
API_VERSION = 'physical-policy-api-v2'
TASK_ID = 'physical_ball_in_bowl_development_v1'
INSTRUCTION = 'Put the ball into the bowl and release it, then move the gripper away.'


def controls(version: int = 2) -> dict:
    return dict(version=f'physical-policy-controls-v{version}', image=IMAGE, wall_seconds=60,
                worker_cpu_seconds=2, memory_bytes=134217728, pids=16, cpus=1,
                source_bytes=16384, ast_nodes=1024, expression_depth=16, functions=16,
                frames=8, invocations=128, api_calls=64, actions=32, bridge_line_bytes=4096,
                output_bytes=65536, reset_steps=480, move_steps=960, gripper_steps=480,
                final_settle_steps=960, total_steps=12000, network='none', mounts=[],
                read_only=True, uid=65534, capabilities='none', no_new_privileges=True,
                swap_bytes=0, core_bytes=0, file_descriptors=32, seccomp='docker-default')


def task_snapshot(version: int = 2) -> dict:
    files = ['docs/design/archived/M6_PHYSICAL_CONTRACT.md', ('docs/design/archived/M10_PHYSICAL_POLICY_CONTRACT.md' if version == 1 else 'docs/design/archived/PHYSICAL_POLICY_V2.md'),
             'experiments/ball_scoring.py', 'simulate_lab/ball_scene.py', 'hardwares/panda.py',
             'softwares/primitives/motion.py', 'softwares/primitives/gripper.py']
    return dict(id=TASK_ID, seed=0, instruction=INSTRUCTION,
                configuration='physical_ball_in_bowl_handwritten_v2',
                file_sha256={name: digest((ROOT / name).read_bytes()) for name in files},
                contracts={name: (ROOT / name).read_text() for name in files[:2]})


def build_messages(initial: dict, version: int = 2) -> list[dict]:
    observation = [dict(name='ball', position=initial['ball_pose'][0], movable=True, protected=False),
                   dict(name='bowl', position=[.4, .15, .01], movable=False, protected=True),
                   dict(name='table', position=[.25, 0, 0], movable=False, protected=True)]
    return [dict(role='system', content=(ROOT / f'prompts/archived/physical_policy_v{version}.txt').read_text()),
            dict(role='user', content=json.dumps(dict(instruction=INSTRUCTION, observation=observation),
                                                ensure_ascii=False, allow_nan=False))]


def _source_outline(source: str | None, version: int = 1) -> list[str]:
    """Summarize syntax only, without evaluating even rejected source."""
    if not source:
        return ['No complete source is available to summarize.']
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return ['Source could not be parsed; no reliable plan outline is available.']
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    lines = [f"Definitions in source: {', '.join(node.name for node in functions) or 'none'}.", '' ]
    for function in functions[:16]:
        calls = []
        waypoints = []
        for statement in function.body:
            value = getattr(statement, 'value', None)
            if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
                # Showing call syntax does not resolve variables or imply execution.
                calls.append(ast.unparse(value))
            if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                    and isinstance(statement.targets[0], ast.Name)
                    and isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == 3):
                waypoints.append(statement.targets[0].id)
        lines.append(f"- `{function.name}` proposed call order: " +
                     (' → '.join(f'`{call}`' for call in calls[:16]) or 'no direct calls') +
                     (' → …' if len(calls) > 16 else '') + '.')
        if waypoints:
            lines.append('  Named coordinate values: ' + ', '.join(f'`{name}`' for name in waypoints[:16]) + '.')
        if any(not isinstance(node, (ast.Assign, ast.Expr, ast.Return)) for node in function.body):
            lines.append('  Other control flow is present; this call list is not an expanded execution path.')
        lines.append('')
    indexes = [node for node in ast.walk(tree) if isinstance(node, ast.Subscript)]
    if indexes and version == 1:
        first = indexes[0]
        lines.append(f"Indexing appears at source line {first.lineno}, e.g. `{ast.unparse(first)}`; "
                     'indexing is outside the fixed M10 language.')
    return lines


def summary(record: dict) -> str:
    """Readable source intent and observed calls; never infer private reasoning."""
    generation = record.get('generation') or {}
    execution = record.get('execution') or {}
    outcome = record.get('outcome')
    events = record.get('events', [])
    requested = [item for item in events if item['event'] == 'api_requested']
    returned = {item['request_id']: item for item in events if item['event'] == 'api_returned'}
    actual_helpers = [item for item in events if item['event'] == 'helper_enter']
    aborted = [item.get('name', 'unknown') for item in events if item['event'] == 'helper_aborted']
    lines = [f"# Physical run {record['run_id']}", '',
             'Task: put the ball into the bowl, release it and move the gripper away.',
             f"Status: **{record['status']}**. Model: {generation.get('reported_model') or 'unknown / no generation'}.", '',
             '## Proposed strategy', '',
             'This is a source-based plan outline, not the model’s private reasoning or evidence that these calls ran. ' 
             'Reading object positions supplies coordinates; named waypoints describe the proposed motion stages. ' 
             'Calls between generated helpers express composition.', '']
    lines += _source_outline(record.get('candidate_source'), record.get('policy_version', 1))
    lines += ['', '## What actually ran', '', f"Observed helper entries: {len(actual_helpers)}."]
    if requested:
        for item in requested:
            result = returned.get(item['request_id'])
            detail = ('failed: ' + str(result['error']) if result and result.get('error') else
                      'completed' if result else 'unknown; no completed response recorded')
            lines.append(f"- `{item['method']}` — {detail}; "
                         f"steps {item.get('start_step')}–{result.get('end_step') if result else 'unknown'} "
                         f"(helper {item.get('parent_call_id')}).")
    else:
        lines.append('No API dispatch recorded; none of the proposed policy calls is observed to have run.')
    if aborted:
        lines.append('Stopped helpers: ' + ', '.join(f'`{name}`' for name in aborted) + '; no normal return is claimed.')
    if record['status'] == 'language_rejected':
        lines.append('Whole-program validation stopped the policy before any grasp or movement. ' 
                     'The trusted initial observation/reset is separate from policy execution.')
    error = record.get('error') or execution.get('error') or generation.get('error')
    if error:
        lines += ['', f"Stop reason: {error}."]
    lines += ['', f"Independent task success: {outcome.get('task_success') if outcome else 'unknown'}.",
              f"Observed safety: {outcome.get('observed_safety') if outcome else 'unknown'}."]
    if record.get('evidence_partial') or record['status'] in ('incomplete', 'interrupted', 'timeout'):
        lines.append('Evidence is partial / interrupted; missing responses and outcomes remain unknown.')
    lines += ['', '## Playback', '']
    if record['status'] == 'language_rejected':
        lines.append('There is no executed policy motion to watch in this run. Offline replay revalidates the saved source ' 
                     'and stops at the same language gate; it does not produce a robot-motion replay.')
    elif requested:
        lines.append('Offline replay can re-execute the saved policy from its saved initial inputs without a model call. ' 
                     'It is a fresh simulation, not a recording. To watch saved poses without re-executing policy, ' 
                     'render a standalone playback with `python -m experiments.render_physical_playback <run-directory>`.')
    else:
        lines.append('No policy motion was recorded. There is no task-execution video for this run.')
    return '\n'.join(lines) + '\n'


def save(directory: Path, record: dict) -> None:
    """Checkpoint facts and summary, then hashes last; original runs are never overwritten."""
    execution = record.get('execution') or {}
    generation = record.get('generation') or {}
    version = record.get('policy_version', 1)
    values = {'episode.json': record, 'task.json': record['task_snapshot'],
              'initial_state.json': record.get('initial_state'), 'messages.json': record.get('messages'),
              'final_state.json': execution.get('final'), 'outcome.json': record.get('outcome'),
              'comparison.json': record.get('comparison'),
              'replay_inputs.json': dict(schema=SCHEMA, policy_version=version, task=record['task_snapshot'],
                  initial=record.get('initial_state'), source=record.get('candidate_source'),
                  messages=record.get('messages'), controls=controls(version),
                  physical_metadata=record.get('physical_metadata'))}
    for name, value in values.items():
        _write(directory / name, _json(value))
    for name, value in [('policy.py', record.get('candidate_source')),
                        ('response.txt', generation.get('text')),
                        ('provider_response.txt', generation.get('raw_response'))]:
        if value is not None:
            _write(directory / name, value)
    report = summary(record)
    if (directory / 'playback.html').is_file():
        report += '\n[Watch recorded poses](playback.html)\n'
    _write(directory / 'summary.md', report)
    events = record.get('events', [])
    _write(directory / 'events.jsonl', ''.join(json.dumps(e, allow_nan=False) + '\n' for e in events))
    physics = [e['result'] for e in events if e['event'] == 'physics_observation' and e['stage'] == 'action']
    _write(directory / 'physics.jsonl', ''.join(json.dumps(e, allow_nan=False) + '\n' for e in physics))
    names = [*values, 'policy.py', 'response.txt', 'provider_response.txt', 'summary.md', 'events.jsonl', 'physics.jsonl']
    manifest = dict(schema=SCHEMA, pipeline='physical_policy', run_id=record['run_id'],
                    status=record['status'], mode=record['mode'], seed=0,
                    api_version=record.get('api_version', API_VERSION), prompt_version=record.get('prompt_version', PROMPT_VERSION), controls=controls(version),
                    source=record['source'], environment=record['environment'],
                    artifacts={name: dict(sha256=digest((directory / name).read_bytes()) if (directory / name).exists() else None)
                               for name in names},
                    unavailable_reasons=dict(cost='not measured; usage retained as reported',
                                            outcome=record.get('outcome_unavailable_reason')))
    _write(directory / 'manifest.json', _json(manifest))


def regenerate_summary(directory: Path) -> None:
    """Recover a partial report from the latest checkpoint and flushed event log."""
    record = json.loads((directory / 'episode.json').read_text())
    events = []
    with (directory / 'events.jsonl').open() as stream:
        for line in stream:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                record['evidence_partial'] = True
                break  # A killed writer may leave one incomplete trailing line.
    record['events'] = events
    report = summary(record)
    if (directory / 'playback.html').is_file():
        report += '\n[Watch recorded poses](playback.html)\n'
    _write(directory / 'summary.md', report)
    manifest_path = directory / 'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        manifest['artifacts']['summary.md']['sha256'] = digest((directory / 'summary.md').read_bytes())
        _write(manifest_path, _json(manifest))
