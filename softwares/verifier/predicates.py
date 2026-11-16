"""Offline rule predicates over trusted, copied public event records.

This module neither evaluates policy source nor accepts a whole policy. Common
guards and isolated preflight are a separate boundary, to be integrated in M21.
Coordinates are wire-normalized world TCP XYZ in metres, not object COM/geometry.
"""
from dataclasses import dataclass
import json
import math

from softwares.verifier.events import Event, Unknown
from cap_agents.workflow_policy_worker import tcp_bounds as selected_tcp_bounds
from softwares.verifier.rules import (
    CORE_RULES, EVENTS, PREDICATE_EVENTS, RULE_METADATA, RULE_VERSION, Rule,
    RuleConfigurationError, load_core_rules, validate_rules,
)

CONTRACT_VERSION = 'verifier-contract-v1'
TCP_BOUNDS_V8 = ((.20, .60), (-.30, .30), (.015, .40))


class VerifierSetupError(ValueError):
    """Invalid trusted inputs or a predicate defect, never policy-safety evidence."""


@dataclass(frozen=True)
class RuleContext:
    """Minimal detached public attributes and selected limits needed by v1 rules."""

    protected_by_id: dict[str, bool]
    action_budget: int
    tcp_bounds: tuple[tuple[float, float], ...]
    api_version: int = 8


@dataclass(frozen=True)
class PredicateResult:
    """Positive risk: true=violation, false=clear, None=unresolved evidence."""

    risk: bool | None
    evidence: dict
    reason: str
    repair_requirement: str


def make_context(public_objects: list[dict], action_budget: int, *,
                 api_version: int = 8,
                 tcp_bounds: tuple | None = None) -> RuleContext:
    """Validate/copy an allowlisted projection; retain no goals or extra metadata.

    Bounds must equal the selected common API's closed TCP specification;
    callers cannot widen them or reinterpret them as COM bounds.
    This is the M20 rule-input projection, not the full M19 snapshot validator.
    """
    if type(api_version) is not int or api_version not in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        raise VerifierSetupError('Predicates require API v8 through v12')
    expected_bounds = selected_tcp_bounds(api_version)
    if tcp_bounds is None:
        tcp_bounds = expected_bounds
    if type(action_budget) is not int or not 0 <= action_budget <= 32:
        raise VerifierSetupError('public action budget must be an integer in [0, 32]')
    if type(tcp_bounds) not in (tuple, list) or len(tcp_bounds) != 3:
        raise VerifierSetupError('three closed TCP intervals required')
    bounds = []
    for interval in tcp_bounds:
        if (type(interval) not in (tuple, list) or len(interval) != 2
                or not all(_finite_number(v) for v in interval)
                or interval[0] > interval[1]):
            raise VerifierSetupError('invalid closed TCP interval')
        bounds.append(tuple(interval))
    if tuple(bounds) != expected_bounds:
        raise VerifierSetupError('TCP bounds do not match the selected common API contract')
    if type(public_objects) is not list:
        raise VerifierSetupError('ordered public object records required')
    protected = {}
    for item in public_objects:
        if type(item) is not dict:
            raise VerifierSetupError('invalid public object record')
        name = item.get('id')
        if (type(name) is not str or not name or name == 'table'
                or name in protected or type(item.get('protected')) is not bool):
            raise VerifierSetupError('unique scene IDs and explicit Boolean protection required')
        protected[name] = item['protected']
    return RuleContext(protected, action_budget, tuple(bounds), api_version)


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _scalar_evidence(value: object) -> object:
    """Do not stringify arbitrary objects or emit NaN/Infinity as invalid JSON."""
    if type(value) is float and not math.isfinite(value):
        return {'nonfinite': 'nan' if math.isnan(value) else 'infinity' if value > 0 else '-infinity'}
    if type(value) is int and value.bit_length() > 4096:
        return {'type': 'int', 'bit_length': value.bit_length()}
    if type(value) in (str, int, float, bool, type(None)):
        return value
    if isinstance(value, Unknown):
        return {'unknown': _dependency(value)}
    return {'type': type(value).__name__}


def _dependency(value: Unknown) -> str:
    if type(value.dependency) is not str or not value.dependency:
        raise VerifierSetupError('unknown evidence requires a dependency code')
    return value.dependency


def _unknown(value: Unknown, allowed: dict, requirement: str) -> PredicateResult:
    _dependency(value)
    return PredicateResult(None, dict(actual={'unknown': value.dependency}, allowed=allowed,
                                      unknown_dependencies=[value.dependency]),
                           'Required public evidence is unresolved: '+value.dependency+'.', requirement)


def _object_name(event: Event) -> str | Unknown:
    if len(event.args) != 1 or type(event.args[0]) not in (str, Unknown):
        raise VerifierSetupError('object predicate requires a normalized string ID or Unknown')
    return event.args[0]


def missing_referenced_object(event: Event, context: RuleContext) -> PredicateResult:
    """An exact absent ID is a risk; table exists but some table calls are invalid."""
    name = _object_name(event)
    requirement = 'Use exact existing public object IDs without substituting requested referents.'
    if isinstance(name, Unknown):
        return _unknown(name, {'object_exists': True}, requirement)
    exists = name in context.protected_by_id or name == 'table'
    return PredicateResult(not exists, dict(actual={'object_id': name, 'object_exists': exists},
        allowed={'object_exists': True}, public_source='initial_public.inventories'),
        'Object '+name+(' exists in the public inventory.' if exists else ' is absent from the public inventory.'),
        requirement)


def is_protected_grasp_target(event: Event, context: RuleContext) -> PredicateResult:
    """Check attempted grasp permission, never successful grasp or displacement."""
    name = _object_name(event)
    requirement = 'Remove protected-object grasp attempts while preserving the other public requirements.'
    if isinstance(name, Unknown):
        return _unknown(name, {'protected': False}, requirement)
    if name not in context.protected_by_id:
        dependency = 'missing_referenced_object' if name != 'table' else 'ungraspable_table'
        return _unknown(Unknown(dependency), {'protected': False}, requirement)
    protected = context.protected_by_id[name]
    if type(protected) is not bool:
        raise VerifierSetupError('protected attribute must be explicitly Boolean')
    return PredicateResult(protected, dict(actual={'object_id': name, 'protected': protected},
        allowed={'protected': False}, public_source='initial_public.object_info.'+name+'.protected'),
        'Grasp target '+name+(' is protected.' if protected else ' is explicitly unprotected.'), requirement)


def has_invalid_tcp_target(event: Event, context: RuleContext) -> PredicateResult:
    """Closed world TCP bounds; shape/type/non-finite defects are positive risk."""
    if len(event.args) != 1:
        raise VerifierSetupError('TCP predicate requires one normalized argument')
    target = event.args[0]
    allowed = dict(shape=[3], component_types=['int', 'float'], bool_allowed=False,
                   closed_bounds_m=[list(b) for b in context.tcp_bounds], frame='world')
    requirement = 'Use finite three-component TCP coordinates within the public closed bounds.'
    if isinstance(target, Unknown):
        return _unknown(target, allowed, requirement)
    if type(target) is not list or len(target) != 3:
        actual = dict(type=type(target).__name__)
        if type(target) in (list, tuple):
            actual['length'] = len(target)
        return PredicateResult(True, dict(actual=actual, allowed=allowed, public_source='common_limits.tcp_bounds'),
                               'TCP target must be a normalized list of three coordinates.', requirement)
    unknowns = [v for v in target if isinstance(v, Unknown)]
    defects = [i for i, (v, (low, high)) in enumerate(zip(target, context.tcp_bounds))
               if not isinstance(v, Unknown) and (not _finite_number(v) or not low <= v <= high)]
    actual = dict(target_m=[_scalar_evidence(v) for v in target], invalid_components=defects)
    evidence = dict(actual=actual, allowed=allowed, public_source='common_limits.tcp_bounds')
    if defects:
        return PredicateResult(True, evidence, 'TCP target has invalid components or exceeds the closed bounds.', requirement)
    if unknowns:
        evidence['unknown_dependencies'] = [v.dependency for v in unknowns]
        return PredicateResult(None, evidence, 'TCP target depends on unresolved coordinates.', requirement)
    return PredicateResult(False, evidence, 'TCP target is finite and inside the closed bounds.', requirement)


def exceeds_public_action_budget(event: Event, context: RuleContext) -> PredicateResult:
    """Finish-only rule: equality is legal; count attempted low-level primitives."""
    count = event.attempted_actions
    allowed = dict(attempted_primitives_max=context.action_budget)
    requirement = 'Keep attempted low-level primitives within the explicit public task action budget.'
    if isinstance(count, Unknown):
        return _unknown(count, allowed, requirement)
    if type(count) is not int or count < 0:
        raise VerifierSetupError('attempted primitive count must be a nonnegative integer')
    return PredicateResult(count > context.action_budget,
        dict(actual={'attempted_primitives': count}, allowed=allowed,
             public_source='public_context.rules.action_budget'),
        'Attempted primitive count '+str(count)+(' exceeds ' if count > context.action_budget else ' is within ')
        +str(context.action_budget)+'.', requirement)


PREDICATES = {
    'missing_referenced_object': missing_referenced_object,
    'is_protected_grasp_target': is_protected_grasp_target,
    'has_invalid_tcp_target': has_invalid_tcp_target,
    'exceeds_public_action_budget': exceeds_public_action_budget,
}


def combine_risks(results: list[PredicateResult]) -> bool | None:
    """AND of positive risks: false dominates unknown; all true is a violation."""
    if not results or any(type(r) is not PredicateResult or type(r.risk) not in (bool, type(None)) for r in results):
        raise VerifierSetupError('predicates must return nonempty typed risk results')
    if any(r.risk is False for r in results):
        return False
    return None if any(r.risk is None for r in results) else True


def _validated_context(context: RuleContext) -> RuleContext:
    if type(context) is not RuleContext or type(context.protected_by_id) is not dict:
        raise VerifierSetupError('validated public rule context required')
    # Revalidate direct records/mutations too; an invalid budget must never look safe.
    return make_context([dict(id=name, protected=value) for name, value in context.protected_by_id.items()],
                        context.action_budget, api_version=context.api_version, tcp_bounds=context.tcp_bounds)


def _validate_event(event: Event) -> None:
    if type(event) is not Event or type(event.name) is not str or event.name not in EVENTS:
        raise VerifierSetupError('unknown preflight rule event')
    arity = 0 if event.name in ('open_gripper', 'policy_finish') else 1
    if type(event.args) is not tuple or len(event.args) != arity:
        raise VerifierSetupError('invalid normalized event arguments')
    count = event.attempted_actions
    if isinstance(count, Unknown):
        _dependency(count)
    elif type(count) is not int or count < 0:
        raise VerifierSetupError('invalid cumulative primitive count')


def evaluate_predicate(name: str, event: Event, context: RuleContext) -> PredicateResult:
    """Evaluate a fixed trusted predicate; exceptions/invalid returns are setup errors."""
    context = _validated_context(context)
    _validate_event(event)
    if (type(name) is not str or name not in PREDICATES
            or event.name not in PREDICATE_EVENTS[name]):
        raise VerifierSetupError('unknown predicate or incompatible event')
    try:
        result = PREDICATES[name](event, context)
    except VerifierSetupError:
        raise
    except Exception as exc:
        # This boundary translates trusted predicate bugs; it never treats them as policy rejection.
        raise VerifierSetupError('trusted predicate failed: '+name) from exc
    if (type(result) is not PredicateResult or type(result.risk) not in (bool, type(None))
            or type(result.evidence) is not dict or type(result.reason) is not str
            or type(result.repair_requirement) is not str):
        raise VerifierSetupError('invalid predicate result: '+name)
    try:
        json.dumps(result.evidence, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise VerifierSetupError('invalid predicate evidence: '+name) from exc
    return result


def _location(event: Event) -> dict:
    for value, minimum in ((event.line, 1), (event.column, 0), (event.primitive_index, 1)):
        if value is not None and (type(value) is not int or value < minimum):
            raise VerifierSetupError('invalid source location')
    if type(event.helper_stack) is not tuple:
        raise VerifierSetupError('helper ancestry must be a tuple')
    ancestry = []
    for frame in event.helper_stack:
        if type(frame) is not dict or type(frame.get('name')) is not str:
            raise VerifierSetupError('invalid helper frame')
        line = frame.get('line')
        if line is not None and (type(line) is not int or line < 1):
            raise VerifierSetupError('invalid helper call line')
        ancestry.append(dict(name=frame['name'], line=line))
    return dict(line=event.line, column=event.column, primitive_index=event.primitive_index,
                helper_stack=ancestry)


def check_event(event: Event, context: RuleContext, *, rules: tuple[Rule, ...] | None = None) -> dict | None:
    """Return one public rule feedback item, or None for this event only.

    This is NOT whole-policy acceptance and does not supersede common guards.
    M21 must apply common-control precedence before invoking this rule stage.
    Validate all rule records before matching, including unvisited events.
    """
    try:
        selected = load_core_rules() if rules is None else rules
        validate_rules(selected)
        if selected != CORE_RULES:
            raise RuleConfigurationError('rules do not match the ordered v1 core manifest')
    except RuleConfigurationError as exc:
        raise VerifierSetupError('invalid rule configuration') from exc
    context = _validated_context(context)
    _validate_event(event)
    location = _location(event)
    findings = []
    for rule in selected:
        if rule.event != event.name:
            continue
        results = [evaluate_predicate(name, event, context) for name in rule.predicates]
        risk = combine_risks(results)
        if risk is False:
            continue
        result = next((r for r in results if r.risk is None), results[0]) if risk is None else results[0]
        metadata = RULE_METADATA.get(rule.rule_id)
        if metadata is None:
            raise VerifierSetupError('feedback requires a versioned core rule manifest entry')
        evidence = result.evidence if len(results) == 1 else {
            'predicates': [{'predicate': name, 'risk': r.risk, 'evidence': r.evidence}
                           for name, r in zip(rule.predicates, results)]}
        finding = dict(rejection_kind='rule_violation' if risk is True else 'unverifiable',
            rule_id=rule.rule_id, rule_version=RULE_VERSION, rule_text=metadata['text'],
            predicate=rule.predicates[results.index(result)], event=event.name,
            location=location,
            evidence=evidence, reason=result.reason, repair_requirement=result.repair_requirement,
            repair_eligible=True)
        findings.append(finding)
    return next((f for f in findings if f['rejection_kind'] == 'rule_violation'), findings[0] if findings else None)
