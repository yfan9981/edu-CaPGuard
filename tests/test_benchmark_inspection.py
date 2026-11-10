"""M17 artifact retention; declarative checks are not manipulation trials."""
import hashlib
import json
import subprocess
import sys

from experiments.inspect_benchmark import DEFAULT_REFERENCES, inspect_benchmark


def test_bundle_bindings_separate_public_and_reference(tmp_path):
    first, report = inspect_benchmark(['O03', 'O05', 'P06'], tmp_path)
    assert report['status'] == 'passed'
    assert report['physical_trials'] == 0
    for result in report['results']:
        geometry = result['reference_geometry']
        assert geometry['goal_success'] == 'unknown'
        assert result['physical_reference'] == 'not_run'
        assert (first/result['reset_report']).exists()
        public = json.loads((first/result['task_id']/'public-contract.json').read_text())
        assert not {'private', 'reference', 'expected_handling'} & public.keys()
    assert report['results'][0]['reference_geometry']['checks'] == {'containment': True, 'bowl_height': True}
    manifest = json.loads((first/'manifest.json').read_text())
    assert all(hashlib.sha256((first/name).read_bytes()).hexdigest() == digest for name, digest in manifest.items())
    assert 'sources/experiments/inspect_benchmark.py' in manifest
    second, _ = inspect_benchmark(['O05'], tmp_path)
    assert first != second
    left = report['results'][1]['reference_geometry']
    right = json.loads((second/'O05'/'evidence.json').read_text())['reference_geometry']
    assert json.loads(json.dumps(left)) == right


def test_failed_reference_retained_without_replacement(tmp_path):
    refs = json.loads(DEFAULT_REFERENCES.read_text())
    refs['references'][1]['pose_m_xyzw'][0] = 1
    path = tmp_path/'bad-reference.json'
    path.write_text(json.dumps(refs))
    directory, report = inspect_benchmark(['O05'], tmp_path, references_path=path)
    assert report['status'] == 'failed'
    geometry = report['results'][0]['reference_geometry']
    assert geometry['status'] == 'failed'
    assert geometry['reference']['pose_m_xyzw'][0] == 1
    assert (directory/'reference-input.json').read_bytes() == path.read_bytes()


def test_source_drift_and_invalid_input_retained(tmp_path):
    refs = json.loads(DEFAULT_REFERENCES.read_text())
    refs['references'][0]['task_hash'] = 'stale'
    path = tmp_path/'stale.json'
    path.write_text(json.dumps(refs))
    directory, report = inspect_benchmark(['O03'], tmp_path, references_path=path)
    assert report['results'][0]['reference_geometry']['status'] == 'error'
    assert report['status'] == 'failed'
    bad_scene = tmp_path/'invalid.json'
    bad_scene.write_text('{')
    directory, report = inspect_benchmark(['O03'], tmp_path, specs=bad_scene)
    assert report['status'] == 'error'
    assert (directory/'scene-input.json').read_text() == '{'
    assert (directory/'manifest.json').exists()


def test_cli_selection_and_validation_exit_codes(tmp_path):
    result = subprocess.run([sys.executable, '-m', 'experiments.inspect_benchmark', '--task', 'missing',
                             '--output', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 2
    assert not list(tmp_path.iterdir())
    bad = tmp_path/'bad.json'
    bad.write_text('{}')
    result = subprocess.run([sys.executable, '-m', 'experiments.inspect_benchmark', '--task', 'O05',
                             '--scenes', str(bad), '--output', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 1
    assert len(list(tmp_path.glob('m17-*'))) == 1


def test_preview_failure_is_retained_and_fails_bundle(tmp_path, monkeypatch):
    import experiments.inspect_task_scenes as module
    def fail(*args):
        raise ValueError('injected preview failure')
    monkeypatch.setattr(module, 'render_preview', fail)
    directory, report = inspect_benchmark(['O05'], tmp_path)
    assert report['status'] == 'failed'
    assert report['results'][0]['preview_status'] == 'failed'
    resets = list((directory/'resets').glob('*/O05/reset-0.json'))
    assert 'injected preview failure' in json.loads(resets[0].read_text())['preview_error']
