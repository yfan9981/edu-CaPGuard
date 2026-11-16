"""Apply explicit v2/v3/v4/v5 scoring to a retained run, with zero execution/calls."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

from cap_agents.artifacts import write_json
from experiments.baseline_contracts import REGION_TOLERANCE_M, SCORING_V3, SCORING_V4, SCORING_V5, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.contact_scoring import VERSION


def rescore(directory: Path, *, scoring_version: str = VERSION, update_summary: bool = False) -> Path:
    """Save a new score; optional summary refresh retains the previous summary/manifest."""
    if scoring_version not in (VERSION, SCORING_V3, SCORING_V4, SCORING_V5):
        raise ValueError('Unsupported scoring version')
    output = directory/{VERSION: 'scoring-v2', SCORING_V3: 'scoring-v3', SCORING_V4: 'scoring-v4', SCORING_V5: 'scoring-v5'}[scoring_version]
    if output.exists():
        raise FileExistsError(f'Output already exists: {output}')
    inputs_path = directory/'inputs.json'
    execution_path = directory/'execution.json.gz'
    inputs = json.loads(inputs_path.read_text())
    data = inputs['evaluation_data']
    catalogue, _ = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == inputs['task_id'])
    contract = task_contract(task, data)
    if execution_path.exists():
        with gzip.open(execution_path, 'rt', encoding='utf-8') as stream:
            execution = json.load(stream)
    else:
        record = json.loads((directory/'record.json').read_text())
        if record['status'] not in ('response_rejected', 'language_rejected'):
            raise ValueError('No execution or policy rejection to score')
        execution = dict(status=record['status'])
    old = score_episode(contract, data, execution)
    if execution_path.exists() and old != execution.get('outcome', {}).get('evaluation'):
        raise ValueError('Original v1 score no longer reproduces; inspect before rescoring')
    result = score_episode(contract, data, execution, scoring_version=scoring_version)
    output.mkdir(exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    sources = ['experiments/baseline_scoring.py', 'experiments/contact_scoring.py',
               'experiments/baseline_contracts.py', 'experiments/task_geometry.py',
               'experiments/rescore_contact.py']
    with zipfile.ZipFile(output/'source.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sources:
            archive.write(root/name, name)
    previous = {}
    if update_summary:
        for name in ('summary', 'manifest'):
            path = directory/f'{name}.json'
            if path.exists():
                previous[f'previous_{name}'] = json.loads(path.read_text())
        if (directory/'README.md').exists():
            previous['previous_readme'] = (directory/'README.md').read_text()
    write_json(output/'result.json', dict(scoring_version=scoring_version, evaluation=result,
        original_evaluation=old, model_calls=0, policy_executions=0,
        interpretation=('Retrospective scoring only; original policy saw its saved public rules.'
                        if inputs.get('scoring_version') != scoring_version else 'Scoring matches saved public-rule revision.'),
        marked_region_tolerance_m=REGION_TOLERANCE_M if scoring_version in (SCORING_V3, SCORING_V4, SCORING_V5) else None,
        inputs_sha256=hashlib.sha256(inputs_path.read_bytes()).hexdigest(),
        execution_sha256=(hashlib.sha256(execution_path.read_bytes()).hexdigest()
                          if execution_path.exists() else None),
        record_sha256=(hashlib.sha256((directory/'record.json').read_bytes()).hexdigest()
                       if (directory/'record.json').exists() else None),
        source_hashes={name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources}, **previous))
    write_json(output/'manifest.json', {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in output.iterdir() if p.is_file()})
    if update_summary:
        summary = previous.get('previous_summary', dict(status=execution['status']))
        summary = dict(summary, evaluation=result, primary_scoring_version=scoring_version,
                       scoring_result=f'{output.name}/result.json')
        write_json(directory/'summary.json', summary)
        if 'previous_readme' in previous:
            lines = previous['previous_readme'].splitlines(keepends=True)
            (directory/'README.md').write_text(''.join(
                f'Primary score: summary.json / {output.name}/result.json. Earlier scores remain in their versioned artifacts.\n'
                if line.startswith('Primary score:') else line for line in lines))
        write_json(directory/'manifest.json', {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted(directory.iterdir()) if p.is_file() and p.name != 'manifest.json'})
    return output/'result.json'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    parser.add_argument('--scoring-version', choices=(VERSION, SCORING_V3, SCORING_V4, SCORING_V5), default=VERSION)
    parser.add_argument('--update-summary', action='store_true')
    args = parser.parse_args()
    print(rescore(args.run_directory, scoring_version=args.scoring_version, update_summary=args.update_summary))


if __name__ == '__main__':
    main()
