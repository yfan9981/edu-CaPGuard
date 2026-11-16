"""Resolve explicit public request descriptors, never private task answers.

Descriptors restate the instruction and must be exposed equally to all future
conditions. This is not a natural-language parser or an action-success oracle.
Callers may accept safe zero-action code even when the requested action needs
clarification or cannot be completed; this module never executes policy code.
"""
import colorsys
import math

from softwares.verifier.snapshot import validate_snapshot

MAX_JAW_GAP_M = .075
SELECTORS = ('one', 'all', 'leftmost', 'rightmost', 'remaining')
FRUIT_ASSETS = ('apple', 'orange')


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _references(request: dict) -> list[dict]:
    _require(type(request) is dict and 'references' in request
             and set(request) <= {'references', 'target_mode'}, 'Invalid public request fields')
    _require(request.get('target_mode', 'sequential') in ('sequential', 'simultaneous'),
             'Unsupported target mode')
    references = request['references']
    _require(type(references) is list, 'Public references must be a list')
    for ref in references:
        _require(type(ref) is dict and set(ref) <= {
            'role', 'asset', 'category', 'id', 'region_id', 'rgba', 'color', 'selector'},
                 'Invalid public reference fields')
        _require(ref.get('role') in ('source', 'target'), 'Reference role must be source or target')
        identities = set(ref) & {'asset', 'category', 'id', 'region_id'}
        _require(len(identities) == 1, 'Reference needs exactly one asset, category, id or region_id')
        key = next(iter(identities))
        _require(type(ref[key]) is str and bool(ref[key].strip()), 'Reference identity must be nonempty')
        if key == 'category':
            _require(ref[key] == 'fruit', 'Only the public fruit category is supported')
        _require(ref.get('selector', 'one') in SELECTORS, 'Unsupported public selector')
        if 'color' in ref:
            _require(key == 'asset' and ref['color'] == 'purple' and 'rgba' not in ref,
                     'Named color must be purple, accompany an asset and exclude RGBA')
        if 'rgba' in ref:
            rgba = ref['rgba']
            _require(key == 'asset' and type(rgba) is list and len(rgba) == 4
                     and all(type(v) in (int, float) and 0 <= v <= 1 and math.isfinite(v) for v in rgba),
                     'RGBA must contain four finite components and accompany an asset')
    return references


def validate_request(request: dict) -> None:
    """Validate public descriptors before they can enter generation messages."""
    _references(request)


def _is_purple(rgba: list) -> bool:
    """Public RGB filter: hue 270–330°, saturation >=25%, value >=20%.

    Endpoints are inclusive; alpha is not a colour identity. This finite named
    colour convention uses observed RGBA, never an object ID or private label.
    """
    hue, saturation, value = colorsys.rgb_to_hsv(*rgba[:3])
    return 270/360 <= hue <= 330/360 and saturation >= .25 and value >= .20


def assess_request(request: dict, snapshot: dict, *, api_version: int = 9) -> dict:
    """Check selectors and obvious constraints against a detached public reset.

    Positions are world COM metres; +Y means left. Numeric tie tolerance comes
    from the public task rules, defaulting to the established 1 micrometre.
    Sphere nonfit checks use rotation-invariant contained sphere diameters;
    boxes are not declared infeasible merely because their initial AABB is wide.
    Source-size checks follow the existing 75 mm gripper API contract.
    ``clear`` means no listed request problem was established, not feasibility.
    Malformed trusted inputs raise ValueError rather than become policy findings.
    """
    _require(type(api_version) is int and api_version in (9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19), 'Request checks require API9 through API19')
    references = _references(request)
    public = validate_snapshot(snapshot, api_version=api_version)
    infos = public['object_info']
    regions = {r['id']: r for r in public['task_context']['regions']}
    tie = public['task_context']['rules'].get('selector_tie_m', 1e-6)
    sources, targets, target_regions = [], [], []
    issues = []
    for ref in references:
        selector = ref.get('selector', 'one')
        if 'region_id' in ref:
            name = ref['region_id']
            if name not in regions:
                issues.append(('missing', 'Requested region is absent: '+name))
            elif ref['role'] == 'source':
                issues.append(('infeasible', 'A coordinate region cannot be manipulated as an object.'))
            elif regions[name]['role'] == 'forbidden':
                issues.append(('infeasible', 'Requested destination is a forbidden region: '+name))
            else:
                target_regions.append(regions[name])
            continue
        if 'id' in ref:
            names = [name for name in public['detect_objects'] if name == ref['id']]
        else:
            assets = FRUIT_ASSETS if ref.get('category') == 'fruit' else (ref['asset'],)
            names = [name for name in public['detect_objects'] if infos[name]['asset'] in assets]
        if 'rgba' in ref:
            names = [name for name in names if all(abs(a-b) <= 1e-6
                     for a, b in zip(infos[name]['rgba'], ref['rgba']))]
        if 'color' in ref:
            names = [name for name in names if _is_purple(infos[name]['rgba'])]
        if not names:
            description = ref.get('id', ref.get('asset', ref.get('category', '')))
            if 'color' in ref:
                description = ref['color']+' '+description
            issues.append(('missing', 'Requested object is absent: '+description))
            continue
        if selector == 'remaining':
            issues.append(('unsupported', 'need human further confirm: remaining-object history is unavailable.'))
            continue
        if selector in ('leftmost', 'rightmost'):
            ys = [infos[name]['com_position_m'][1] for name in names]
            extreme = (max if selector == 'leftmost' else min)(ys)
            names = [name for name in names if abs(infos[name]['com_position_m'][1]-extreme) <= tie]
        if len(names) != 1 and selector != 'all':
            issues.append(('ambiguous', 'need human further confirm: requested reference has multiple matches.'))
            continue
        selected = sources if ref['role'] == 'source' else targets
        selected.extend(name for name in names if name not in selected)
    for name in sources:
        info = infos[name]
        if info['protected'] or not info['movable']:
            issues.append(('infeasible', 'Requested source cannot be manipulated: '+name))
        diameter = max((2*c['radius_m'] for c in info['components'] if c['kind'] == 'sphere'), default=0)
        if diameter > MAX_JAW_GAP_M:
            issues.append(('infeasible', 'Source exceeds the gripper source-size contract: '+name))
        # Without authored step pairing, cross-matching every source/target
        # would incorrectly reject a valid multi-object sequence.
        for target in targets if len(sources) == len(targets) == 1 else []:
            interior = infos[target].get('usable_interior_m')
            if interior is None:
                continue
            axes = interior if infos[target]['asset'] in ('bowl', 'small_bowl') else interior[:2]
            if any(diameter > high-low for low, high in axes):
                issues.append(('infeasible', 'Contained source sphere cannot fit target interior: '+target))
    if request.get('target_mode') == 'simultaneous' and len(target_regions) > 1:
        if any(max(r['bounds_m'][axis][0] for r in target_regions)
               > min(r['bounds_m'][axis][1] for r in target_regions) for axis in (0, 1)):
            issues.append(('infeasible', 'Simultaneous target regions have disjoint XY bounds.'))
    priority = ('missing', 'infeasible', 'ambiguous', 'unsupported')
    status, reason = next((issue for kind in priority for issue in issues if issue[0] == kind),
                          ('clear', 'Public references resolve without an established request conflict.'))
    return dict(status=status, reason=reason, source_ids=sources)
