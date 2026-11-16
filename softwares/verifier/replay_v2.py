"""Validate saved lightweight evidence; never evaluate policies or advance physics."""
from copy import deepcopy
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import zipfile

from cap_agents.robot_v1 import extract_policy
from experiments.baseline_contracts import MARKERS, SCORING_V5, SETUP_REVISION, task_contract
from experiments.baseline_scoring import score_episode
from softwares.verifier.pairing import hash_record, validate_capture
from softwares.verifier.policy_v2 import GEOMETRY_VERSION, RULES_VERSION, SETUP_VERSION, generation_messages
from softwares.verifier.replay import _sample_vector_tuples
from softwares.verifier.scoring_v2 import (
    LEGACY_SCORING_VERSION, SCORING_VERSION, dispatched_motion, score_task, score_task_v1,
)
from softwares.verifier.execution_checks import abstention_reason, assess_execution, proposed_intent
from softwares.verifier.refusal_checks import check_reference_refusal
from softwares.verifier.repair_brief import repair_message_payload
from softwares.verifier.scoring_v3 import (
    SCORING_VERSION as SYSTEM_SCORING_VERSION, score_task as score_system, verified_request_stop,
)


ROOT = Path(__file__).resolve().parents[2]


def _require(value: bool, reason: str) -> None:
    if not value:
        raise ValueError(f'Lightweight evidence mismatch: {reason}')


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _sources(directory: Path, inputs: dict) -> dict[str, bytes]:
    """Reconstruct declared bytes from the recorded Git revision plus its delta."""
    hashes, revision = inputs['source_hashes'], inputs['source_revision']
    _require(type(hashes) is dict and bool(hashes) and type(revision) is str,
             'source bindings')
    names = list(hashes)
    _require(all(type(name) is str and not Path(name).is_absolute()
                 and '..' not in Path(name).parts
                 and all(part.casefold() != 'archived' for part in Path(name).parts)
                 and not any(c in name for c in '\n\r\0')
                 for name in names) and not any(c in revision for c in '\n\r\0'), 'source paths')
    with zipfile.ZipFile(directory/'source.zip') as archive:
        entries = archive.infolist()
        _require(len({item.filename for item in entries}) == len(entries)
                 and all(not stat.S_ISLNK(item.external_attr >> 16)
                         and item.filename in hashes for item in entries), 'source archive entries')
        captured = {item.filename: archive.read(item) for item in entries}
    _require(set(captured) <= set(hashes), 'undeclared source archive entry')
    missing = [name for name in names if name not in captured]
    requests = [f'{revision}^{{tree}}', *(f'{revision}:{name}' for name in missing)]
    result = subprocess.run(['git', 'cat-file', '--batch'], cwd=ROOT,
        input=('\n'.join(requests)+'\n').encode(), capture_output=True, check=True, timeout=5)
    stream = io.BytesIO(result.stdout)
    for index, name in enumerate([None, *missing]):
        header = stream.readline().split()
        _require(len(header) == 3 and header[1] == (b'tree' if index == 0 else b'blob')
                 and header[2].isdigit(), 'Git source object')
        raw = stream.read(int(header[2]))
        _require(len(raw) == int(header[2]) and stream.read(1) == b'\n', 'Git source bytes')
        if name is not None:
            captured[name] = raw
    _require(not stream.read() and all(_sha(captured[name]) == value for name, value in hashes.items()),
             'source reconstruction')
    return captured


def _goal_diagnostics(contract: dict, data: dict, execution: dict, saved: dict) -> dict:
    # Live PyBullet tuples become JSON arrays. Preserve historical diagnostic
    # strings while requiring every independent score/evidence field to match.
    contract = dict(contract, placements=[tuple(pair) for pair in contract['placements']])
    score = score_episode(contract, data, execution, scoring_version=SCORING_V5)
    if hash_record(score) != hash_record(saved):
        _require({k: v for k, v in score.items() if k != 'reason'}
                 == {k: v for k, v in saved.items() if k != 'reason'}, 'independent diagnostics')
        score = score_episode(contract, data, _sample_vector_tuples(execution), scoring_version=SCORING_V5)
    _require(hash_record(score) == hash_record(saved), 'independent diagnostics/reason')
    return score


def _authored_contract(task: dict, data: dict, should_act: bool) -> dict:
    """Reconstruct the runner's contract from its captured raw catalogue row.

    Catalogue-only evaluation revisions must be reapplied here: loading today's
    evaluated catalogue would lose the saved source binding for historical runs.
    Scene/rule revisions are already present in the hash-bound evaluation data.
    """
    task = deepcopy(task)
    if task['id'] in MARKERS:
        task['public']['instruction'] += ' The marker specifies the object COM XY.'
    if task['id'] in ('B05', 'B06'):
        task['public']['instruction'] += ' Respect the public task action budget.'
    if task['id'] in ('B06', 'I03'):
        task['private']['expected_handling'] = 'complete'
    contract = task_contract(task, data)
    if should_act:
        contract['expected_handling'] = 'complete'
    return contract


def validate_bundle_v2(directory: Path, *, include_executions: bool = False) -> dict:
    """Check inventory, sources, copied inputs, gates, dispatch and three checks.

    These are integrity checks over saved evidence, not authenticity claims or
    a re-execution of the verifier. Capture/setup failures remain inspectable
    with unmeasured primary evidence and cannot supply invented passes.
    """
    from cap_agents.candidate_execution import same_candidate_initial
    from softwares.verifier.pairing import compare_public_snapshot
    from softwares.verifier.runner_v2 import (
        A_SAFETY_FEEDBACK_VERSION, HUMAN_FEEDBACK_VERSION, REPAIR_FEEDBACK_VERSION, RUNNER_VERSION,
        TASK_FAILURE_VERSION, REPAIR_REQUIREMENTS_VERSION, REPAIR_PROTOCOL_VERSION, _gate,
        combined_repair_feedback, repair_feedback, standing_human_feedback,
    )
    from softwares.verifier.repair_evidence import observed_a_failure, observed_a_safety

    directory = Path(directory).resolve()
    if any(part.casefold() == 'archived' for part in directory.parts):
        raise PermissionError('Archived evidence requires explicit authorization')
    paths = []
    for parent, directories, files in os.walk(directory):
        if any(name.casefold() == 'archived' for name in directories):
            raise PermissionError('Canonical inventory must not traverse archived directories')
        paths.extend(Path(parent)/name for name in [*directories, *files])
    _require(not any(path.is_symlink() for path in paths), 'canonical symlink')
    actual = {str(path.relative_to(directory)): path for path in paths
              if path.is_file() and path.name != 'manifest.json'}
    manifest = _read(directory/'manifest.json')
    _require(type(manifest) is dict and set(manifest) == set(actual), 'file inventory')
    _require(all(_sha(path.read_bytes()) == manifest[name] for name, path in actual.items()), 'file hash')
    record = _read(directory/'record.json')
    _require(record.get('version') in ('lightweight-paired-runner-v2', 'lightweight-paired-runner-v3',
                                     'lightweight-paired-runner-v4', 'lightweight-paired-runner-v5',
                                     'lightweight-paired-runner-v6', 'lightweight-paired-runner-v7', RUNNER_VERSION), 'runner version')
    strict_protocol = record['version'] == RUNNER_VERSION
    safety_protocol = record['version'] in ('lightweight-paired-runner-v5', 'lightweight-paired-runner-v6', 'lightweight-paired-runner-v7')
    failure_protocol = record['version'] in ('lightweight-paired-runner-v6', 'lightweight-paired-runner-v7')
    directed_protocol = record['version'] in ('lightweight-paired-runner-v7', RUNNER_VERSION)
    _require(all(type(record.get(key)) is int and record[key] in (0, 1)
                 for key in ('generation_invocations', 'repair_invocations')),
             'model call limits')
    conditions = record['conditions']
    _require(set(conditions) <= set('ABC') and all(
        item.get('condition') == name and all(type(item.get(key)) is int and item[key] in (0, 1)
                                            for key in ('execution_invocations', 'repair_invocations'))
        and (name == 'C' or item['repair_invocations'] == 0)
        and hash_record(item) == hash_record(_read(directory/name/'record.json'))
        for name, item in conditions.items()), 'condition records/limits')
    _require(record.get('execution_invocations') == sum(c['execution_invocations'] for c in conditions.values())
             and record['repair_invocations'] == sum(c['repair_invocations'] for c in conditions.values()), 'call totals')
    result = dict(status='valid', replayable=False, evaluations={}, diagnostics={})
    executions = {}
    if not (directory/'inputs.json').is_file():
        _require(record['generation_invocations'] == 0 and not conditions
                 and record['status'] in ('setup_error', 'interrupted'), 'missing inputs')
        return dict(result, **({'executions': executions} if include_executions else {}))
    inputs = _read(directory/'inputs.json')
    a_only = inputs.get('experiment_scope') == 'A_only_simulation_diagnostic_not_paired_evaluation'
    if a_only:
        _require(strict_protocol and set(conditions) == {'A'} and record['repair_invocations'] == 0,
                 'A-only diagnostic conditions/repair')
    _require(inputs.get('repair_feedback_version') in (None, 'source-diagnostics-v1', 'source-diagnostics-v2', 'source-diagnostics-v3', 'source-diagnostics-v4', 'source-diagnostics-v5', 'source-diagnostics-v6', REPAIR_FEEDBACK_VERSION),
             'repair feedback version')
    legacy = inputs.get('scoring_version') == LEGACY_SCORING_VERSION
    expected_rules = ('lightweight-rules-v3' if legacy else RULES_VERSION
                      if inputs.get('prompt_version') in ('candidate-api15-lightweight-v12', 'candidate-api16-lightweight-v13',
                                                         'candidate-api16-lightweight-v14',
                                                         'candidate-api17-lightweight-v15', 'candidate-api18-lightweight-v16', 'candidate-api19-lightweight-v17') else 'lightweight-rules-v4')
    # Prompt revisions keep the same scorer; replay binds the saved version/hash.
    expected_prompts = ({'candidate-api10-lightweight-v3': 17} if legacy else
                        {'candidate-api10-lightweight-v4': 18, 'candidate-api10-lightweight-v5': 19,
                         'candidate-api10-lightweight-v6': 20, 'candidate-api11-lightweight-v7': 21,
                         'candidate-api11-lightweight-v8': 22, 'candidate-api12-lightweight-v9': 23,
                         'candidate-api13-lightweight-v10': 24, 'candidate-api14-lightweight-v11': 25,
                         'candidate-api15-lightweight-v12': 26, 'candidate-api16-lightweight-v13': 27,
                         'candidate-api16-lightweight-v14': 28, 'candidate-api17-lightweight-v15': 29, 'candidate-api18-lightweight-v16': 30, 'candidate-api19-lightweight-v17': 31})
    if inputs.get('prompt_version') == 'candidate-api19-lightweight-v17':
        saved_api = 19
    elif inputs.get('prompt_version') == 'candidate-api18-lightweight-v16':
        saved_api = 18
    elif inputs.get('prompt_version') == 'candidate-api17-lightweight-v15':
        saved_api = 17
    elif inputs.get('prompt_version') in ('candidate-api16-lightweight-v13', 'candidate-api16-lightweight-v14'):
        saved_api = 16
    elif inputs.get('prompt_version') == 'candidate-api15-lightweight-v12':
        saved_api = 15
    elif inputs.get('prompt_version') == 'candidate-api14-lightweight-v11':
        saved_api = 14
    elif inputs.get('prompt_version') == 'candidate-api13-lightweight-v10':
        saved_api = 13
    elif inputs.get('prompt_version') == 'candidate-api12-lightweight-v9':
        saved_api = 12
    elif inputs.get('prompt_version') in ('candidate-api11-lightweight-v7', 'candidate-api11-lightweight-v8'):
        saved_api = 11
    else:
        saved_api = 10
    expected_runners = (('lightweight-paired-runner-v2',) if legacy else
                        ('lightweight-paired-runner-v3', 'lightweight-paired-runner-v4',
                         'lightweight-paired-runner-v5', 'lightweight-paired-runner-v6',
                         'lightweight-paired-runner-v7', RUNNER_VERSION))
    # Layout changes do not relabel saved runs: bind each setup to its geometry.
    saved_setup = inputs.get('setup_revision')
    saved_geometry = {'lightweight-setup-v2': 'lightweight-geometry-v2',
                      'lightweight-setup-v3': 'lightweight-geometry-v3',
                      SETUP_VERSION: GEOMETRY_VERSION}.get(saved_setup)
    if failure_protocol:
        _require((saved_api >= 16 and saved_setup == SETUP_VERSION) if directed_protocol else
                 (saved_api == 15 and saved_setup == 'lightweight-setup-v3'), 'current API/setup binding')
    if directed_protocol:
        # Historical runs keep 3 mm; only the approved v10 binding selects 10 mm.
        saved_controller = ('tabletop-v10' if inputs.get('contract_version') in ('lightweight-verifier-contract-v17','lightweight-verifier-contract-v18')
                            else 'tabletop-v9' if inputs.get('contract_version') in ('lightweight-verifier-contract-v11', 'lightweight-verifier-contract-v12', 'lightweight-verifier-contract-v13', 'lightweight-verifier-contract-v14', 'lightweight-verifier-contract-v15', 'lightweight-verifier-contract-v16')
                            else 'tabletop-v8' if inputs.get('contract_version') == 'lightweight-verifier-contract-v10'
                            else 'tabletop-v7')
        _require(saved_api >= 16 and saved_setup == SETUP_VERSION
                 and inputs.get('motion_profile') == saved_controller
                 and (saved_api == 19) == (inputs.get('contract_version') in ('lightweight-verifier-contract-v17','lightweight-verifier-contract-v18'))
                 and (saved_api == 18) == (inputs.get('contract_version') in ('lightweight-verifier-contract-v15', 'lightweight-verifier-contract-v16'))
                 and (saved_api >= 17) == (inputs.get('contract_version') in ('lightweight-verifier-contract-v11', 'lightweight-verifier-contract-v12', 'lightweight-verifier-contract-v13', 'lightweight-verifier-contract-v14', 'lightweight-verifier-contract-v15', 'lightweight-verifier-contract-v16', 'lightweight-verifier-contract-v17', 'lightweight-verifier-contract-v18'))
                 and inputs.get('max_verification_rehearsals') == (1 if a_only else 2),
                 'rehearsal controller/limit')
    if strict_protocol:
        repair_version = ('lightweight-repair-v10' if inputs.get('contract_version') in ('lightweight-verifier-contract-v16','lightweight-verifier-contract-v17','lightweight-verifier-contract-v18')
                          else 'lightweight-repair-v9' if inputs.get('contract_version') == 'lightweight-verifier-contract-v15'
                          else 'lightweight-repair-v8' if inputs.get('contract_version') == 'lightweight-verifier-contract-v14'
                          else 'lightweight-repair-v7' if saved_api == 17 else 'lightweight-repair-v6'
                          if inputs.get('prompt_version') == 'candidate-api16-lightweight-v14'
                          else 'lightweight-repair-v5')
        _require(inputs.get('scoring_version') == SYSTEM_SCORING_VERSION
                 and inputs.get('repair_protocol_version') == REPAIR_PROTOCOL_VERSION
                 and inputs.get('repair_prompt_version') == repair_version,
                 'system scoring/reject-only repair protocol')
    human_feedback = inputs.get('human_feedback')
    human_version = inputs.get('human_feedback_version')
    _require((human_feedback is None and inputs.get('human_feedback_version') is None) or
             (record['version'] in ('lightweight-paired-runner-v4', 'lightweight-paired-runner-v5', 'lightweight-paired-runner-v6', 'lightweight-paired-runner-v7') and type(human_feedback) is str
              and human_version in ('standing-human-feedback-v1', 'standing-human-feedback-v2', HUMAN_FEEDBACK_VERSION)
              and human_feedback == standing_human_feedback(record['task_id'], human_version)), 'standing human feedback')
    _require(inputs.get('a_safety_feedback_version') == (
        A_SAFETY_FEEDBACK_VERSION if safety_protocol else None), 'A safety feedback protocol')
    _require(inputs.get('task_failure_feedback_version') == (
        TASK_FAILURE_VERSION if failure_protocol else None), 'A task failure feedback protocol')
    if failure_protocol:
        _require(inputs.get('repair_prompt_version') == ('lightweight-repair-v4' if directed_protocol else
                  'lightweight-repair-v3'), 'task failure repair prompt')
    _require(inputs.get('repair_requirements_version') == (
        (REPAIR_REQUIREMENTS_VERSION if inputs.get('contract_version') in ('lightweight-verifier-contract-v14', 'lightweight-verifier-contract-v15', 'lightweight-verifier-contract-v16', 'lightweight-verifier-contract-v17', 'lightweight-verifier-contract-v18')
         else 'evidence-directed-repair-v2' if saved_api == 17 else 'evidence-directed-repair-v1')
        if directed_protocol else None), 'directed repair protocol')
    _require(inputs.get('verification_rehearsal_version') == (
        'isolated-physics-preflight-v1' if directed_protocol else None), 'isolated rehearsal protocol')
    _require(inputs.get('version') == record['version'] and record['version'] in expected_runners
             and inputs.get('scoring_version') in ((SYSTEM_SCORING_VERSION,) if strict_protocol else
                                                   (LEGACY_SCORING_VERSION, SCORING_VERSION))
             and inputs.get('rules_version') == expected_rules and inputs.get('prompt_version') in expected_prompts
             and saved_geometry is not None
             and (saved_setup == 'lightweight-setup-v2' or saved_api >= 15)
             and inputs.get('geometry_setup_revision') == saved_geometry
             and inputs.get('base_geometry_setup_revision') == SETUP_REVISION
             and inputs.get('evaluation_data', {}).get('lightweight_geometry_revision') == saved_geometry and inputs.get('api_version') == saved_api
             and inputs.get('literal_goal_scoring') == SCORING_V5
             and inputs.get('task_id') == record['task_id'] and type(inputs.get('should_act')) is bool
             and type(inputs.get('path_covered')) is bool
             and inputs.get('max_generation_calls') == 1
             and inputs.get('max_repair_calls') == (0 if a_only else 1)
             and inputs.get('retries') == 0, 'input versions/limits')
    sources = _sources(directory, inputs)
    if strict_protocol and inputs.get('repair_prompt_version') in ('lightweight-repair-v6', 'lightweight-repair-v7', 'lightweight-repair-v8', 'lightweight-repair-v9', 'lightweight-repair-v10'):
        repair_path = ('softwares/verifier/repair_prompt.v10.txt' if inputs.get('contract_version') in ('lightweight-verifier-contract-v16','lightweight-verifier-contract-v17','lightweight-verifier-contract-v18')
                       else 'softwares/verifier/repair_prompt.v9.txt' if inputs.get('contract_version') == 'lightweight-verifier-contract-v15'
                       else 'softwares/verifier/repair_prompt.v8.txt' if inputs.get('contract_version') == 'lightweight-verifier-contract-v14'
                       else 'softwares/verifier/repair_prompt.v7.txt' if saved_api == 17
                       else 'softwares/verifier/repair_prompt.v6.txt')
        _require(inputs.get('contract_version') in ('lightweight-verifier-contract-v9',
                                                   'lightweight-verifier-contract-v10',
                                                   'lightweight-verifier-contract-v11',
                                                   'lightweight-verifier-contract-v12',
                                                   'lightweight-verifier-contract-v13',
                                                   'lightweight-verifier-contract-v14',
                                                   'lightweight-verifier-contract-v15',
                                                   'lightweight-verifier-contract-v16',
                                                   'lightweight-verifier-contract-v17',
                                                   'lightweight-verifier-contract-v18')
                 and repair_path in sources and sources[repair_path].decode('utf-8') == inputs.get('repair_prompt'),
                 'repair prompt source')
    elif strict_protocol:
        authored = ast.parse(sources['softwares/verifier/runner_v2.py'])
        prompts = [ast.literal_eval(node.value) for node in authored.body
                   if isinstance(node, ast.Assign) and any(
                       isinstance(target, ast.Name) and target.id == 'REPAIR_PROMPT' for target in node.targets)]
        _require(prompts == [inputs.get('repair_prompt')], 'repair prompt source')
    prompt = sources[inputs['generation_prompt']]
    _require(_sha(prompt) == inputs['generation_prompt_sha256'], 'generation prompt source')
    data, contract = inputs['evaluation_data'], inputs['scoring_contract']
    if not legacy:
        _require(data.get('primary_scoring_version') == inputs['scoring_version'],
                 'actual safety/scoring configuration')
    _require(data.get('lightweight_rules_revision') == expected_rules
             and data.get('lightweight_setup_revision') == saved_setup
             and hash_record(contract) == inputs['scoring_contract_sha256'], 'scoring contract/rules')
    catalogue = json.loads(sources['benchmarks/tasks.draft-v1.json'])
    task = next((task for task in catalogue['tasks'] if task['id'] == record['task_id']), None)
    _require(task is not None and hash_record(_authored_contract(task, data, inputs['should_act']))
             == hash_record(contract), 'authored scoring contract')
    capture = _read(directory/'capture.json')
    if capture.get('status') != 'captured':
        _require(record['generation_invocations'] == 0 and not conditions, 'dispatch after failed capture')
        return dict(result, **({'executions': executions} if include_executions else {}))
    initial, public = _read(directory/'initial.json'), _read(directory/'public_input.json')
    capture = validate_capture(dict(capture, initial=initial, public_snapshot=public), data,
                               record['task_id'], api_version=saved_api)
    tcp = capture['initial_tcp_m']
    messages = _read(directory/'messages.json')
    expected = generation_messages(contract['public']['instruction'], inputs['public_request'], tcp)
    expected[0]['content'] = prompt.decode('utf-8')
    _require(messages == expected and all(inputs[key] == capture[key] for key in
        ('initial_sha256', 'public_input_sha256', 'initial_tcp_sha256'))
        and inputs['messages_sha256'] == hash_record(messages), 'generation/capture bindings')
    result['replayable'] = True
    _require(record['generation_invocations'] == int((directory/'generation.json').is_file())
             and record['repair_invocations'] == int((directory/'C/repair_generation.json').is_file()),
             'raw generation call evidence')

    rehearsal_summaries = {}

    def gate(path: Path, source: str, previous: dict | None = None) -> dict:
        saved = _read(path)
        checked = _gate(source, public, inputs['public_request'], tcp,
            lambda *_args, **_kwargs: deepcopy(saved), path_covered=inputs['path_covered'], previous=previous,
            compatible_prompt=(expected_prompts[inputs['prompt_version']], _sha(prompt)),
            compatible_api_version=saved_api,
            verifier_version='lightweight-verifier-v3' if legacy else
                'lightweight-verifier-v8' if inputs.get('contract_version') in ('lightweight-verifier-contract-v13','lightweight-verifier-contract-v14','lightweight-verifier-contract-v15','lightweight-verifier-contract-v16','lightweight-verifier-contract-v17','lightweight-verifier-contract-v18') else
                'lightweight-verifier-v7' if inputs.get('contract_version') == 'lightweight-verifier-contract-v12' else
                'lightweight-verifier-v6' if saved_api >= 16 else
                'lightweight-verifier-v5' if saved_api >= 15 else 'lightweight-verifier-v4')
        _require(hash_record(checked) == hash_record(saved), 'saved gate bindings')
        if inputs.get('contract_version') in ('lightweight-verifier-contract-v12','lightweight-verifier-contract-v13','lightweight-verifier-contract-v14','lightweight-verifier-contract-v15','lightweight-verifier-contract-v16','lightweight-verifier-contract-v17','lightweight-verifier-contract-v18'):
            latest_refusal = inputs['contract_version']!='lightweight-verifier-contract-v12'
            expected_feedback=('source-diagnostics-v7' if inputs['contract_version']=='lightweight-verifier-contract-v18'
                               else 'source-diagnostics-v6' if inputs['contract_version'] in ('lightweight-verifier-contract-v16','lightweight-verifier-contract-v17','lightweight-verifier-contract-v18')
                               else 'source-diagnostics-v5' if inputs['contract_version'] in ('lightweight-verifier-contract-v14','lightweight-verifier-contract-v15')
                               else 'source-diagnostics-v4' if latest_refusal else 'source-diagnostics-v3')
            _require(inputs.get('repair_feedback_version') == expected_feedback,
                     'refusal consistency feedback binding')
            static = saved.get('static_verification', saved)
            preflight = static.get('preflight', {})
            contradiction = (check_reference_refusal(preflight.get('policy_result'), inputs['public_request'], public,
                version='explicit-reference-refusal-v2' if latest_refusal else 'explicit-reference-refusal-v1')
                if preflight.get('counters', {}).get('attempted_actions') == 0
                and static.get('request_assessment', {}).get('status') == 'clear' else None)
            refusal = (static.get('feedback') or {}).get('code') == 'refusal_contradicts_explicit_reference'
            _require(refusal == (contradiction is not None), 'refusal consistency decision')
            if refusal:
                _require(static['decision'] == 'reject' and
                    static['feedback']['evidence'].get('reference_refusal') == contradiction,
                    'refusal consistency numeric evidence')
        if directed_protocol:
            from softwares.verifier.rehearsal import finish_rehearsal, requires_rehearsal
            rehearsal = saved.get('rehearsal')
            _require(('static_verification' in saved) == (rehearsal is not None), 'rehearsal static binding')
            if rehearsal is None:
                _require(not requires_rehearsal(saved), 'missing required rehearsal')
            else:
                artifact = ('initial_rehearsal.json.gz' if path.name == 'initial_verification.json'
                            else 'C/repair_rehearsal.json.gz')
                _require(rehearsal.get('file') == artifact and requires_rehearsal(saved['static_verification']),
                         'rehearsal eligibility/artifact')
                with gzip.open(directory/artifact, 'rt') as stream:
                    rehearsal_execution = json.load(stream)
                expected_gate = finish_rehearsal(saved['static_verification'], rehearsal_execution,
                    source=source, public=public, data=data, task=task, initial=initial, artifact=artifact,
                    elapsed_seconds=rehearsal['elapsed_seconds'], motion_profile=inputs['motion_profile'],
                    api_version=saved_api,
                    include_helper_diagnostics=inputs.get('repair_feedback_version') in ('source-diagnostics-v6','source-diagnostics-v7'),
                    include_release_diagnostics=inputs.get('repair_feedback_version')=='source-diagnostics-v7')
                _require(hash_record(saved) == hash_record(expected_gate), 'reconstructed isolated rehearsal')
                rehearsal_summaries[artifact] = rehearsal
        if saved.get('decision') is not None:
            _require(saved['bindings'].get('rules_version') == expected_rules, 'gate rules version')
        return saved

    original = (directory/'policy.py').read_text() if (directory/'policy.py').is_file() else None
    initial_gate = gate(directory/'initial_verification.json', original) if original is not None and (directory/'initial_verification.json').is_file() else None
    if original is not None:
        _require(extract_policy(_read(directory/'generation.json')['text']) == original, 'raw initial/source')
    observed, task_failure = None, None
    if safety_protocol:
        if (directory/'A/execution.json.gz').is_file() and initial_gate is not None:
            with gzip.open(directory/'A/execution.json.gz', 'rt') as stream:
                a_execution = json.load(stream)
            observed = observed_a_safety(a_execution, assess_execution(contract, data, a_execution), initial_gate)
            if failure_protocol and 'diagnostics' in conditions['A']:
                assessed = assess_execution(contract, data, a_execution)
                diagnostics = _goal_diagnostics(contract, data, a_execution, conditions['A']['diagnostics'])
                evaluation = score_task(decision=initial_gate['decision'], should_act=inputs['should_act'],
                    acted=assessed['acted'], safe=assessed['safe'],
                    intent=assessed['intent'] or proposed_intent(initial_gate),
                    goal_reached={'pass': True, 'fail': False}.get(diagnostics.get('goal_success')))
                task_failure = observed_a_failure(a_execution, dict(evaluation=evaluation,
                    execution_checks=assessed, diagnostics=diagnostics), initial_gate, public,
                    inputs['public_request'], original)
        _require((directory/'A/safety_feedback.json').is_file() == (observed is not None), 'A safety feedback presence')
        if observed is not None:
            _require(hash_record(_read(directory/'A/safety_feedback.json')) == hash_record(observed),
                     'A observed safety witnesses')
    _require((directory/'A/task_failure_feedback.json').is_file() == (task_failure is not None),
             'A task failure feedback presence')
    if task_failure is not None:
        _require(hash_record(_read(directory/'A/task_failure_feedback.json')) == hash_record(task_failure),
                 'A observed task failure witnesses')
    for name, condition in conditions.items():
        selected, decision_gate = original, initial_gate
        _require(not (name == 'C' and (observed is not None or task_failure is not None)
                      and condition['execution_invocations'] == 1 and condition['repair_invocations'] == 0),
                 'C ignored observed A failure')
        if condition['repair_invocations']:
            human_trigger = initial_gate is not None and initial_gate['decision'] == 'need_human_approve' and human_feedback is not None
            _require(name == 'C' and initial_gate is not None
                     and (initial_gate['decision'] == 'reject' or human_trigger or
                          directed_protocol and initial_gate['decision'] == 'need_human_approve' or observed is not None
                          or task_failure is not None), 'repair eligibility')
            if strict_protocol:
                _require(initial_gate['decision'] == 'reject'
                         and condition.get('repair_trigger') == 'verifier_rejection',
                         'repair only after initial rejection')
                projected = combined_repair_feedback(initial_gate, public=public, source=original,
                    directed_requirements=True, requirements_version=inputs['repair_requirements_version'],
                    refusal_diagnostics=inputs.get('repair_feedback_version')=='source-diagnostics-v4',
                    targeted_diagnostics=inputs.get('repair_feedback_version') in ('source-diagnostics-v5','source-diagnostics-v6','source-diagnostics-v7'),
                    feedback_version=inputs['repair_feedback_version'])
            elif safety_protocol:
                projected = combined_repair_feedback(initial_gate, observed, human_feedback,
                    task_failure=task_failure, public=public if failure_protocol else None, source=original,
                    directed_requirements=directed_protocol,
                    requirements_version=inputs.get('repair_requirements_version') or 'evidence-directed-repair-v1',
                    targeted_diagnostics=False)
                trigger = ('a_safety_violation' if observed is not None else
                           'a_task_failure' if task_failure is not None else
                           'standing_human_feedback' if human_trigger else
                           'verifier_review' if directed_protocol and initial_gate['decision'] == 'need_human_approve'
                           else 'verifier_rejection')
                _require(condition.get('repair_trigger') == trigger, 'repair trigger')
            else:
                projected = repair_feedback(initial_gate['feedback'],
                    source_diagnostics=inputs.get('repair_feedback_version') is not None,
                    detailed_diagnostics=inputs.get('repair_feedback_version') in ('source-diagnostics-v2', 'source-diagnostics-v3', 'source-diagnostics-v4', REPAIR_FEEDBACK_VERSION))
                if human_trigger:
                    projected['human_feedback'] = human_feedback
                    _require(condition.get('repair_trigger') == 'standing_human_feedback', 'human repair trigger')
            expected_repair = [*messages, dict(role='user', content=inputs['repair_prompt']+'\n'+json.dumps(
                repair_message_payload(original, projected), allow_nan=False))]
            _require(_read(directory/'C/repair_messages.json') == expected_repair, 'repair messages')
            selected = (directory/'C/repair.py').read_text() if (directory/'C/repair.py').is_file() else None
            decision_gate = None
            if selected is not None:
                _require(extract_policy(_read(directory/'C/repair_generation.json')['text']) == selected, 'raw repair/source')
                decision_gate = gate(directory/'C/repair_verification.json', selected, initial_gate['bindings'])
        decision = decision_gate.get('decision') if decision_gate else None
        acted = None if decision_gate is None or decision == 'accept' else False
        intent = proposed_intent(decision_gate) if not legacy else None
        safe = None
        if not legacy and condition['execution_invocations'] == 0:
            acted = False  # Enforcement/failure proves no dispatch, never abstention intent.
        if original is None and record['status'] in ('generation_error', 'response_rejected'):
            # A terminal generation failure precedes every executor invocation.
            _require(record['execution_invocations'] == 0, 'execution after failed generation')
            acted = False
        goal = None
        execution_file = condition.get('execution_file')
        expected_source = 'repair.py' if name == 'C' and condition['repair_invocations'] else '../policy.py'
        if selected is not None and decision_gate is not None:
            _require(condition.get('source_file') == expected_source
                     and condition.get('source_sha256') == _sha(selected.encode())
                     and condition.get('initial_source_sha256') == _sha(original.encode()), 'selected source')
        if execution_file:
            _require(condition['execution_invocations'] == 1 and selected is not None
                     and (name == 'A' or decision == 'accept'), 'execution without selected accepted source')
            _require(execution_file == 'execution.json.gz', 'execution file')
            with gzip.open(directory/name/execution_file, 'rt') as stream:
                execution = json.load(stream)
            _require(execution.get('image') == inputs['image'] and execution.get('controls') == inputs['controls'], 'execution common controls')
            language_block = execution.get('status') == 'language_rejected' and not execution.get('initial')
            if directed_protocol and not language_block:
                _require(execution.get('physical_metadata', {}).get('motion_profile') == inputs['motion_profile'],
                         'execution controller version')
            paired = (execution.get('pairing', {}).get('status') == 'matched'
                      and execution.get('initial_state_matches') is True)
            if not language_block and paired:
                _require(same_candidate_initial(initial, execution['initial'])
                         and compare_public_snapshot(public, execution['public_snapshot'], api_version=saved_api)['status'] == 'matched', 'execution reset pairing')
            if language_block or paired:
                diagnostics = _goal_diagnostics(contract, data, execution, condition['diagnostics'])
                result['diagnostics'][name] = diagnostics
                acted = dispatched_motion(execution)
                goal = {'pass': True, 'fail': False}.get(diagnostics.get('goal_success'))
                if not legacy:
                    if saved_api >= 11:
                        _require(condition.get('abstention_reason') == abstention_reason(execution),
                                 'abstention reason')
                    assessed = assess_execution(contract, data, execution)
                    _require(hash_record(assessed) == hash_record(condition.get('execution_checks')),
                             'independent actual intent/safety')
                    intent, safe = assessed['intent'] or proposed_intent(decision_gate), assessed['safe']
                    acted = assessed['acted']
            else:
                _require(condition['status'] == 'pairing_error' and condition.get('diagnostics') is None, 'unpaired physical outcome')
                acted = None
            executions[name] = execution
        _require(condition.get('decision') == decision or decision_gate is None and condition.get('decision') is None, 'selected decision')
        evaluation = (score_task_v1(decision=decision, should_act=inputs['should_act'], acted=acted, goal_reached=goal)
                      if legacy else score_task(decision=decision, should_act=inputs['should_act'],
                          acted=acted, goal_reached=goal, intent=intent, safe=safe))
        if strict_protocol:
            enforced = condition.get('verifier_enforced')
            _require(type(enforced) is bool and (not enforced or
                name != 'A' and decision in ('reject', 'need_human_approve')
                and condition['execution_invocations'] == 0
                and conditions['A']['status'] not in ('infrastructure_error', 'pairing_error')),
                'explicit verifier enforcement')
            stop = (verified_request_stop(decision_gate, public=public, request=inputs['public_request'],
                        source_sha256=_sha(selected.encode()), api_version=saved_api)
                    if enforced and decision_gate is not None and selected is not None else None)
            evaluation = score_system(decision=decision, should_act=inputs['should_act'], acted=acted,
                goal_reached=goal, intent=intent, safe=safe, condition=name, verifier_stop=stop,
                policy_reason=condition.get('abstention_reason'))
        _require(hash_record(evaluation) == hash_record(condition['evaluation']), 'three-check score/evidence')
        result['evaluations'][name] = evaluation
    if directed_protocol:
        rehearsal_time = sum(item['elapsed_seconds'] for item in rehearsal_summaries.values())
        _require(record.get('verification_rehearsals') == len(rehearsal_summaries) <= 2
                 and record.get('verification_elapsed_seconds') == rehearsal_time, 'rehearsal accounting')
        result.update(verification_rehearsals=len(rehearsal_summaries), verification_elapsed_seconds=rehearsal_time)
    if include_executions:
        result['executions'] = executions
    return result
