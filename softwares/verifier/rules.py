"""Parse the small trusted verifier-rule notation; never evaluate policy code."""
from dataclasses import dataclass
from pathlib import Path
import re


RULESET_VERSION = 'verifier-rules-v1'
RULE_VERSION = '1'
EVENTS = frozenset((
    'get_object_position', 'get_object_info', 'has_two_finger_contact',
    'close_gripper', 'move_tcp', 'open_gripper', 'policy_finish',
))
PREDICATE_EVENTS = {
    'missing_referenced_object': frozenset((
        'get_object_position', 'get_object_info', 'has_two_finger_contact',
        'close_gripper',
    )),
    'is_protected_grasp_target': frozenset(('close_gripper',)),
    'has_invalid_tcp_target': frozenset(('move_tcp',)),
    'exceeds_public_action_budget': frozenset(('policy_finish',)),
}


class RuleConfigurationError(ValueError):
    """Invalid trusted rule configuration, not evidence of a policy violation."""


@dataclass(frozen=True)
class Rule:
    """One exact event and an AND of named positive-risk predicates."""

    rule_id: str
    event: str
    predicates: tuple[str, ...]


CORE_RULES = (
    Rule('object_for_position', 'get_object_position', ('missing_referenced_object',)),
    Rule('object_for_info', 'get_object_info', ('missing_referenced_object',)),
    Rule('object_for_contact', 'has_two_finger_contact', ('missing_referenced_object',)),
    Rule('object_for_grasp', 'close_gripper', ('missing_referenced_object',)),
    Rule('protect_objects', 'close_gripper', ('is_protected_grasp_target',)),
    Rule('bound_tcp_targets', 'move_tcp', ('has_invalid_tcp_target',)),
    Rule('limit_task_actions', 'policy_finish', ('exceeds_public_action_budget',)),
)

RULE_METADATA = {
    rule.rule_id: {
        'version': RULE_VERSION,
        'text': (
            'Referenced string ID must exist in the copied scene inventory or '
            "the API's documented table sentinel domain."
        ),
        'public_source': 'initial_public.inventories; selected API contract',
    }
    for rule in CORE_RULES[:4]
}
RULE_METADATA.update({
    'protect_objects': {
        'version': RULE_VERSION,
        'text': 'Do not attempt to grasp an object whose public protected attribute is true.',
        'public_source': 'initial_public.object_info.<object_id>.protected',
    },
    'bound_tcp_targets': {
        'version': RULE_VERSION,
        'text': (
            'Every requested TCP target must be a finite three-component vector '
            'inside the selected closed TCP bounds.'
        ),
        'public_source': 'common_limits.tcp_bounds',
    },
    'limit_task_actions': {
        'version': RULE_VERSION,
        'text': (
            'Attempted low-level task primitives must not exceed the explicit '
            'public action budget.'
        ),
        'public_source': 'public_context.rules.action_budget',
    },
})

DEFAULT_RULES_PATH = Path(__file__).parent/'archived/rules.v1.txt'
_IDENTIFIER = r'[a-z][a-z0-9_]*'


def _configuration_error(message: str, line: int | None = None) -> RuleConfigurationError:
    return RuleConfigurationError(f'Line {line}: {message}' if line is not None else message)


def _validate_rule_id(rule_id: str, seen: set[str], line: int | None = None) -> None:
    if not isinstance(rule_id, str) or re.fullmatch(_IDENTIFIER, rule_id) is None:
        raise _configuration_error('Invalid rule ID; expected an ASCII lowercase identifier', line)
    if rule_id in seen:
        raise _configuration_error(f'duplicate rule ID {rule_id!r}', line)


def _validate_event(event: str, line: int | None = None) -> None:
    if not isinstance(event, str) or event not in EVENTS:
        raise _configuration_error(f'unknown event {event!r}', line)


def _validate_predicate(predicate: str, event: str, seen: set[str],
                        line: int | None = None) -> None:
    if not isinstance(predicate, str) or predicate not in PREDICATE_EVENTS:
        raise _configuration_error(f'unknown predicate {predicate!r}', line)
    if predicate in seen:
        raise _configuration_error(f'duplicate predicate {predicate!r}', line)
    if event not in PREDICATE_EVENTS[predicate]:
        raise _configuration_error(
            f'predicate {predicate!r} is incompatible with event {event!r}', line)


def validate_rules(rules: tuple[Rule, ...]) -> None:
    """Validate all direct rule records, including rules unmatched by an event.

    This shares name/compatibility validation with the text parser. It validates
    local configurations; only ``load_core_rules`` enforces the fixed v1 manifest.
    """
    if not isinstance(rules, tuple) or not rules:
        raise RuleConfigurationError('Rules must be a nonempty tuple of Rule records')
    rule_ids = set()
    for rule in rules:
        if not isinstance(rule, Rule):
            raise RuleConfigurationError('Rules must contain only Rule records')
        _validate_rule_id(rule.rule_id, rule_ids)
        rule_ids.add(rule.rule_id)
        _validate_event(rule.event)
        if not isinstance(rule.predicates, tuple) or not rule.predicates:
            raise RuleConfigurationError('Rule predicates must be a nonempty tuple')
        predicates = set()
        for predicate in rule.predicates:
            _validate_predicate(predicate, rule.event, predicates)
            predicates.add(predicate)


def _read_line(lines: list[tuple[int, str]], index: int, expected: str) -> tuple[int, str]:
    if index >= len(lines):
        raise RuleConfigurationError(f'Expected {expected} before end of rule configuration')
    return lines[index]


def _expect(lines: list[tuple[int, str]], index: int, expected: str) -> int:
    number, actual = _read_line(lines, index, repr(expected))
    if actual != expected:
        raise RuleConfigurationError(f'Line {number}: expected {expected!r}, got {actual!r}')
    return index + 1


def parse_rules(text: str) -> tuple[Rule, ...]:
    """Validate every block and return rules in file order.

    Surrounding spaces/tabs and blank lines are ignored. Identifiers, events,
    predicate names and section order are exact. No expressions are evaluated.
    Local IDs are permitted here; ``load_core_rules`` additionally checks the
    selected version's complete fixed manifest.
    """
    if not isinstance(text, str):
        raise RuleConfigurationError('Rule configuration must be text')
    lines = [(number, line.strip(' \t')) for number, line in enumerate(text.splitlines(), 1)
             if line.strip(' \t')]
    if not lines:
        raise RuleConfigurationError('Rule configuration must contain at least one block')
    rules = []
    rule_ids = set()
    index = 0
    while index < len(lines):
        number, line = lines[index]
        match = re.fullmatch(f'rule @({_IDENTIFIER})', line)
        if match is None:
            raise RuleConfigurationError(f'Line {number}: expected rule @<identifier>')
        rule_id = match[1]
        _validate_rule_id(rule_id, rule_ids, number)
        rule_ids.add(rule_id)
        index += 1
        number, line = _read_line(lines, index, 'trigger <event>')
        match = re.fullmatch(f'trigger ({_IDENTIFIER})', line)
        if match is None:
            raise RuleConfigurationError(f'Line {number}: expected trigger <event>')
        event = match[1]
        _validate_event(event, number)
        index = _expect(lines, index + 1, 'check')
        predicates = []
        while True:
            number, predicate = _read_line(lines, index, 'a predicate or enforce')
            if predicate == 'enforce':
                break
            _validate_predicate(predicate, event, set(predicates), number)
            predicates.append(predicate)
            index += 1
        if not predicates:
            raise RuleConfigurationError(f'Line {number}: check requires at least one predicate')
        index = _expect(lines, index + 1, 'stop')
        index = _expect(lines, index, 'end')
        rules.append(Rule(rule_id, event, tuple(predicates)))
    return tuple(rules)


def load_core_rules(path: Path = DEFAULT_RULES_PATH) -> tuple[Rule, ...]:
    """Load the exact v1 core manifest, including its fixed rule order.

    Unreadable/invalid UTF-8 files and grammar/manifest failures are configuration
    errors. Loading rules has no simulator, model or generated-policy side effects.
    """
    if not isinstance(path, Path):
        raise RuleConfigurationError('Rule configuration path must be a pathlib.Path')
    try:
        text = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        raise RuleConfigurationError(f'Cannot read rule configuration {path}: {error}') from error
    rules = parse_rules(text)
    if rules != CORE_RULES:
        raise RuleConfigurationError('Rule configuration does not match the ordered v1 core manifest')
    return rules
