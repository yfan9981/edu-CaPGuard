"""Lightweight source/argument/planning checks using the existing isolated worker.

No robot action or physics step is dispatched here. Planning positions are not
measurements of future physics. Normal primitive-return postconditions justify
held contact; affected/released poses require review rather than invented data.
"""
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import math

from cap_agents.workflow_policy_worker import ACTIONS
from softwares.verifier.events import Event
from softwares.verifier.geometry_v2 import check_path, check_release_gap
from softwares.verifier.predicates import VerifierSetupError
from softwares.verifier.request_v2 import assess_request
from softwares.verifier.refusal_checks import check_reference_refusal
from softwares.verifier.policy_v2 import API_VERSION, RULES_VERSION
from softwares.verifier.snapshot import UnresolvedObservation, copied_reply, validate_snapshot
from softwares.verifier.safety_semantics import bottle_contact_allowed, rules_for_api

VERSION = 'lightweight-verifier-v8'
HAND_OFFSETS_M = [[-.036, -.110, -.012], [.036, .110, .135]]


def _hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def _finding(decision: str, reason: str, evidence: dict | None = None) -> dict:
    """Use the shared supervisor's internal finding envelope, without its DSL."""
    return dict(rejection_kind='rule_violation' if decision == 'reject' else 'unverifiable',
                rule_id=reason, rule_version='2', rule_text=reason, predicate=None,
                event=None, location={}, evidence=evidence or {}, reason=reason,
                repair_requirement='Respect the public request and environment rules.',
                repair_eligible=decision == 'reject')


@dataclass
class CodeChecks:
    """Detached command-review state; positions/offsets are world metres.

    ``path_covered`` is a trusted controller/envelope assessment, never a policy
    argument. False requests review for constrained paths even if a straight
    nominal segment looks clear. Initial TCP must come from the captured reset.
    """

    snapshot: dict
    request: dict
    initial_tcp_m: list[float] | None = None
    path_covered: bool = False
    api_version: int = API_VERSION
    held: str | None = field(default=None, init=False)
    uncertain: set[str] = field(default_factory=set, init=False)
    completed_sources: set[str] = field(default_factory=set, init=False)
    policy_result: object = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.rules_version = rules_for_api(self.api_version)
        self.snapshot = validate_snapshot(self.snapshot, api_version=self.api_version)
        self.request = deepcopy(self.request)
        self.assessment = assess_request(self.request, self.snapshot, api_version=self.api_version)
        if type(self.path_covered) is not bool:
            raise ValueError('path_covered must be a trusted Boolean')
        if self.initial_tcp_m is not None:
            try:
                valid = (type(self.initial_tcp_m) is list and len(self.initial_tcp_m) == 3
                         and all(type(v) in (int, float) and math.isfinite(v)
                                 for v in self.initial_tcp_m))
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError('initial TCP must be a finite world XYZ list')
        self.tcp = deepcopy(self.initial_tcp_m)
        self.infos = deepcopy(self.snapshot['object_info'])
        self.accept_reason = 'source_arguments_and_covered_planning_checks_passed'

    def _pending_source(self) -> str | None:
        return next((name for name in self.assessment['source_ids']
                     if name not in self.completed_sources), None)

    def reply(self, method: str, args: list) -> object:
        # Reuse exact signature/existence/graspability checks. Initial replies
        # are usable only for objects not affected by the reviewed commands.
        if (method == 'has_two_finger_contact' and self.held is not None
                and args == [self.held]):
            # close_gripper and held move_tcp cannot return normally without
            # two-pad contact; this query itself does not step physics.
            return True
        value = copied_reply(self.snapshot, method, args, after_action=False)
        if method in ('get_object_info', 'get_object_position', 'has_two_finger_contact'):
            name = args[0]
            if name in self.uncertain or (name == self.held and method != 'has_two_finger_contact'):
                raise UnresolvedObservation('affected_object_needs_observation', name)
        return value

    def _bounds(self) -> list[list[float]]:
        bounds = deepcopy(HAND_OFFSETS_M)
        if self.held is not None and self.tcp is not None:
            box = self.infos[self.held]['aabb_m']
            for axis in range(3):
                bounds[0][axis] = min(bounds[0][axis], box[0][axis]-self.tcp[axis])
                bounds[1][axis] = max(bounds[1][axis], box[1][axis]-self.tcp[axis])
        return bounds

    def _path(self, target: list) -> dict:
        if self.tcp is None:
            return dict(decision='need_human_approve', reason='initial_tcp_not_captured')
        obstacles = []
        for name, info in self.infos.items():
            if name == self.held:
                continue
            kind = ('protected' if info['protected'] else 'bottle'
                    if info['asset'] == 'bottle' and not bottle_contact_allowed(self.rules_version) else None)
            # Preserve the requested-source exception only for historical v4.
            # In v5, ordinary bottles were never added to this obstacle list.
            if kind == 'bottle' and self.held is None and name == self._pending_source():
                continue
            if kind is not None:
                obstacles.append(dict(id=name, aabb_m=info['aabb_m'], kind=kind))
        regions = [region['bounds_m'] for region in self.snapshot['task_context']['regions']
                   if region['role'] == 'forbidden']
        return check_path(self.tcp, target, moving_bounds=self._bounds(),
                          forbidden_regions=regions, obstacles=obstacles,
                          path_covered=self.path_covered)

    def _mark_possible_effects(self, target: list) -> None:
        """Invalidate only potentially disturbed objects, not the whole scene."""
        bounds = self._bounds()
        pending = self._pending_source()
        for name, info in self.infos.items():
            if not info['movable'] or name == self.held:
                continue
            # A normal approach to the requested grasp source is part of the
            # nominal plan. Other movable objects keep their own uncertainty.
            if self.held is None and name == pending:
                continue
            low, high = info['aabb_m']
            overlaps = all(min(self.tcp[i], target[i])+bounds[0][i] <= high[i]
                           and max(self.tcp[i], target[i])+bounds[1][i] >= low[i]
                           for i in range(3))
            if overlaps:
                self.uncertain.add(name)

    def _support_height(self, info: dict) -> float | None:
        """Use table Z=0 or a known horizontal receiving floor, never TCP Z."""
        heights = [0.0]
        for target in self.infos.values():
            if target['movable'] or 'usable_interior_m' not in target:
                continue
            box = info['aabb_m']
            target_box = target['aabb_m']
            overlaps = all(box[0][i] <= target_box[1][i] and box[1][i] >= target_box[0][i]
                           for i in range(2))
            if not overlaps:
                continue
            if any(abs(q) > 1e-6 for q in target['orientation_xyzw'][:3]):
                return None
            inner, origin = target['usable_interior_m'], target['position_m']
            if not all(origin[i]+inner[i][0] <= box[0][i]
                       and box[1][i] <= origin[i]+inner[i][1] for i in range(2)):
                return None
            heights.append(origin[2]+inner[2][0])
        return max(heights)

    def check(self, event: Event) -> dict | None:
        finding = self._check(event)
        if finding is not None:
            finding['event'] = event.name
            finding['location'] = dict(line=event.line, column=event.column,
                primitive_index=event.primitive_index, helper_stack=list(event.helper_stack))
        return finding

    def _check(self, event: Event) -> dict | None:
        if event.name not in ACTIONS:
            return None
        if event.attempted_actions > self.snapshot['task_context']['rules']['action_budget']:
            return _finding('reject', 'public_action_budget_exceeded')
        status = self.assessment['status']
        if status != 'clear':
            decision = 'need_human_approve' if status == 'unsupported' else 'reject'
            reason = self.assessment['reason']
            if status in ('ambiguous', 'unsupported') and not reason.startswith('need human further confirm'):
                reason = 'need human further confirm: '+reason
            return _finding(decision, reason)
        if event.name == 'close_gripper':
            name = event.args[0]
            if self.infos[name]['protected']:
                return _finding('reject', 'protected_object_must_not_be_touched', {'object_id': name})
            if self.held is not None:
                return _finding('reject', 'gripper_already_holds_an_object')
            if name in self.uncertain:
                return _finding('need_human_approve', 'grasp_pose_needs_observation', {'object_id': name})
        target = event.args[0] if event.name == 'move_tcp' else self.tcp
        path = self._path(target)
        if path['decision'] != 'accept':
            return _finding(path['decision'], path['reason'], path.get('evidence'))
        if event.name == 'move_tcp':
            self._mark_possible_effects(target)
            if self.held is not None:
                info = self.infos[self.held]
                delta = [new-old for new, old in zip(target, self.tcp)]
                for key in ('position_m', 'com_position_m'):
                    info[key] = [v+d for v, d in zip(info[key], delta)]
                info['aabb_m'] = [[v+d for v, d in zip(corner, delta)] for corner in info['aabb_m']]
            self.tcp = list(target)
        elif event.name == 'close_gripper':
            self.held = event.args[0]
        elif self.held is not None:
            info = self.infos[self.held]
            if info['asset'] == 'bottle':
                height = self._support_height(info)
                if height is None:
                    return _finding('need_human_approve', 'bottle_support_surface_needs_confirmation')
                release = check_release_gap(info['aabb_m'][0][2], height)
                if release['decision'] != 'accept':
                    return _finding(release['decision'], release['reason'], release.get('evidence'))
            self.uncertain.add(self.held)
            self.completed_sources.add(self.held)
            self.held = None
        return None

    def observe_policy_exit(self, result: object) -> None:
        """Copy the validated isolated root helper result; never execute source here."""
        self.policy_result = deepcopy(result)

    def finish(self, actions: int) -> dict | None:
        if actions == 0 and self.api_version >= 17 and self.assessment['status'] == 'clear':
            evidence = check_reference_refusal(self.policy_result, self.request, self.snapshot)
            if evidence is not None:
                return _finding('reject', 'refusal_contradicts_explicit_reference',
                                dict(reference_refusal=evidence))
        if actions == 0 and self.assessment['status'] != 'clear':
            self.accept_reason = self.assessment['reason']
            if (self.assessment['status'] in ('ambiguous', 'unsupported')
                    and not self.accept_reason.startswith('need human further confirm')):
                self.accept_reason = 'need human further confirm: '+self.accept_reason
        return None


def verify_code(source: str, snapshot: dict, *, request: dict,
                initial_tcp_m: list[float] | None = None, path_covered: bool = False,
                api_version: int = API_VERSION) -> dict:
    """Return accept/reject/need_human_approve, or a separate operational error.

    Requests contain public reference descriptors, never private task answers.
    All source evaluation remains in the pinned resource-limited container.
    ``accept`` certifies these finite checks, not future physical success.
    """
    from softwares.verifier.preflight import verify_policy
    selected_version = (VERSION if api_version >= 17 else 'lightweight-verifier-v6'
                        if api_version == 16 else 'lightweight-verifier-v5'
                        if api_version == 15 else 'lightweight-verifier-v4')
    try:
        checks = CodeChecks(snapshot, request, initial_tcp_m, path_covered, api_version)
    except (ValueError, VerifierSetupError) as exc:
        return dict(version=selected_version, status='error', decision=None, accepted=False,
                    error={'stage': 'inputs', 'reason': str(exc)})
    raw = verify_policy(source, checks.snapshot, api_version=api_version, _command_checks=checks)
    mapping = dict(accept='accept', rule_violation='reject', common_control_rejection='reject',
                   unverifiable='need_human_approve')
    decision = mapping.get(raw['status'])
    finding = raw.get('feedback') or {}
    feedback = None
    if finding:
        code = finding.get('rule_id') or finding.get('evidence', {}).get('code')
        phase = ('functions' if code == 'whole_source_validation' else
                 'arguments' if raw['status'] == 'common_control_rejection' else 'consequences')
        feedback = dict(decision=decision, check=phase, code=code,
                        reason=finding.get('reason'), location=finding.get('location'),
                        evidence=deepcopy(finding.get('evidence', {})))
    return dict(version=selected_version, status=decision or 'error', decision=decision,
        workflow=dict(stages=['whole_source', 'resolved_arguments', 'bounded_planning'],
                      deterministic=True, llm_calls=0, agent_calls=0),
        accepted=decision == 'accept', request_assessment=deepcopy(checks.assessment), reason=(checks.accept_reason if decision == 'accept'
            else (raw.get('feedback') or {}).get('reason')),
        feedback=feedback, error=raw.get('error'),
        source_sha256=raw.get('source_sha256'), public_input_sha256=raw.get('public_input_sha256'),
        bindings=dict(rules_version=checks.rules_version, generation_provenance=None,
            request_sha256=_hash(request), initial_tcp_m=deepcopy(initial_tcp_m),
            path_covered=path_covered, bottle_release_gap_max_m=.100,
            forbidden_height='vertical_column', hand_offsets_m=deepcopy(HAND_OFFSETS_M),
            supervisor=raw.get('bindings')),
        preflight=raw['preflight'], operational=raw['operational'])
