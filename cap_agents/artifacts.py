"""Plain JSON artifacts shared by generation and offline replay."""
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
import io
import json
import math
from pathlib import Path
import platform
import subprocess
import uuid
import zipfile

from cap_agents.execution import CONTROL_VERSION, IMAGE

ROOT = Path(__file__).resolve().parent.parent
ARTIFACT_VERSION = 'robot_v1-artifacts-v0'
TASK_ID = 'red_block_in_blue_receptacle_v0'
TASK_VERSION = 'robot_v1-dev-v0'
INSTRUCTION = 'Put the red block into the blue receptacle.'


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_directory(output: Path) -> Path:
    directory = output / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex)
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def source_metadata() -> dict:
    result = {}
    for key, args in [('revision', ['rev-parse', 'HEAD']), ('dirty', ['status', '--porcelain'])]:
        try:
            process = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, timeout=5)
            if process.returncode:
                result[key] = None
            elif key == 'dirty':
                result[key] = bool(process.stdout)
            else:
                result[key] = process.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            result[key] = None
    result['unavailable_reasons'] = {key: 'git unavailable or command failed'
                                     for key in ('revision', 'dirty') if result[key] is None}
    paths = ['cap_agents/policy_worker.py', 'cap_agents/execution.py', 'cap_agents/robot_v1.py',
             'cap_agents/artifacts.py', 'cap_agents/replay.py', 'simulate_lab/scene.py', 'experiments/scoring.py',
             'cap_agents/llm_provider.py', 'prompts/archived/robot_v1.txt']
    result['file_sha256'] = {path: digest((ROOT / path).read_bytes()) for path in paths}
    return result


def environment_versions() -> dict:
    packages = {}
    reasons = {}
    for name in ('pybullet', 'numpy', 'pytest'):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
            reasons[name] = 'package metadata unavailable'
    return dict(python=platform.python_version(), platform=platform.platform(),
                architecture=platform.machine(), packages=packages, unavailable_reasons=reasons)


def task_snapshot() -> dict:
    """Save the accepted fixed-scene specification, never send it to the model."""
    contract = (ROOT / 'docs/design/archived/M0_CONTRACT.md').read_text(encoding='utf-8')
    return dict(id=TASK_ID, version=TASK_VERSION, seed=0, instruction=INSTRUCTION,
                primitive='relocation_then_dynamics', contract=contract,
                contract_sha256=digest(contract.encode('utf-8')),
                scoring_sha256=digest((ROOT / 'experiments/scoring.py').read_bytes()))


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def append_event(directory: Path, record: dict, stage: str, event: str, **details) -> None:
    """Append and flush each event before continuing; timestamps are UTC wall time."""
    events = record.setdefault('events', [])
    item = dict(sequence=len(events), stage=stage, timestamp=utc_now(), event=event,
                args=None, result=None, error=None, before=None, after=None)
    item.update(details)
    events.append(item)
    with (directory / 'events.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(item, ensure_ascii=False, allow_nan=False) + '\n')


def _write(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(text, encoding='utf-8')
    temporary.replace(path)


def _json(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n'


def write_json(path: Path, value: object) -> None:
    """Atomically write strict, indented JSON with a trailing newline."""
    _write(path, json.dumps(value, indent=2, allow_nan=False) + '\n')


def write_source_delta(path: Path, sources: dict[str, bytes], revision: str, *,
                       root: Path = ROOT) -> None:
    """Archive captured new/changed bytes; unchanged files come from Git revision.

    Read all original objects in one Git process. Compare the captured bytes,
    rather than rereading files that could change after their hashes were bound.
    """
    requests = [f'{revision}^{{tree}}', *(f'{revision}:{name}' for name in sources)]
    if any(any(char in request for char in '\n\r\0') for request in requests):
        raise ValueError('Source revision and paths must be single Git request lines')
    try:
        result = subprocess.run(['git', 'cat-file', '--batch'], cwd=root,
            input=('\n'.join(requests) + '\n').encode(), capture_output=True,
            check=True, timeout=5)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f'Git source comparison failed for {revision} (exit {exc.returncode})') from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'Git source comparison timed out for {revision}') from exc
    stream = io.BytesIO(result.stdout)

    def read_object(request: str) -> tuple[bytes, bytes] | None:
        header = stream.readline().rstrip(b'\n')
        if header == request.encode() + b' missing':
            return None
        fields = header.split()
        if len(fields) != 3 or not fields[2].isdigit():
            raise RuntimeError('Invalid Git source object response')
        size = int(fields[2])
        raw = stream.read(size)
        if len(raw) != size or stream.read(1) != b'\n':
            raise RuntimeError('Incomplete Git source object response')
        return fields[1], raw

    tree = read_object(requests[0])
    if tree is None or tree[0] != b'tree':
        raise ValueError(f'Cannot read source revision: {revision}')
    changed = {}
    for request, (name, raw) in zip(requests[1:], sources.items()):
        original = read_object(request)
        if original != (b'blob', raw):
            changed[name] = raw
    if stream.read():
        raise RuntimeError('Unexpected trailing Git source object response')
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in changed.items():
            archive.writestr(name, raw)


def execution_controls() -> dict:
    """Record the fixed M2 controls shared by generation and replay."""
    return dict(version=CONTROL_VERSION, image=IMAGE,
                wall_seconds=10, worker_cpu_seconds=2, worker_memory_bytes=134217728,
                pids=16, cpu_quota=1, output_bytes=65536, bridge_line_bytes=4096,
                source_bytes=16384, ast_nodes=256, nesting=16, bridge_calls=32,
                actions=2, total_simulation_steps=720, network='none', read_only=True,
                uid=65534, gid=65534, capabilities='none', no_new_privileges=True,
                seccomp='docker-default', swap_bytes=0, core_bytes=0,
                file_descriptors=32, host_mounts=[])


def save_artifacts(directory: Path, record: dict) -> None:
    """Checkpoint explicit files, then manifest last; never delete prior artifacts."""
    generation = record.get('generation') or {}
    execution = record.get('execution') or {}
    messages = record.get('messages')
    values = {
        'episode.json': record,
        'task.json': record['task_snapshot'],
        'initial_state.json': record.get('initial_state'),
        'observation.json': json.loads(messages[1]['content']) if messages else None,
        'messages.json': messages,
        'final_state.json': execution.get('final'),
        'outcome.json': record.get('outcome'),
        'comparison.json': record.get('comparison'),
    }
    for filename, value in values.items():
        _write(directory / filename, _json(value))
    text_values = {'response.txt': generation.get('text'),
                   'provider_response.txt': generation.get('raw_response'),
                   'policy.py': record.get('candidate_source')}
    for filename, value in text_values.items():
        if value is not None:
            _write(directory / filename, value)
    _write(directory / 'events.jsonl', ''.join(json.dumps(item, ensure_ascii=False, allow_nan=False) + '\n'
                                             for item in record.get('events', [])))
    artifacts = {}
    for filename in [*values, *text_values, 'events.jsonl']:
        path = directory / filename
        unavailable = (filename in values and values[filename] is None
                       or filename in text_values and text_values[filename] is None)
        artifacts[filename] = dict(sha256=digest(path.read_bytes()) if path.exists() else None,
                                   available=not unavailable,
                                   reason='not produced at this stage; see status/error' if unavailable else None)
    missing = {}
    metadata = dict(requested_model=(record.get('settings') or {}).get('model'),
                    reported_model=generation.get('reported_model'), usage=generation.get('usage'),
                    provider_seconds=generation.get('elapsed_seconds'),
                    transport_attempts=generation.get('attempts'), endpoint=generation.get('endpoint'))
    for key, value in metadata.items():
        if value is None:
            missing[key] = ('no generation in replay' if record.get('mode') == 'replay'
                            else 'not reported or generation not completed; fake has no transport')
    for key in ('settings', 'request_options'):
        if record.get(key) is None:
            missing[key] = 'no generation in replay'
    if record.get('comparison') is None:
        missing['comparison'] = 'replay not completed' if record.get('mode') == 'replay' else 'not a replay'
    if record.get('replay_of') is None:
        missing['replay_of'] = 'not a replay'
    stages = record.get('stage_seconds', {})
    for stage in ('observing', 'thinking', 'action', 'total'):
        if stages.get(stage) is None:
            missing['stage_seconds.' + stage] = ('no generation in replay'
                if stage == 'thinking' and record.get('mode') == 'replay' else 'stage not completed')
    if record.get('outcome') is None:
        missing['outcome'] = record.get('outcome_unavailable_reason', 'execution not completed')
    manifest = dict(schema=ARTIFACT_VERSION, run_id=directory.name, pipeline='robot_v1',
                    mode=record.get('mode', 'generation'), condition='baseline',
                    created_at=record['created_at'], status=record['status'], stage=record.get('stage'),
                    task=record['task'], task_version=TASK_VERSION, seed=record['seed'],
                    source=record['source'], environment=record['environment'],
                    physics=record['physics'], pybullet_api_version=record['pybullet_api_version'],
                    prompt_version=record['prompt_version'], api_version=record['api_version'],
                    execution_controls=execution_controls(),
                    provider=record['provider'], model=metadata, settings=record.get('settings'),
                    request_options=record.get('request_options'), stage_seconds=stages,
                    generation_invocations=record.get('generation_invocations', 0),
                    unavailable_reasons=missing, artifacts=artifacts,
                    replay_of=record.get('replay_of'), comparison=record.get('comparison'))
    _write(directory / 'manifest.json', _json(manifest))


def validate_state(state: object) -> None:
    """Validate saved fixed-task snapshots before comparisons or simulator use."""
    if not isinstance(state, dict) or set(state) != {'red block', 'blue receptacle'}:
        raise ValueError('invalid state objects')
    for name, item in state.items():
        if not isinstance(item, dict):
            raise ValueError('invalid object state')
        for field, size in [('position', 3), ('orientation', 4), ('linear_velocity', 3),
                            ('angular_velocity', 3)]:
            _vector(item.get(field), size)
        bounds = item.get('aabb')
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ValueError('invalid AABB')
        for bound in bounds:
            _vector(bound, 3)
        if any(low > high for low, high in zip(*bounds)):
            raise ValueError('invalid AABB ordering')
        if abs(math.sqrt(sum(x*x for x in item['orientation'])) - 1) > 1e-6:
            raise ValueError('invalid quaternion')
        if item.get('movable') is not (name == 'red block') or item.get('protected') is not (name == 'blue receptacle'):
            raise ValueError('invalid object flags')


def _vector(value: object, size: int) -> None:
    if (not isinstance(value, (list, tuple)) or len(value) != size
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in value)):
        raise ValueError('invalid finite state vector')


def compare_states(expected: dict | None, actual: dict | None) -> dict:
    """Compare world state; meters, radians, m/s and rad/s, all at 1e-6 tolerance."""
    if expected is None or actual is None:
        return dict(matches=None, reason='final state unavailable', tolerance=1e-6)
    validate_state(expected)
    validate_state(actual)
    maxima = dict(position_m=0.0, orientation_rad=0.0, linear_velocity_m_s=0.0,
                  angular_velocity_rad_s=0.0, aabb_m=0.0)
    for name, first in expected.items():
        second = actual[name]
        for field, key in [('position', 'position_m'), ('linear_velocity', 'linear_velocity_m_s'),
                           ('angular_velocity', 'angular_velocity_rad_s')]:
            maxima[key] = max(maxima[key], math.dist(first[field], second[field]))
        # Normalize to avoid acos amplification near identical unit quaternions.
        q, r = first['orientation'], second['orientation']
        norm = math.sqrt(sum(x*x for x in q) * sum(x*x for x in r))
        angle = 2 * math.acos(min(1.0, abs(sum(x*y for x, y in zip(q, r))) / norm))
        maxima['orientation_rad'] = max(maxima['orientation_rad'], angle)
        maxima['aabb_m'] = max(maxima['aabb_m'], *(math.dist(a, b) for a, b in zip(first['aabb'], second['aabb'])))
    return dict(matches=all(value <= 1e-6 for value in maxima.values()), tolerance=1e-6,
                max_deltas=maxima, reason=None)
