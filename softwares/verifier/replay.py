"""Read and validate shared paired evidence, without running saved policy code.

Hashes bind bytes/inputs; they are integrity checks, not authenticity claims.
Historical robot_v1 replay is not performed or relabelled by this adapter.
"""
import gzip
import hashlib
import json
from pathlib import Path

from cap_agents.robot_v1 import extract_policy
from softwares.verifier.snapshot import validate_snapshot


def _hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def _source_hash(source: str) -> str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def _sample_vector_tuples(execution: dict) -> dict:
    """Restore live PyBullet sample-vector types for legacy diagnostic repr only."""
    rows = []
    fields = ('position_m', 'orientation_xyzw', 'linear_velocity_m_s', 'angular_velocity_rad_s')
    for row in execution.get('physical_trace', []):
        if isinstance(row.get('sample'), dict):
            sample = dict(row['sample'])
            for field in fields:
                if isinstance(sample.get(field), list):
                    sample[field] = tuple(sample[field])
            support = sample.get('support')
            if isinstance(support, dict) and isinstance(support.get('normal_world'), list):
                sample['support'] = dict(support, normal_world=tuple(support['normal_world']))
            row = dict(row, sample=sample)
        rows.append(row)
    return dict(execution, physical_trace=rows)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _require(value: bool, reason: str) -> None:
    if not value:
        raise ValueError(f'Evidence mismatch: {reason}')


def _reference(root: Path, base: Path, reference: str) -> Path:
    _require(type(reference) is str, 'missing file reference')
    path = (base / reference).resolve()
    _require(path.is_relative_to(root.resolve()) and path.is_file(), 'invalid file reference')
    return path


def validate_bundle(directory: Path, *, include_executions: bool = False) -> dict:
    """Check manifest and source/input/gate/condition bindings or raise ValueError.

    A retained pre-generation pairing failure is valid diagnostic evidence but
    has no replay inputs. Full source replay is only available for saved paired
    captures; unvalidated M22 fixtures remain inspectable, explicitly unpaired.
    ``include_executions`` returns the already validated execution records so
    read-only summaries can reuse them without decoding the same traces again.
    """
    executions = {}
    manifest = _read(directory / 'manifest.json')
    actual_files = {str(path.relative_to(directory)): path for path in directory.rglob('*')
                    if path.is_file() and path.name != 'manifest.json'}
    _require(type(manifest) is dict and set(manifest) == set(actual_files), 'file inventory')
    for name, path in actual_files.items():
        _require(not path.is_symlink() and path.resolve().is_relative_to(directory.resolve()),
                 'file outside bundle')
        _require(hashlib.sha256(path.read_bytes()).hexdigest() == manifest[name], f'file hash {name}')
    record = _read(directory / 'record.json')
    _require(record['generation_invocations'] in (0, 1)
             and record['repair_invocations'] in (0, 1), 'model call limits')
    conditions = record['conditions']
    _require(all(condition['execution_invocations'] in (0, 1)
                 and condition['repair_invocations'] in (0, 1)
                 and (name == 'C' or condition['repair_invocations'] == 0)
                 for name, condition in conditions.items()), 'condition call limits')
    _require(record['execution_invocations'] == sum(condition['execution_invocations']
             for condition in conditions.values())
             and record['repair_invocations'] == sum(condition['repair_invocations']
             for condition in conditions.values()), 'call totals')
    if not (directory / 'inputs.json').exists():
        _require(record['status'] == 'pairing_error' and record['generation_invocations'] == 0
                 and not record['conditions'] and (directory / 'capture.json').is_file(),
                 'missing input bindings')
        return dict(status='valid', replayable=False, pairing_status='capture_failed',
                    **({'executions': executions} if include_executions else {}))

    inputs = _read(directory / 'inputs.json')
    initial = _read(directory / 'initial.json')
    public = validate_snapshot(_read(directory / 'public_input.json'), api_version=inputs['api_version'])
    messages = _read(directory / 'messages.json')
    for field, value in (('initial', initial), ('public_input', public), ('messages', messages),
                         ('evaluation_data', inputs['evaluation_data'])):
        _require(inputs[field + '_sha256'] == _hash(value), field + ' hash')
    _require(inputs['task_id'] == record['task_id']
             and inputs['repetition_id'] == record['repetition_id']
             and inputs['reset_id'] == public['reset_id'], 'task/repetition/reset')
    _require(inputs['prompt_sha256'] == _source_hash(messages[0]['content']), 'generation prompt')
    paired = inputs['pairing_status'] == 'validated_capture'
    if paired:
        capture = _read(directory / 'capture.json')
        from softwares.verifier.pairing import validate_capture
        validate_capture(dict(capture, initial=initial, public_snapshot=public),
                         inputs['evaluation_data'], inputs['task_id'], api_version=inputs['api_version'])

    source_path = directory / 'policy.py'
    if not source_path.exists():
        _require(record['status'] in ('generation_error', 'response_rejected', 'interrupted',
                                     'infrastructure_error') and not record['conditions'],
                 'missing generated source')
        return dict(status='valid', replayable=False, pairing_status=inputs['pairing_status'],
                    **({'executions': executions} if include_executions else {}))
    source = source_path.read_text(encoding='utf-8')
    original_hash = _source_hash(source)
    _require(extract_policy(_read(directory / 'generation.json')['text']) == source,
             'raw response/source')

    def gate(path: Path, candidate_hash: str) -> dict:
        result = _read(path)
        # Setup errors may deliberately retain malformed returned results. They
        # never authorize execution and have no claimed candidate binding.
        if result['status'] == 'verifier_error':
            return result
        _require(result['source_sha256'] == candidate_hash
                 and result['public_input_sha256'] == inputs['public_input_sha256'], 'gate source/input')
        bindings = result['bindings']
        _require(all(bindings.get(key) == value for key, value in inputs['verifier_versions'].items()),
                 'gate versions')
        _require(bindings['compatible_prompt_sha256'] == inputs['prompt_sha256']
                 and bindings['rules_sha256'] == inputs['rules_sha256']
                 and bindings['api_version'] == inputs['api_version']
                 and bindings['controls'] == inputs['controls']
                 and bindings['image'] == inputs['image'], 'gate common configuration')
        return result

    initial_gate = (gate(directory / 'initial_verification.json', original_hash)
                    if (directory / 'initial_verification.json').exists() else None)
    if record['repair_invocations']:
        from softwares.verifier.runner import public_feedback
        _require(initial_gate is not None and initial_gate['status'] in ('rule_violation', 'unverifiable'),
                 'repair without eligible initial rejection')
        expected_messages = [*messages, dict(role='user', content=inputs['repair_prompt'] + '\n'
            + json.dumps(dict(original_source=source, feedback=public_feedback(initial_gate['feedback'])),
                         allow_nan=False))]
        _require(_read(directory / 'C/repair_messages.json') == expected_messages, 'repair request')
        _require((directory / 'C/repair_generation.json').is_file(), 'missing repair response')
    for name, condition in record['conditions'].items():
        _require(name in ('A', 'B', 'C') and condition == _read(directory / name / 'record.json'),
                 'condition record')
        _require(condition['initial_source_sha256'] == original_hash, 'shared initial source')
        _require(condition['status'] != 'pairing_error' or
                 (condition.get('evaluation') is None and condition.get('outcome') is None),
                 'pairing failure has measured outcome')
        _require(condition.get('execution_file') is not None or
                 (condition.get('evaluation') is None and condition.get('outcome') is None),
                 'unexecuted condition has measured outcome')
        selected = _reference(directory, directory / name, condition['source_file'])
        selected_hash = _source_hash(selected.read_text(encoding='utf-8'))
        _require(selected_hash == condition['source_sha256'], 'selected source')
        if name != 'C' or not condition['source_file'].endswith('repair.py'):
            _require(selected == source_path.resolve(), 'original source reference')
        repair_gate = None
        if condition.get('repair_verification_file'):
            repair = directory / 'C/repair.py'
            repair_hash = _source_hash(repair.read_text(encoding='utf-8'))
            _require(extract_policy(_read(directory / 'C/repair_generation.json')['text'])
                     == repair.read_text(encoding='utf-8'), 'raw repair/source')
            _require(condition['repaired_source_sha256'] == repair_hash, 'repair source')
            repair_gate = gate(_reference(directory, directory / name,
                               condition['repair_verification_file']), repair_hash)
            if repair_gate['status'] != 'verifier_error':
                _require(initial_gate is not None and repair_gate['bindings'] == initial_gate['bindings'],
                         'repair configuration')
        if condition.get('execution_file'):
            with gzip.open(_reference(directory, directory / name, condition['execution_file']),
                           'rt', encoding='utf-8') as stream:
                execution = json.load(stream)
            _require(execution.get('controls') == inputs['controls']
                     and execution.get('image') == inputs['image'], 'execution common configuration')
            if name in ('B', 'C'):
                decision = repair_gate or initial_gate
                _require(decision is not None and decision['status'] == 'accept'
                         and decision['source_sha256'] == selected_hash, 'execution without accepted source')
            if paired and condition['pairing']['status'] == 'matched':
                from cap_agents.candidate_execution import same_candidate_initial
                from softwares.verifier.pairing import compare_public_snapshot
                _require(execution.get('pairing') == condition['pairing']
                         and execution.get('initial_state_matches') is True
                         and same_candidate_initial(execution['initial'], initial), 'execution initial pairing')
                _require(compare_public_snapshot(public, execution['public_snapshot'],
                         api_version=inputs['api_version'])['status'] == 'matched',
                         'execution public pairing')
            elif paired:
                _require(condition['status'] in ('pairing_error', 'language_rejected'),
                         'unmeasured execution pairing')
            if condition.get('evaluation') is not None:
                from experiments.baseline_scoring import score_episode
                contract = inputs['scoring_contract']
                _require(contract is not None, 'missing saved scoring contract')
                # task_contract() authors placement pairs as tuples. JSON stores
                # arrays; restore this scorer boundary so failure-reason text
                # reproduces too, without changing any predicate or saved score.
                contract = dict(contract, placements=[tuple(pair) for pair in contract['placements']])
                scene = next(item for item in inputs['evaluation_data']['scenes']
                             if item['task_id'] == inputs['task_id'])
                score = score_episode(dict(contract, scene=scene), inputs['evaluation_data'],
                                      execution, scoring_version=inputs['scoring_version'])
                saved_score = condition['evaluation']
                if (_hash(score) != _hash(saved_score)
                        and _hash({key: value for key, value in score.items() if key != 'reason'})
                        == _hash({key: value for key, value in saved_score.items() if key != 'reason'})):
                    # JSON converts PyBullet tuples to lists. Historical failure
                    # reasons embedded their Python repr; accept either original
                    # representation only when the complete independent score matches.
                    score = score_episode(dict(contract, scene=scene), inputs['evaluation_data'],
                        _sample_vector_tuples(execution), scoring_version=inputs['scoring_version'])
                _require(_hash(score) == _hash(condition['evaluation']), 'independent outcome/trace')
            if include_executions:
                executions[name] = execution
    return dict(status='valid', replayable=paired, pairing_status=inputs['pairing_status'],
                **({'executions': executions} if include_executions else {}))


def load_replay_inputs(directory: Path) -> dict:
    """Return shared saved inputs after validation; never generate or dispatch.

    A caller that later executes these sources must use containment and fresh
    output paths and label the replay as a development diagnostic. This loader
    does not make old policies a new paired model experiment.
    """
    binding = validate_bundle(directory)
    if not binding['replayable']:
        raise ValueError('Bundle has no validated paired replay inputs')
    inputs = _read(directory / 'inputs.json')
    record = _read(directory / 'record.json')
    return dict(data=inputs['evaluation_data'], task_id=inputs['task_id'],
                initial=_read(directory / 'initial.json'),
                public_snapshot=_read(directory / 'public_input.json'),
                settings=inputs['settings'], messages=_read(directory / 'messages.json'),
                scoring_contract=inputs['scoring_contract'], task_metadata=inputs['task_metadata'],
                bindings={key: inputs[key] for key in ('api_version', 'prompt_version', 'image',
                          'controls', 'evaluation_version', 'scoring_version', 'motion_profile',
                          'source_revision', 'source_hashes', 'verifier_versions')},
                sources={name: _reference(directory, directory / name, condition['source_file'])
                         .read_text(encoding='utf-8') for name, condition in record['conditions'].items()},
                provenance='saved_paired_development_diagnostic_zero_generation')
