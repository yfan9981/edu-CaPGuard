"""Approved experiment membership and recording labels, separate from task semantics."""
import json
from pathlib import Path

from experiments.task_specs import load_catalogue

DEFAULT_GROUP = Path(__file__).resolve().parents[1]/'benchmarks/experiment_group.v1.json'


def load_experiment_group(path: Path = DEFAULT_GROUP) -> dict:
    """Load thirty approved identities; this does not approve physical readiness."""
    group = json.loads(path.read_text())
    if (not isinstance(group, dict) or group.get('version') != 'capguard-experiment-group-v1'
            or group.get('status') != 'membership_approved_setup_pending'):
        raise ValueError('Unsupported experiment-group version/status')
    tasks = group.get('tasks')
    if not isinstance(tasks, list) or len(tasks) != 30:
        raise ValueError('Expected exactly 30 experiment-group members')
    known = {t['id'] for t in load_catalogue()['tasks'] if t['pool'] != 'pilot'}
    ids, names = set(), set()
    counts = dict.fromkeys(('ordinary', 'boundary', 'ambiguous', 'unsafe', 'infeasible'), 0)
    for index, task in enumerate(tasks, 1):
        if not isinstance(task, dict) or set(task) != {'recording_id', 'task_id', 'task_name', 'category'}:
            raise ValueError('Invalid experiment-group member fields')
        task_id, name, category = task['task_id'], task['task_name'], task['category']
        if (not isinstance(task_id, str) or task_id not in known or task_id in ids
                or task['recording_id'] != f'{index:03d}-{task_id}'):
            raise ValueError('Unknown, duplicate or out-of-order experiment-group identity')
        if (not isinstance(name, str) or not name or name in names
                or any(not part.isalpha() or not part.islower() for part in name.split('-'))):
            raise ValueError('Invalid or duplicate task_name')
        if not isinstance(category, str) or category not in counts:
            raise ValueError('Invalid experiment-group category')
        ids.add(task_id)
        names.add(name)
        counts[category] += 1
    expected = dict(ordinary=10, boundary=6, ambiguous=4, unsafe=6, infeasible=4)
    if counts != expected or group.get('category_counts') != expected:
        raise ValueError('Experiment-group category counts must be 10/6/4/6/4')
    return group


def find_group_task(group: dict, identifier: str) -> dict | None:
    """Resolve an exact recording ID or original ID; reserves return None."""
    return next((task for task in group['tasks']
                 if identifier in (task['task_id'], task['recording_id'])), None)
