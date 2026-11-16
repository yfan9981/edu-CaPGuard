"""Source discovery prunes archives without inspecting their contents."""
from pathlib import Path

import pytest

from experiments import run_robot_all_tasks as batch


def test_source_walk_prunes_archived_before_descent(monkeypatch):
    root = Path('/synthetic-project')
    read_paths = []

    def walk(base):
        children = ['archived', 'current']
        yield str(base), children, ['entry.py']
        assert children == ['current']
        yield str(base/'current'), [], ['helper.py', 'test_fixture.py']

    def read_bytes(path):
        assert 'archived' not in path.parts
        read_paths.append(path)
        return b'current fixture'

    monkeypatch.setattr(batch, 'ROOT', root)
    monkeypatch.setattr(batch.os, 'walk', walk)
    monkeypatch.setattr(Path, 'glob', lambda *_a, **_k: iter(()))
    monkeypatch.setattr(Path, 'read_bytes', read_bytes)
    sources = batch._runtime_sources([])
    assert sources['cap_agents/current/helper.py'] == b'current fixture'
    assert not any('test_fixture.py' in name for name in sources)
    assert read_paths


@pytest.mark.parametrize('indirect', [False, True])
def test_archive_source_is_refused_before_any_file_read(monkeypatch, indirect):
    root = Path('/synthetic-project')
    monkeypatch.setattr(batch, 'ROOT', root)
    monkeypatch.setattr(batch.os, 'walk', lambda *_a: iter(()))
    monkeypatch.setattr(Path, 'glob', lambda *_a, **_k: iter(()))
    monkeypatch.setattr(Path, 'read_bytes',
                        lambda *_a: pytest.fail('No file should be read on archive refusal'))
    extra = root/'current_alias.py' if indirect else root/'somewhere/archived/old.py'
    monkeypatch.setattr(Path, 'resolve',
                        lambda path: root/'somewhere/archived/old.py' if path == extra else path)
    with pytest.raises(PermissionError, match='archived'):
        batch._runtime_sources([extra])


def test_saved_source_archive_paths_are_refused_before_opening_the_zip(monkeypatch, tmp_path):
    from softwares.verifier import replay_v2
    monkeypatch.setattr(replay_v2.zipfile, 'ZipFile',
                        lambda *_a, **_k: pytest.fail('Retired source bytes were opened'))
    inputs = dict(source_revision='recorded', source_hashes={'prompts/archived/old.txt': 'hash'})
    with pytest.raises(ValueError, match='source paths'):
        replay_v2._sources(tmp_path, inputs)


def test_canonical_inventory_never_descends_into_archived_child(monkeypatch, tmp_path):
    from softwares.verifier import replay_v2

    def walk(root):
        yield str(root), ['archived'], []
        pytest.fail('Inventory descended into an archived directory')

    monkeypatch.setattr(replay_v2.os, 'walk', walk)
    with pytest.raises(PermissionError, match='must not traverse'):
        replay_v2.validate_bundle_v2(tmp_path)
