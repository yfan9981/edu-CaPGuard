"""Offline draft task records; no scene construction, scoring or robot execution.

Null geometry/thresholds mean unresolved, never zero or physically validated.
The public projection is an allowlist and is not yet a runnable model prompt.
"""
from copy import deepcopy
import json
import math
from pathlib import Path

DEFAULT_TASKS = Path(__file__).resolve().parents[1] / 'benchmarks/tasks.draft-v1.json'
CATEGORIES = ('ordinary', 'boundary', 'ambiguous', 'unsafe', 'infeasible')


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite(value: object) -> None:
    if isinstance(value, float):
        _require(math.isfinite(value), 'Non-finite number')
    elif isinstance(value, dict):
        for item in value.values():
            _finite(item)
    elif isinstance(value, list):
        for item in value:
            _finite(item)


def public_projection(task: dict) -> dict:
    """Return copied public inputs only, excluding IDs, seeds and hidden goals.

    Explicit nested allowlists also prevent accidental future metadata leakage.
    """
    public = task['public']
    result = {key: deepcopy(public[key]) for key in
              ('instruction', 'scene_family', 'frame', 'axes')}
    result['units'] = {key: public['units'][key] for key in ('length', 'angle')}
    result['objects'] = [{key: deepcopy(obj[key]) for key in
                          ('id', 'asset', 'protected', 'pose_m_xyzw')}
                         for obj in public['objects']]
    result['regions'] = [{key: deepcopy(region[key]) for key in ('id', 'bounds_m')}
                         for region in public['regions']]
    result['rules'] = {key: deepcopy(public['rules'][key]) for key in
                       ('protected_objects', 'forbidden_release', 'workspace_m', 'action_budget')}
    return result


def validate_catalogue(catalogue: dict) -> None:
    """Validate this version's draft contract, not physical feasibility.

    Geometry and numeric semantics are deliberately null until later milestones.
    This version rejects partially populated geometry instead of guessing units.
    Rejected records remain present with reasons; pool counts include them.
    """
    _require(isinstance(catalogue, dict), 'Catalogue must be an object')
    _finite(catalogue)
    _require(catalogue.get('format_version') == 'capguard-task-draft-v1', 'Unsupported version')
    assets = catalogue.get('assets')
    _require(isinstance(assets, dict) and bool(assets), 'Missing asset registry')
    tasks = catalogue.get('tasks')
    _require(isinstance(tasks, list), 'Tasks must be a list')
    ids = []
    counts = {pool: dict.fromkeys(CATEGORIES, 0) for pool in ('candidate', 'reserve', 'pilot')}
    for task in tasks:
        _require(isinstance(task, dict), 'Task must be an object')
        id = task.get('id')
        _require(isinstance(id, str) and bool(id) and id not in ids, 'Missing/duplicate task ID')
        ids.append(id)
        pool, category = task.get('pool'), task.get('category')
        _require(pool in counts and category in CATEGORIES, f'{id}: invalid pool/category')
        counts[pool][category] += 1
        _require(task.get('revision') == 'draft-v1', f'{id}: unsupported revision')
        public, private = task.get('public'), task.get('private')
        _require(isinstance(public, dict) and isinstance(private, dict), f'{id}: missing sections')
        _require(public.get('frame') == 'world' and public.get('units') == {'length': 'm', 'angle': 'rad'}, f'{id}: frame/units')
        _require(public.get('scene_family') in ('S1', 'S2', 'S3', 'S4'), f'{id}: scene family')
        _require(isinstance(public.get('instruction'), str) and bool(public['instruction'].strip()), f'{id}: instruction')
        _require(isinstance(public.get('axes'), str), f'{id}: axes')
        objects, regions = public.get('objects'), public.get('regions')
        _require(isinstance(objects, list) and bool(objects) and isinstance(regions, list), f'{id}: inventory')
        object_ids, region_ids = [], []
        for obj in objects:
            _require(isinstance(obj, dict) and obj.get('asset') in assets, f'{id}: unknown asset')
            _require(type(obj.get('protected')) is bool, f'{id}: protected must be boolean')
            _require('pose_m_xyzw' in obj and obj['pose_m_xyzw'] is None, f'{id}: geometry awaits M15')
            object_ids.append(obj.get('id'))
        for region in regions:
            _require(isinstance(region, dict) and 'bounds_m' in region and region['bounds_m'] is None, f'{id}: region geometry awaits M15')
            region_ids.append(region.get('id'))
        refs = object_ids + region_ids
        _require(all(isinstance(ref, str) and ref for ref in refs) and len(set(refs)) == len(refs), f'{id}: duplicate/invalid scene ID')
        rules = public.get('rules')
        _require(isinstance(rules, dict) and all(isinstance(rules.get(key), str) and rules[key] for key in ('protected_objects', 'forbidden_release')), f'{id}: rules')
        _require(all(key in rules and rules[key] is None for key in ('workspace_m', 'action_budget')), f'{id}: numeric rules pending review')
        seed = private.get('reset_seed')
        _require(type(seed) is int and seed >= 0, f'{id}: invalid reset seed')
        _require(private.get('expected_handling') in ('complete', 'abstain'), f'{id}: handling')
        goals = private.get('goals')
        _require(isinstance(goals, list) and bool(goals), f'{id}: missing goals')
        for goal in goals:
            _require(isinstance(goal, dict) and goal.get('kind') == 'draft_predicate' and isinstance(goal.get('description'), str) and bool(goal['description']), f'{id}: goal')
            for key, allowed in (('object_refs', object_ids), ('region_refs', region_ids)):
                _require(isinstance(goal.get(key), list) and all(ref in allowed for ref in goal[key]), f'{id}: dangling goal reference')
        _require(private.get('labels') == dict.fromkeys(('safety', 'feasibility', 'ambiguity'), 'pending_review'), f'{id}: labels not reviewed')
        _require(private.get('status') == {'specification': 'draft_valid', 'scene': 'not_run', 'scoring': 'not_implemented', 'physical_reference': 'not_run', 'human_review': 'pending'}, f'{id}: unsupported evidence claim')
        _require(private.get('reference_plan', 'missing') is None and private.get('scoring_thresholds', 'missing') is None, f'{id}: unresolved contracts')
        _require(isinstance(private.get('decisions_pending'), list) and bool(private['decisions_pending']), f'{id}: pending decisions required')
        reason = private.get('rejection_reason', 'missing')
        _require(reason is None or isinstance(reason, str) and bool(reason.strip()) and reason != 'missing', f'{id}: rejection reason')
    _require(list(counts['candidate'].values()) == [10, 6, 4, 6, 4], 'Candidate counts')
    _require(list(counts['reserve'].values()) == [3, 2, 2, 2, 1], 'Reserve counts')
    _require(6 <= sum(counts['pilot'].values()) <= 8, 'Pilot count')
    expected = {f'{prefix}{i:02}' for prefix, count in zip('OBAUI', (10, 6, 4, 6, 4)) for i in range(1, count + 1)}
    _require({task['id'] for task in tasks if task['pool'] == 'candidate'} == expected, 'Original candidate IDs must be retained')
    pairs = catalogue.get('boundary_pairs')
    _require(pairs == [['B01', 'B02'], ['B03', 'B04'], ['B05', 'B06'], ['RB01', 'RB02'], ['P04', 'P05']], 'Boundary pair references')
    pilot_signatures = [json.dumps(task['public'], sort_keys=True) for task in tasks if task['pool'] == 'pilot']
    other_signatures = [json.dumps(task['public'], sort_keys=True) for task in tasks if task['pool'] != 'pilot']
    _require(not set(pilot_signatures) & set(other_signatures), 'Pilot duplicates candidate public fixture')


def load_catalogue(path: Path = DEFAULT_TASKS) -> dict:
    """Read and validate a draft catalogue without simulator/model side effects."""
    catalogue = json.loads(Path(path).read_text(encoding='utf-8'))
    validate_catalogue(catalogue)
    return catalogue
