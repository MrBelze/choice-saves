from datetime import datetime

import pytest
from conftest import PREF, PREFIX, STATE, TEMP, run_game, snapshot

from choicesaves import restore as restore_mod
from choicesaves.backups import create_backup, read_save_dir, scan_backups, verify_backup
from choicesaves.fsutil import read_flat_dir
from choicesaves.restore import GameRunningError, RestoreError, restore


@pytest.fixture
def proc(tmp_path):
    root = tmp_path / "proc"
    root.mkdir()
    return root


def app_dir_snapshot(env):
    """Everything next to the save folder (remotecache.vdf), which restore must not touch."""
    return {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in env.save_dir.parent.iterdir()
        if p != env.save_dir
    }


def play(env):
    """Simulate the game changing the saves after a backup."""
    (env.save_dir / STATE).write_bytes(b'PStestgamePSstate\n{"stats":{"chapter":"9"}}')
    (env.save_dir / PREF).unlink()
    (env.save_dir / (PREFIX + "statenew")).write_bytes(b"PStestgamePSstatenew\n{}")


def test_restore_makes_folder_match_backup(env, proc):
    target = create_backup(env.game, label="target", root=env.root, now=datetime(2026, 1, 1))
    files = verify_backup(target)
    play(env)
    vdf_before = app_dir_snapshot(env)
    temp_mtime = (env.save_dir / TEMP).stat().st_mtime_ns

    result = restore(env.game, target, root=env.root, proc_root=proc)

    now = {p.name: (p.read_bytes(), p.stat().st_mode & 0o777) for p in env.save_dir.iterdir()}
    assert now == files
    assert sorted(result.written) == sorted([STATE, PREF])
    assert result.removed == [PREFIX + "statenew"]
    assert TEMP in result.unchanged
    assert (env.save_dir / TEMP).stat().st_mtime_ns == temp_mtime  # identical file not rewritten
    assert app_dir_snapshot(env) == vdf_before
    assert not any(p.name.startswith(".") for p in env.save_dir.iterdir())


def test_pre_restore_backup_holds_previous_state(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    played = {p.name: p.read_bytes() for p in env.save_dir.iterdir()}
    result = restore(env.game, target, pre_restore=True, root=env.root, proc_root=proc)
    pre = result.pre_restore
    assert pre.kind == "pre-restore"
    assert pre.chapter == "9"
    assert target.describe() in pre.label
    assert {n: d for n, (d, _) in verify_backup(pre).items()} == played
    assert target.id != pre.id
    assert verify_backup(target)  # target untouched


def test_no_pre_restore_by_default(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    result = restore(env.game, target, root=env.root, proc_root=proc)
    assert result.pre_restore is None
    assert [b.id for b in scan_backups(env.game, env.root).backups] == [target.id]


def test_pre_restore_into_an_empty_save_folder(env, proc):
    """Nothing to keep: the restore goes ahead without a pre-restore backup."""
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    files = verify_backup(target)
    for p in env.save_dir.iterdir():
        p.unlink()
    result = restore(env.game, target, pre_restore=True, root=env.root, proc_root=proc)
    assert result.pre_restore is None
    assert sorted(result.written) == sorted(files)
    now = {p.name: (p.read_bytes(), p.stat().st_mode & 0o777) for p in env.save_dir.iterdir()}
    assert now == files
    assert [b.id for b in scan_backups(env.game, env.root).backups] == [target.id]


def test_failure_after_empty_pre_restore_says_so(env, proc, monkeypatch):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    for p in env.save_dir.iterdir():
        p.unlink()
    fail_second_write(monkeypatch)
    with pytest.raises(RestoreError, match="disk full.*had no Test Game saves"):
        restore(env.game, target, pre_restore=True, root=env.root, proc_root=proc)


def test_restore_keeps_backup_modes(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    (env.save_dir / STATE).chmod(0o600)
    restore(env.game, target, root=env.root, proc_root=proc)
    assert (env.save_dir / STATE).stat().st_mode & 0o777 == 0o775


def test_blocked_while_game_runs(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    before = snapshot(env.save_dir)
    run_game(proc, env.exe)
    with pytest.raises(GameRunningError, match="Quit the game"):
        restore(env.game, target, root=env.root, proc_root=proc)
    assert snapshot(env.save_dir) == before
    assert [b.kind for b in scan_backups(env.game, env.root).backups] == ["manual"]


def test_blocked_when_game_starts_during_restore(env, proc, monkeypatch):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    before = snapshot(env.save_dir)
    calls = iter([False, True])
    monkeypatch.setattr(restore_mod, "is_running", lambda exe, root: next(calls))
    with pytest.raises(GameRunningError):
        restore(env.game, target, root=env.root, proc_root=proc)
    assert snapshot(env.save_dir) == before


def test_blocked_when_executable_missing(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    env.exe.unlink()
    with pytest.raises(RestoreError, match="cannot tell whether"):
        restore(env.game, target, root=env.root, proc_root=proc)


def test_damaged_backup_refused(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    (target.files_dir / STATE).write_bytes(b"corrupt")
    play(env)
    before = snapshot(env.save_dir)
    with pytest.raises(RestoreError, match="damaged"):
        restore(env.game, target, root=env.root, proc_root=proc)
    assert snapshot(env.save_dir) == before
    assert len(scan_backups(env.game, env.root).backups) == 1  # no pre-restore taken


def test_other_games_backup_refused(env, proc):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    other = target.__class__(**{**target.__dict__, "game": "othergame"})
    with pytest.raises(RestoreError, match="belongs to"):
        restore(env.game, other, root=env.root, proc_root=proc)


@pytest.mark.parametrize("pre_restore", [False, True])
def test_non_flat_save_dir_refused(env, proc, pre_restore):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    (env.save_dir / (PREFIX + "sub")).mkdir()
    before = snapshot(env.save_dir)
    with pytest.raises(RestoreError, match="nothing restored"):
        restore(env.game, target, pre_restore=pre_restore, root=env.root, proc_root=proc)
    assert snapshot(env.save_dir) == before
    assert len(scan_backups(env.game, env.root).backups) == 1


@pytest.mark.parametrize("pre_restore", [False, True])
def test_shared_folder_restore_leaves_the_other_game_alone(env, proc, shared_game, pre_restore):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    (env.save_dir / shared_game.main_file).write_bytes(b"PSsequelPSstate\n{}")
    (env.save_dir / shared_game.file_name("statenew")).write_bytes(b"PSsequelPSstatenew\n{}")

    def others():
        return {n: f for n, f in snapshot(env.save_dir).items() if not n.startswith(PREFIX)}

    before = others()
    assert len(before) == 3
    result = restore(env.game, target, pre_restore=pre_restore, root=env.root, proc_root=proc)
    assert others() == before  # content, mode and time
    assert result.removed == [PREFIX + "statenew"]
    assert read_save_dir(env.game) == verify_backup(target)
    if pre_restore:
        assert all(name.startswith(PREFIX) for name in result.pre_restore.files)


def whole_folder_backup(env):
    """A backup of every file in the folder, as the app made before v1.4."""
    return create_backup(
        env.game, files=read_flat_dir(env.save_dir), root=env.root, now=datetime(2026, 1, 1)
    )


def test_shared_folder_restore_skips_other_files_in_an_old_backup(env, proc, shared_game):
    target = whole_folder_backup(env)
    assert shared_game.main_file in target.files
    played = b"PSsequelPSstate\n{}"
    (env.save_dir / shared_game.main_file).write_bytes(played)
    play(env)
    result = restore(env.game, target, root=env.root, proc_root=proc)
    assert (env.save_dir / shared_game.main_file).read_bytes() == played
    assert sorted(result.written) == sorted([STATE, PREF])


def test_shared_folder_restore_refuses_a_backup_without_the_games_files(env, proc, shared_game):
    """Restoring it would delete the game's saves and put nothing in their place."""
    others = read_flat_dir(env.save_dir, shared_game.file_prefix)
    target = create_backup(env.game, files=others, root=env.root, now=datetime(2026, 1, 1))
    before = snapshot(env.save_dir)
    with pytest.raises(RestoreError, match="no Test Game save files"):
        restore(env.game, target, root=env.root, proc_root=proc)
    assert snapshot(env.save_dir) == before


def fail_second_write(monkeypatch):
    real_write = restore_mod.atomic_write
    count = {"n": 0}

    def flaky(path, data, mode):
        count["n"] += 1
        if count["n"] == 2:
            raise OSError("disk full")
        real_write(path, data, mode)

    monkeypatch.setattr(restore_mod, "atomic_write", flaky)


def test_failure_names_pre_restore_backup(env, proc, monkeypatch):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    fail_second_write(monkeypatch)
    with pytest.raises(RestoreError, match="disk full") as info:
        restore(env.game, target, pre_restore=True, root=env.root, proc_root=proc)
    pre = [b for b in scan_backups(env.game, env.root).backups if b.kind == "pre-restore"]
    assert len(pre) == 1
    assert pre[0].id in str(info.value)
    verify_backup(pre[0])


def test_failure_without_pre_restore_says_so(env, proc, monkeypatch):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play(env)
    fail_second_write(monkeypatch)
    with pytest.raises(RestoreError, match="disk full.*No pre-restore backup was taken"):
        restore(env.game, target, root=env.root, proc_root=proc)
    assert len(scan_backups(env.game, env.root).backups) == 1
