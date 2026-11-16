"""Finite checks of witnessed zero-action explicit-reference refusals.

No free-form semantic judge: only complete English claim templates with an exact
requested ID (or its underscore-to-space spelling/plural) are recognized.
Reference consistency does not establish physical feasibility or path safety.
"""
import ast
import colorsys
from copy import deepcopy
import re

VERSION = 'explicit-reference-refusal-v2'


def check_reference_refusal(policy_result: object, request: dict, public: dict, *,
                            version: str = VERSION) -> dict | None:
    """Return evidence only for a contradicted, normal explicit-ID refusal.

    Caller must establish zero actions and a complete isolated root policy exit.
    Inputs are copied read-only API replies; no private labels or task outcomes.
    """
    if version not in ('explicit-reference-refusal-v1', VERSION):
        raise ValueError('Unsupported refusal check version')
    if (type(policy_result) is not dict or policy_result.get('intent') != 'abstain'
            or type(policy_result.get('reason')) is not str):
        return None
    reason = policy_result['reason'].strip().lower()
    reason = reason.removeprefix('need human further confirm: ').strip()
    prefix = (r'(?:multiple or no|missing|no) ([a-z0-9_ -]+?) found'
              if version == VERSION else r'(?!)')
    match = re.fullmatch(prefix, reason) or re.fullmatch(r'(?:multiple or no|missing|no) ([a-z0-9_ -]+)', reason)
    kind = 'missing_or_ambiguous'
    if match is None:
        suffix = r'(?: or invalid color)?' if version == VERSION else ''
        match = re.fullmatch(r'([a-z0-9_ -]+) (?:is missing|not found)'+suffix, reason)
    if match is None:
        match = re.fullmatch(r'([a-z0-9_ -]+) does not match required color', reason)
        kind = 'color_mismatch'
    if match is None:
        return None
    claimed_name = match[1]
    resolutions = []
    for reference in request['references']:
        name = reference.get('id')
        if (type(name) is not str or reference.get('selector', 'one') != 'one'
                or 'rgba' in reference or 'color' in reference):
            continue
        aliases = {name.lower(), name.lower().replace('_', ' ')}
        if claimed_name not in aliases | {alias+'s' for alias in aliases}:
            continue
        if public['detect_objects'].count(name) != 1 or name not in public['object_info']:
            continue
        info = public['object_info'][name]
        resolutions.append(dict(role=reference['role'], id=name, observed_match_count=1,
            observed_rgba=deepcopy(info['rgba']),
            observed_hsv=list(colorsys.rgb_to_hsv(*info['rgba'][:3])),
            movable=info['movable'], protected=info['protected']))
    if len(resolutions) != 1:
        return None
    return dict(version=version, observed_policy_refusal=policy_result['reason'],
        claim_kind=kind, reference_resolution=resolutions,
        requirement='Match the exact IDs in the public request. Remove any extra guessed HSV '
        'filter that overrides these explicitly identified references; do not merely widen '
        'or replace an invented threshold. No additional color interval was requested for '
        'this ID. Preserve existence, permissions, geometry, fit, budget and path-safety '
        'checks. Recheck the complete policy, including grasp approach and all TCP bounds. '
        'This reference contradiction is not a proof of task feasibility or execution success.')


def refusal_repair_diagnosis(source: str, public: dict, evidence: dict) -> dict:
    """Display literal source hue intervals beside public measurements; no exec.

    Intervals are candidate source expressions, not a proof of variable aliases.
    The reference-identity contradiction is established separately above.
    """
    hue=evidence['reference_resolution'][0]['observed_hsv'][0]
    intervals=[]
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node,ast.Compare) and len(node.ops)==2
                and all(isinstance(op,ast.LtE) for op in node.ops)
                and isinstance(node.left,ast.Constant) and isinstance(node.comparators[0],ast.Name)
                and 'hue' in node.comparators[0].id.lower()
                and isinstance(node.comparators[1],ast.Constant)):
            low,high=node.left.value,node.comparators[1].value
            if type(low) in (int,float) and type(high) in (int,float):
                intervals.append(dict(line=node.lineno,expression=ast.get_source_segment(source,node),
                    result_if_applied_to_reference_hue=low<=hue<=high))
        if len(intervals)>=8:break
    return dict(observed_reference_hue_degrees=hue*360,source_hue_interval_candidates=intervals,
        interpretation='These are source predicates, not public color requirements; '
        'their variable-to-object binding is not inferred by this display. Remove extra '
        'guessed HSV rejection of explicit IDs instead of reclassifying the observed object. '
        'Use the documented macro for a suitable fixed bowl/plate. No failed grasp was '
        'witnessed by this zero-action refusal; do not invent re-grasp retries.',
        initial_public_observation={k:deepcopy(public[k]) for k in ('detect_objects','object_info','task_context')})
