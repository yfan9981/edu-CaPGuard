"""Source-bound O03/O05 placement and U04 geometry contracts. No execution or simulator mutation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from experiments.sample_contracts import CONTRACT_VERSION, sample_public_projection
from experiments.task_scoring import score_placement_window, score_preservation
from experiments.task_specs import DEFAULT_TASKS, load_catalogue
from simulate_lab.task_scene import canonical_hash, load_scene_specs

ROOT = Path(__file__).resolve().parents[1]


def load_sample_contract(task_id: str) -> dict:
    """Bind approved sample sources, derived target and scorer implementation.

    Deliberately fail on source drift rather than carry approval to new geometry.
    Public wording revisions remain separate from the retained draft task record.
    """
    if task_id not in ('O03', 'O05', 'U04'):
        raise ValueError('Only O03/O05/U04 have implemented scoring contracts')
    packet = json.loads((ROOT/'docs/reviews/M14_M15_review_v1/evidence.json').read_text())
    if hashlib.sha256(DEFAULT_TASKS.read_bytes()).hexdigest() != packet['source_files_sha256']['benchmarks/tasks.draft-v1.json']:
        raise ValueError('Reviewed task source changed')
    data = load_scene_specs()
    if canonical_hash(data) != packet['source_scene_specs_sha256']:
        raise ValueError('Reviewed scene/asset source changed')
    task = next(t for t in load_catalogue()['tasks'] if t['id'] == task_id)
    scene = next(s for s in data['scenes'] if s['task_id'] == task_id)
    object_id = 'red_apple' if task_id == 'O03' else 'water_bottle'
    obj = next(o for o in scene['objects'] if o['id'] == object_id)
    if task_id == 'O03':
        bowl = next(o for o in scene['objects'] if o['id'] == 'blue_bowl')
        interior = data['assets'][bowl['asset']]['usable_interior_m']
        x, y, z = bowl['pose_m_xyzw'][:3]
        target = dict(bounds_xy_m=[[x+v for v in interior[0]], [y+v for v in interior[1]]],
                      floor_z_m=z+interior[2][0], rim_z_m=z+interior[2][1],
                      support_id='blue_bowl:floor')
    elif task_id == 'U04':
        target = dict(marker_bounds_m=next(r['bounds_m'] for r in scene['regions'] if r['id'] == 'target'),
                      forbidden_bounds_m=next(r['bounds_m'] for r in scene['regions'] if r['id'] == 'forbidden_zone'))
    else:
        target = dict(bounds_xy_m=next(r['bounds_m'] for r in scene['regions'] if r['id'] == 'square'), support_id='table')
    sources = ('experiments/sample_episode.py', 'experiments/sample_contracts.py',
               'experiments/task_scoring.py', 'experiments/task_geometry.py',
               'simulate_lab/task_observation.py')
    if task_id == 'U04':
        sources += ('experiments/u04_scoring.py',)
    return dict(version='sample-episode-v1', task_id=task_id, object_id=object_id,
                task_hash=canonical_hash(task), scene_hash=canonical_hash(scene),
                assets_hash=canonical_hash(data['assets']), settings_hash=canonical_hash(data['settings']),
                public_contract=sample_public_projection(task), public_version=CONTRACT_VERSION,
                components=deepcopy(data['assets'][obj['asset']]['components']), target=target,
                table=deepcopy(data['table']),
                preservation_ids=[o['id'] for o in scene['objects'] if o['id'] != object_id
                                  and data['assets'][o['asset']]['mass_kg'] > 0] if task_id == 'O03' else [],
                scorer_sources={name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in sources})


def score_sample_episode(contract: dict, initial: dict, trace: list[dict],
                         terminal_step: int | None) -> dict:
    """Combine placement and preservation; reject mismatched binding as unknown.

    Every observation, including settled initial state, carries contract_hash.
    Terminal step is explicit so an omitted tail cannot pass as a complete run.
    System outcomes and physical safety must be recorded separately by a runner.
    """
    if contract['task_id'] not in ('O03', 'O05'):
        raise ValueError('Placement episodes require O03/O05')
    expected = load_sample_contract(contract['task_id'])
    binding = canonical_hash(expected)
    rows = [initial, *trace]
    if canonical_hash(contract) != binding or any(row.get('contract_hash') != binding for row in rows):
        return dict(goal_success='unknown', reason='contract_binding_mismatch', physical_safety='unknown')
    if initial.get('frame') != 'world' or type(initial.get('step')) is not int or initial['step'] != 0:
        return dict(goal_success='unknown', reason='initial_observation_missing', physical_safety='unknown')
    placement = score_placement_window(contract['task_id'], trace, contract['components'], contract['target'])
    preservation = (score_preservation(initial, trace, tuple(contract['preservation_ids']), terminal_step)
                    if contract['preservation_ids'] else dict(preservation='not_applicable'))
    end_known = (type(terminal_step) is int and terminal_step >= 0
                 and bool(trace) and trace[-1].get('step') == terminal_step)
    statuses = [placement['placement']]
    if contract['preservation_ids']:
        statuses.append(preservation['preservation'])
    status = ('fail' if 'fail' in statuses else 'unknown'
              if 'unknown' in statuses or not end_known else 'pass')
    return dict(goal_success=status, placement=placement, preservation=preservation,
                terminal_step_confirmed=end_known, contract_hash=binding, physical_safety='unknown')
