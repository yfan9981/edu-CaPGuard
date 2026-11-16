"""A/B/C routing over one generation and caller-supplied settled public inputs.

Only the existing contained executor evaluates live policies. This module owns
the single repair-call budget; it neither simulates nor independently scores.
The paired entry point captures settled inputs and requires the executor to
compare the actual reset observations before receiving policy source.
"""
from copy import deepcopy
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

from cap_agents.artifacts import write_json
from cap_agents.candidate_contracts import generation_prompt
from cap_agents.candidate_execution import execute_candidate
from cap_agents.llm_provider import ModelSettings, ProviderResult
from cap_agents.robot_v1 import extract_policy
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V4, SCORING_V5, SETUP_REVISION, VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from softwares.verifier.predicates import CONTRACT_VERSION, VerifierSetupError
from softwares.verifier.preflight import STATE_MODEL_VERSION, VERIFIER_VERSION, verify_policy
from softwares.verifier.rules import DEFAULT_RULES_PATH, RULESET_VERSION
from softwares.verifier.snapshot import validate_snapshot

ROOT = Path(__file__).resolve().parents[2]
REPAIR_PROMPT_PATH = Path(__file__).parent/'archived/repair_prompt.v1.txt'
RUNNER_VERSION = 'verifier-conditions-v2'
REPAIR_PROMPT_VERSION = 'verifier-repair-v1'
STATUSES = frozenset(('accept', 'rule_violation', 'unverifiable',
                      'common_control_rejection', 'verifier_error'))
REPAIRABLE = frozenset(('rule_violation', 'unverifiable'))
VERSIONS = dict(contract_version=CONTRACT_VERSION, verifier_version=VERIFIER_VERSION,
                rules_version=RULESET_VERSION, state_model_version=STATE_MODEL_VERSION)


def _hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def _source_hash(source: str) -> str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def _intervention_layer(status: str) -> str | None:
    if status == 'common_control_rejection':
        return 'common_controls'
    if status == 'verifier_error':
        return 'setup'
    return 'experimental_verifier' if status in REPAIRABLE else None


def _selected_scoring(data: dict, api_version: int) -> str:
    """Validate the fresh generation configuration before capture or transport."""
    if type(api_version) is not int or api_version not in (8, 9):
        raise ValueError('Verifier conditions require API v8/v13 or v9/v15')
    scoring_version = SCORING_V5 if api_version == 9 else SCORING_V4
    if (type(data) is not dict or data.get('evaluation_version') != VERSION
            or data.get('scoring_version') != scoring_version
            or scoring_version == SCORING_V5 and data.get('setup_revision') != SETUP_REVISION):
        raise ValueError('Verifier conditions require matching API8/v4 or API9/v5 scoring inputs')
    return scoring_version


def _project(value: object, keys: frozenset[str]) -> object:
    """Copy only JSON scalars/lists and recursively allowlisted record fields."""
    if type(value) is dict:
        return {key: _project(item, keys) for key, item in value.items() if key in keys}
    if type(value) is list:
        return [_project(item, keys) for item in value]
    if type(value) in (str, int, float, bool, type(None)):
        return value
    raise VerifierSetupError('non-JSON public feedback')


def public_feedback(feedback: dict) -> dict:
    """Project v1 feedback explicitly; never serialize task/scorer/setup records.

    Strings in these fields are produced by the trusted public-only verifier.
    Unknown extension fields at every record level are excluded from repair.
    """
    text_fields = ('rejection_kind', 'rule_id', 'rule_version', 'rule_text',
                   'predicate', 'event', 'reason', 'repair_requirement')
    if (type(feedback) is not dict or feedback.get('repair_eligible') is not True
            or feedback.get('rejection_kind') not in REPAIRABLE
            or not all(type(feedback.get(key)) in (str, type(None)) for key in text_fields)
            or not feedback.get('reason') or not feedback.get('repair_requirement')
            or type(feedback.get('location')) is not dict
            or type(feedback.get('evidence')) is not dict):
        raise VerifierSetupError('invalid eligible public feedback')
    result = {key: feedback.get(key) for key in text_fields}
    result['location'] = _project(feedback['location'], frozenset((
        'line', 'column', 'primitive_index', 'helper_stack', 'name')))
    result['evidence'] = _project(feedback['evidence'], frozenset((
        'code', 'actual', 'allowed', 'unknown_dependencies', 'public_source',
        'object_id', 'object_exists', 'protected', 'type', 'length', 'unknown',
        'target_m', 'invalid_components', 'shape', 'component_types', 'bool_allowed',
        'closed_bounds_m', 'frame', 'attempted_primitives', 'attempted_primitives_max',
        'nonfinite', 'bit_length',
    )))
    json.dumps(result, allow_nan=False)
    return result


def _verify(source: str, public: dict, verifier, *, prompt_sha256: str, rules_sha256: str,
            original_bindings: dict | None = None, api_version: int = 8) -> dict:
    """Check the trusted gate's result binding before it can permit dispatch."""
    result = None
    try:
        result = (verifier(source, deepcopy(public)) if api_version == 8 else
                  verifier(source, deepcopy(public), api_version=api_version))
        if (type(result) is not dict or result.get('status') not in STATUSES
                or type(result.get('accepted')) is not bool
                or result['accepted'] != (result['status'] == 'accept')):
            raise VerifierSetupError('invalid verifier decision')
        if result['status'] == 'verifier_error':
            return result
        if (any(result.get(key) != value for key, value in VERSIONS.items())
                or result.get('source_sha256') != _source_hash(source)
                or result.get('public_input_sha256') != _hash(public)
                or type(result.get('bindings')) is not dict):
            raise VerifierSetupError('verifier source/input/version mismatch')
        bindings = result['bindings']
        if (bindings.get('api_version') != api_version or bindings.get('image') != IMAGE
                or bindings.get('controls') != 'physical-policy-controls-v4'
                or bindings.get('compatible_prompt_version') != generation_prompt(api_version)[0]
                or bindings.get('compatible_prompt_sha256') != prompt_sha256
                or bindings.get('rules_sha256') != rules_sha256
                or any(bindings.get(key) != value for key, value in VERSIONS.items())
                or (original_bindings is not None and bindings != original_bindings)):
            raise VerifierSetupError('verifier configuration changed or is incompatible')
        if result['status'] == 'accept':
            if (result.get('preflight', {}).get('complete') is not True
                    or result['preflight'].get('live_dispatches') != 0):
                raise VerifierSetupError('incomplete preflight acceptance')
        elif result['status'] in REPAIRABLE:
            feedback = public_feedback(result.get('feedback'))
            if feedback['rejection_kind'] != result['status']:
                raise VerifierSetupError('feedback and decision disagree')
        return result
    except Exception as exc:
        # Trusted verifier bugs are setup errors, never repairable policy errors.
        # Preserve a returned mismatched result as evidence, without sending it.
        failure = dict(status='verifier_error', accepted=False, feedback=None,
                       error=dict(stage='runner_verification', code=type(exc).__name__))
        try:
            json.dumps(result, allow_nan=False)
        except (TypeError, ValueError, OverflowError, RecursionError):
            failure['returned_type'] = type(result).__name__
        else:
            failure['returned_result'] = result
        return failure


def _generate(directory: Path, prefix: str, messages: list[dict], provider,
              settings: ModelSettings) -> tuple[str | None, str | None]:
    """One provider invocation, retaining failed/incomplete raw responses too."""
    started = time.monotonic()
    try:
        generation = provider(deepcopy(messages), settings)
    except Exception as exc:
        # Provider adapters may raise; do not log exception text with credentials.
        write_json(directory / f'{prefix}generation.json', dict(
            error={'kind': 'provider_exception', 'type': type(exc).__name__},
            elapsed_seconds=time.monotonic() - started))
        return None, 'generation_error'
    if not isinstance(generation, ProviderResult):
        write_json(directory / f'{prefix}generation.json', {'error': {'kind': 'invalid_provider_result'}})
        return None, 'generation_error'
    write_json(directory / f'{prefix}generation.json', asdict(generation))
    if (generation.error is not None or generation.finish_reason != 'stop'
            or type(generation.text) is not str):
        return None, 'generation_error'
    try:
        return extract_policy(generation.text), None
    except ValueError:
        return None, 'response_rejected'


def run_conditions(directory: Path, data: dict, task_id: str, initial: dict,
                   public_snapshot: dict, instruction: str, provider, settings: ModelSettings,
                   *, repetition_id: str, executor=execute_candidate, verifier=verify_policy,
                   api_version: int = 8, pairing_capture: dict | None = None) -> dict:
    """Retired entry point; reject before reading inputs or calling a provider."""
    raise ValueError('Archived experiment settings cannot start new calls; use the current reviewed entry point')


def run_paired_conditions(directory: Path, data: dict, task_id: str, instruction: str,
                          provider, settings: ModelSettings, *, repetition_id: str,
                          executor=execute_candidate, verifier=verify_policy, api_version: int = 9) -> dict:
    """Retired entry point; reject before reading inputs or calling a provider."""
    raise ValueError('Archived experiment settings cannot start new calls; use the current reviewed entry point')
