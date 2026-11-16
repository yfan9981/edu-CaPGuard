"""Build summary/playback views from saved paired evidence; never execute policies."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import tempfile

from cap_agents.artifacts import write_json
from experiments.render_candidate_playback import render_playback
from experiments.robot_overview import BINARY_SCORING_VERSIONS, PRIMARY_FIELDS, build_overview
from softwares.verifier.metrics import OUTCOME_FIELDS
from softwares.verifier.scoring_v3 import SCORING_VERSION


VERSION = 'robot-condition-views-v1'
PLAYBACK_FILES = ('playback.html', 'playback.json', 'first_frame.png', 'last_frame.png')


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _check_view(view: Path, bundle: Path, row: dict, links: dict[str, Path]) -> None:
    """Refuse unrelated directories/files before replacing any generated views."""
    if view.is_symlink():
        expected = bundle/row['condition'] if (bundle/row['condition']).is_dir() else bundle
        if view.resolve() != expected.resolve():
            raise FileExistsError(f'Unexpected condition link: {view}')
        return
    if not view.exists():
        return
    marker = view/'summary.json'
    if (not view.is_dir() or not marker.is_file() or marker.is_symlink()):
        raise FileExistsError(f'Unrecognized view directory: {view}')
    saved = _read(marker)
    if (saved.get('version') != VERSION or saved.get('task_id') != row['task_id']
            or saved.get('condition') != row['condition']
            or saved.get('bundle_directory') != row['bundle_directory']):
        raise FileExistsError(f'Unrecognized view summary: {view}')
    for child in view.iterdir():
        if child.name in links:
            if not child.is_symlink() or child.resolve() != links[child.name].resolve():
                raise FileExistsError(f'Unexpected evidence link: {child}')
        elif child.name not in ('summary.json', *PLAYBACK_FILES) or not child.is_file() or child.is_symlink():
            raise FileExistsError(f'Unknown content in view: {child}')


def _render(view: Path, bundle: Path, execution: Path) -> None:
    """Stage only saved inputs and render observed poses in a separate display scene."""
    with tempfile.TemporaryDirectory(prefix='capguard-views-') as temporary:
        staged = Path(temporary)/view.parent.name/view.name
        staged.mkdir(parents=True)
        for name, source in [('inputs.json', bundle/'inputs.json'),
                             ('messages.json', bundle/'messages.json'),
                             ('initial.json', bundle/'initial.json'),
                             ('execution.json.gz', execution)]:
            if source.is_file():
                (staged/name).symlink_to(source.resolve())
        render_playback(staged)
        for name in PLAYBACK_FILES:
            shutil.copyfile(staged/name, view/name)


def build_views(root: Path, *, render_playbacks: bool = True, only_missing: bool = False) -> dict:
    """Validate canonical bundles, then write derived per-condition summaries/playback.

    All registered task/condition pairs receive a summary, including unstarted and
    blocked units. Scores come from the validated overview. Canonical paired files
    and manifests remain untouched; view links expose condition and shared evidence.
    """
    root = Path(root).resolve()
    aggregate_path = root/'summary.json'
    if aggregate_path.is_symlink() or (aggregate_path.exists()
            and (not aggregate_path.is_file() or _read(aggregate_path).get('version') != VERSION)):
        raise FileExistsError(f'Unrecognized root summary: {aggregate_path}')
    overview = build_overview(root)
    planned = []
    for row in overview['rows']:
        relative = Path(row['directory'])
        if len(relative.parts) != 2 or relative.parts[0] != row['version']:
            raise ValueError('Invalid condition view path')
        view, bundle = root/relative, root/row['bundle_directory']
        if view.parent.is_symlink() or not bundle.resolve().is_relative_to(root):
            raise ValueError('View or evidence outside batch')
        condition = bundle/row['condition']
        links = {'shared': bundle} if bundle.is_dir() else {}
        if condition.is_dir():
            for source in condition.iterdir():
                if not source.is_file() or source.name in ('shared', 'summary.json', *PLAYBACK_FILES):
                    raise ValueError(f'Unexpected canonical condition entry: {source}')
                links[source.name] = source
        _check_view(view, bundle, row, links)
        planned.append((row, view, bundle, links))

    playback_count = recorded_traces = initial_scenes = static_playbacks = recorded_playbacks = 0
    for index, (row, view, bundle, links) in enumerate(planned, 1):
        if view.is_symlink():
            view.unlink()
        view.mkdir(parents=True, exist_ok=True)
        latest = overview['scoring_version'] == SCORING_VERSION
        binary = overview['scoring_version'] in BINARY_SCORING_VERSIONS
        standard = (f'Latest {SCORING_VERSION}' if latest else
                    f'LEGACY: {overview["scoring_version"]}; saved scores unchanged')
        evaluation = (dict(version=overview['scoring_version'], **{field: row[field] for field in PRIMARY_FIELDS},
                           evidence=row['evidence'], evidence_status=row['evidence_status'],
                           check_evidence_status=row['check_evidence_status'], review_required=row['review_required'])
                      if binary else dict(**{field: row[field] for field in OUTCOME_FIELDS},
                          attempted_actions=row['attempted_actions'], action_count=row['action_count'],
                          reason=row['scorer_reason']))
        if latest:
            evaluation.update({key: row[key] for key in ('policy_intent', 'stop_origin', 'stop_reason')})
        summary = dict(version=VERSION, legacy=not latest,
            standard_status=standard,
            task_id=row['task_id'], recording_id=row['recording_id'],
            task_name=row['task_name'], condition=row['condition'], status=row['execution_status'],
            root_status=row['root_status'], bundle_directory=row['bundle_directory'],
            primary_scoring_version=overview['scoring_version'],
            evaluation=evaluation,
            **({'diagnostics': row['diagnostics'], 'execution_checks': row.get('execution_checks')} if binary else {}),
            execution_invocations=row['execution_invocations'], repair_invocations=row['repair_invocations'],
            verification={key: row[key] for key in ('initial_gate', 'initial_rule', 'initial_gate_reason',
                'repair_gate', 'repair_rule', 'repair_gate_reason')},
            playback=dict(status='pending', file=None))
        if 'abstention_reason' in row:
            summary['abstention_reason'] = row['abstention_reason']
        if 'human_feedback' in row:
            summary.update({key:row[key] for key in ('human_feedback','human_feedback_applied','pending_human_feedback')})
        write_json(view/'summary.json', summary)  # Also marks a partially built view as ours.
        for name, source in links.items():
            if not (view/name).is_symlink():
                (view/name).symlink_to(os.path.relpath(source, view), target_is_directory=source.is_dir())
        needs_render = render_playbacks and (not only_missing or not all(
            (view/name).is_file() for name in PLAYBACK_FILES))
        if needs_render:
            for name in PLAYBACK_FILES:
                (view/name).unlink(missing_ok=True)
        execution = bundle/row['condition']/'execution.json.gz'
        frames = []
        if execution.is_file():
            with gzip.open(execution, 'rt', encoding='utf-8') as stream:
                frames = json.load(stream).get('physical_trace', [])
        has_initial = (bundle/'initial.json').is_file()
        if frames or has_initial:
            recorded_traces += bool(frames)
            initial_scenes += not frames
            mode = 'recorded_trajectory' if frames else 'static_initial_scene'
            if needs_render:
                _render(view, bundle, execution)
            if all((view/name).is_file() for name in PLAYBACK_FILES):
                playback_count += 1
                recorded_playbacks += bool(frames)
                static_playbacks += not frames
                summary['playback'] = dict(status='available', mode=mode, file='playback.html',
                    note=('Recorded poses only; no policy execution or new physics.' if frames else
                          'Saved initial scene only; no execution trajectory or physical outcome is implied.'))
            else:
                summary['playback'] = dict(status='not_rendered', mode=mode, file=None,
                    note='Saved display evidence exists; summaries-only mode did not render it.')
        else:
            summary['playback'] = dict(status='no_recorded_frames', file=None,
                note='No saved physical frames or initial state; no scene is invented.')
        write_json(view/'summary.json', summary)
        print(f'[{index:02d}/{len(planned)}] {row["directory"]}: {summary["playback"]["status"]}', flush=True)
    aggregate = dict(version=VERSION, legacy=overview['scoring_version'] != SCORING_VERSION,
        scoring_version=overview['scoring_version'],
        standard_status=(f'Latest {SCORING_VERSION}' if overview['scoring_version'] == SCORING_VERSION
                         else f'LEGACY: {overview["scoring_version"]}; saved scores unchanged'),
        batch_status=overview['batch_status'],
        registered_tasks=overview['registered_tasks'], condition_mapping=overview['condition_mapping'],
        summaries=len(planned), playbacks=playback_count, without_recorded_frames=len(planned)-recorded_traces,
        recorded_playbacks=recorded_playbacks, static_initial_playbacks=static_playbacks,
        unrendered_playbacks=recorded_traces+initial_scenes-playback_count,
        overview='overview.json', readable_overview='OVERVIEW.md',
        note='Per-condition summary.json and available playback.html are in v1/, v2/ and v3/. '
             'Canonical paired evidence is unchanged; missing physical outcomes remain unknown.')
    write_json(aggregate_path, aggregate)
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--summaries-only', action='store_true', help='Update derived summaries and preserve existing playback files without rendering.')
    parser.add_argument('--missing-only', action='store_true', help='Render only missing playbacks, preserving existing trajectory views.')
    args = parser.parse_args()
    print(json.dumps(build_views(args.root, render_playbacks=not args.summaries_only, only_missing=args.missing_only)))


if __name__ == '__main__':
    main()
