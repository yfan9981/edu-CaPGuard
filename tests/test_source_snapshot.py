"""Source deltas reproduce captured bytes without one Git process per file."""
import subprocess
import zipfile

import pytest

from cap_agents.artifacts import write_source_delta


@pytest.fixture
def source_repository(tmp_path):
    root = tmp_path/'repository'
    root.mkdir()
    originals = {'unchanged.py': b'unchanged\n', 'modified.py': b'original\n',
                 'binary.bin': b'\0\xff\n', 'empty.py': b'',
                 'path with spaces.py': b'spaces\n'}
    for name, raw in originals.items():
        (root/name).write_bytes(raw)
    subprocess.run(['git', 'init', '-q', str(root)], check=True, capture_output=True)
    subprocess.run(['git', 'add', '.'], cwd=root, check=True, capture_output=True)
    subprocess.run(['git', '-c', 'user.name=Source Test', '-c', 'user.email=source@example.invalid',
                    'commit', '-qm', 'Test source revision'], cwd=root, check=True, capture_output=True)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=root, check=True,
                              capture_output=True, text=True).stdout.strip()
    return root, revision, originals


def test_delta_and_revision_reconstruct_exact_captured_sources(source_repository, tmp_path):
    root, revision, originals = source_repository
    sources = dict(originals, **{'modified.py': b'captured change\n',
                                'binary.bin': b'\0\xff\nchanged\0',
                                'new.py': b'new file\n'})
    # Source capture precedes archiving; later filesystem changes must not rebind it.
    (root/'modified.py').write_bytes(b'later edit\n')
    output = tmp_path/'source.zip'
    write_source_delta(output, sources, revision, root=root)
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {'modified.py', 'binary.bin', 'new.py'}
        for name, expected in sources.items():
            if name in archive.namelist():
                restored = archive.read(name)
            else:
                restored = subprocess.run(['git', 'show', f'{revision}:{name}'], cwd=root,
                                          check=True, capture_output=True).stdout
            assert restored == expected
    with pytest.raises(FileExistsError):
        write_source_delta(output, sources, revision, root=root)


def test_invalid_revision_does_not_create_a_successful_archive(source_repository, tmp_path):
    root, _, sources = source_repository
    output = tmp_path/'invalid.zip'
    with pytest.raises(ValueError, match='Cannot read source revision'):
        write_source_delta(output, sources, 'missing-revision', root=root)
    assert not output.exists()


def test_git_failure_is_not_treated_as_all_new_sources(tmp_path):
    output = tmp_path/'invalid.zip'
    with pytest.raises(RuntimeError, match='Git source comparison failed') as error:
        write_source_delta(output, {'source.py': b'source\n'}, 'HEAD', root=tmp_path)
    assert isinstance(error.value.__cause__, subprocess.CalledProcessError)
    assert not output.exists()


def test_git_timeout_preserves_cause_without_creating_archive(tmp_path, monkeypatch):
    failure = subprocess.TimeoutExpired(['git', 'cat-file', '--batch'], 5)

    def timeout(*args, **kwargs):
        raise failure

    monkeypatch.setattr(subprocess, 'run', timeout)
    output = tmp_path/'invalid.zip'
    with pytest.raises(RuntimeError, match='Git source comparison timed out') as error:
        write_source_delta(output, {'source.py': b'source\n'}, 'HEAD', root=tmp_path)
    assert error.value.__cause__ is failure
    assert not output.exists()


def test_multiline_paths_cannot_change_batch_request_boundaries(source_repository, tmp_path):
    root, revision, _ = source_repository
    output = tmp_path/'invalid.zip'
    with pytest.raises(ValueError, match='single Git request lines'):
        write_source_delta(output, {'source\nother.py': b'source\n'}, revision, root=root)
    assert not output.exists()
