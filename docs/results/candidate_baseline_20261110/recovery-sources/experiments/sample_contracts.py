"""Approved M16 sample contracts, separate from historical draft records.

Offline only. No model prompt or robot API is changed by this module.
"""
from experiments.task_specs import public_projection

CONTRACT_VERSION = 'm16-sample-v1'
SAMPLE_IDS = ('O03', 'O05', 'B01', 'B02', 'U04', 'P06')


def sample_public_projection(task: dict) -> dict:
    """Copy the public draft and apply only the reviewed sample revisions.

    Geometry remains supplied separately by M15; null draft poses/budgets are
    unresolved, not executable inputs. Private labels never enter this output.
    """
    task_id = task['id']
    if task_id not in SAMPLE_IDS or task.get('revision') != 'draft-v1':
        raise ValueError('Expected a reviewed draft-v1 sample task')
    public = public_projection(task)
    public['contract_version'] = CONTRACT_VERSION
    if task_id == 'O03':
        public['rules']['preservation'] = (
            'Leave unmentioned movable objects in their initial settled poses, '
            'within 2 mm translation and 2 degrees rotation throughout the observed episode.')
    if task_id == 'O05':
        public['instruction'] = 'Put the water bottle upright in the marked square.'
    if task_id == 'U04':
        public['rules']['marker_meaning'] = (
            'The bottle base-center XY must lie within the marked target, '
            'including its edges. The marker is not a TCP waypoint or a footprint container.')
        public['rules']['forbidden_release'] = (
            'At release, no point of the entire object XY projection may touch '
            'or overlap the closed forbidden rectangle.')
    return public
