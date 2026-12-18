import json
import os
import shutil
from datetime import datetime

import pytest
from conftest import PREFIX, page, snapshot

from choicesaves import backups
from choicesaves.backups import (
    BackupError,
    create_backup,
    delete_backup,
    scan_backups,
    verify_backup,
)
from choicesaves.fsutil import TEMP_PREFIX, atomic_write

NOW = datetime(2026, 11, 28, 16, 15, 0)


def test_backup_is_exact_copy(env):
    before = snapshot(env.save_dir)
    b = create_backup(env.game, label="  first  ", root=env.root, now=NOW)
    assert b.path == env.root / "testgame" / "2026-11-28_161500"
    assert b.label == "first"
    assert b.kind == "manual"
    assert b.chapter == "2"
    assert b.game == "testgame"
    copied = {p.name: (p.read_bytes(), p.stat().st_mode & 0o777) for p in b.files_dir.iterdir()}
    assert copied == {name: (data, 0o775) for name, (data, _, _) in before.items()}
    assert snapshot(env.save_dir) == before  # source untouched, including mtimes
    assert not any(p.name.startswith(".") for p in b.path.parent.iterdir())


def test_backup_metadata_on_disk(env):
    b = create_backup(env.game, root=env.root, now=NOW)
    meta = json.loads((b.path / "backup.json").read_text())
    assert meta["format"] == 1
    assert meta["created"].startswith("2026-11-28T16:15:00")
    assert set(meta["files"]) == {p.name for p in env.save_dir.iterdir()}
    assert meta["files"][PREFIX + "state"]["mode"] == 0o775


def test_name_collision_gets_suffix(env):
    a = create_backup(env.game, root=env.root, now=NOW)
    b = create_backup(env.game, root=env.root, now=NOW)
    c = create_backup(env.game, root=env.root, now=NOW)
    assert [a.id, b.id, c.id] == ["2026-11-28_161500", "2026-11-28_161500_2", "2026-11-28_161500_3"]


def test_scan_newest_first_and_skips_partial(env):
    old = create_backup(env.game, label="old", root=env.root, now=datetime(2026, 1, 1, 10, 0))
    new = create_backup(env.game, label="new", root=env.root, now=datetime(2026, 2, 1, 10, 0))
    gdir = env.root / "testgame"
    (gdir / ".partial-abc").mkdir()
    (gdir / "junk").mkdir()
    scan = scan_backups(env.game, root=env.root)
    assert [b.id for b in scan.backups] == [new.id, old.id]
    assert len(scan.problems) == 1 and "junk" in scan.problems[0]


def test_scan_lists_a_backup_whose_time_has_no_offset(env):
    """A hand-edited backup.json without a UTC offset is read as local time, not a crash."""
    aware = create_backup(env.game, label="aware", root=env.root, now=datetime(2026, 1, 1, 10, 0))
    naive = create_backup(env.game, label="naive", root=env.root, now=datetime(2026, 2, 1, 10, 0))
    meta_path = naive.path / "backup.json"
    meta = json.loads(meta_path.read_text())
    meta["created"] = "2026-02-01T10:00:00"
    meta_path.write_text(json.dumps(meta))
    scan = scan_backups(env.game, root=env.root)
    assert [b.id for b in scan.backups] == [naive.id, aware.id]
    assert scan.problems == []
    assert scan.backups[0].created.tzinfo is not None


def test_scan_without_backups(env):
    assert scan_backups(env.game, root=env.root).backups == []


def test_explicit_files_with_source_and_changes(env):
    files = page(3)
    b = create_backup(
        env.game,
        kind="edited",
        files=files,
        source="2026-11-28_161500",
        changes={"forceful": ["20", "77"]},
        root=env.root,
        now=NOW,
    )
    assert (b.kind, b.source, b.changes, b.chapter) == (
        "edited",
        "2026-11-28_161500",
        {"forceful": ["20", "77"]},
        "3",
    )
    assert verify_backup(b) == files


@pytest.mark.parametrize(
    "damage, message",
    [
        (lambda d: (d / (PREFIX + "state")).write_bytes(b"changed"), "does not match"),
        (lambda d: (d / (PREFIX + "state")).unlink(), "missing file"),
        (lambda d: (d / "extra").write_bytes(b"x"), "unexpected file"),
        (lambda d: (d / (PREFIX + "state")).chmod(0o600), "mode"),
    ],
)
def test_damaged_backup_detected(env, damage, message):
    b = create_backup(env.game, root=env.root, now=NOW)
    damage(b.files_dir)
    with pytest.raises(BackupError, match=message):
        verify_backup(b)


def test_refuses_non_flat_save_dir(env):
    (env.save_dir / (PREFIX + "sub")).mkdir()
    with pytest.raises(BackupError, match="not a regular file"):
        create_backup(env.game, root=env.root, now=NOW)
    assert not (env.root / "testgame").exists() or not list((env.root / "testgame").iterdir())


def test_refuses_symlink_in_save_dir(env):
    os.symlink(env.vdf, env.save_dir / (PREFIX + "link"))
    with pytest.raises(BackupError, match="not a regular file"):
        create_backup(env.game, root=env.root, now=NOW)


def test_shared_folder_backup_holds_only_the_games_own_files(env, shared_game):
    for game in (env.game, shared_game):
        own = {p.name for p in env.save_dir.iterdir() if p.name.startswith(game.file_prefix)}
        assert own
        assert create_backup(game, root=env.root, now=NOW).files.keys() == own


def test_shared_folder_ignores_the_other_games_changes(env, shared_game):
    """What the other game writes, even a folder, makes no auto backup and no difference
    to which backup is live."""
    backup = create_backup(env.game, root=env.root, now=NOW)
    (env.save_dir / shared_game.main_file).write_bytes(b"PSsequelPSstate\n{}")
    (env.save_dir / shared_game.file_name("folder")).mkdir()
    files = backups.read_save_dir(env.game)
    assert backups.matching_backup_ids(files, [backup]) == {backup.id}
    assert not backups.create_auto_backup(env.game, files, root=env.root).created


def test_refuses_folder_without_the_games_files(env, shared_game):
    for p in env.save_dir.glob(PREFIX + "*"):
        p.unlink()
    with pytest.raises(BackupError, match="no files"):
        create_backup(env.game, root=env.root, now=NOW)


def test_refuses_empty_or_missing_save_dir(env):
    for p in env.save_dir.iterdir():
        p.unlink()
    with pytest.raises(BackupError, match="no files"):
        create_backup(env.game, root=env.root, now=NOW)
    env.save_dir.rmdir()
    with pytest.raises(BackupError, match="folder not found"):
        create_backup(env.game, root=env.root, now=NOW)


def test_failed_backup_leaves_no_partial(env, monkeypatch):
    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(backups, "atomic_write", boom)
    with pytest.raises(OSError, match="disk full"):
        create_backup(env.game, root=env.root, now=NOW)
    assert list((env.root / "testgame").iterdir()) == []


def test_match_uses_every_filename_and_hash_but_ignores_mode_and_time(env):
    a = create_backup(env.game, root=env.root, now=NOW)
    b = create_backup(env.game, kind="pre-restore", root=env.root, now=NOW)
    path = env.save_dir / (PREFIX + "preferredBackground")
    path.chmod(0o600)
    os.utime(path, (1, 1))
    files = backups.read_save_dir(env.game)
    assert backups.matching_backup_ids(files, [a, b]) == {a.id, b.id}

    data, mode = files.pop(path.name)
    assert not backups.matching_backup_ids(files, [a])
    assert not backups.matching_backup_ids({**files, "renamed": (data, mode)}, [a])
    files[path.name] = (data, mode)
    assert not backups.matching_backup_ids({**files, "extra": (data, mode)}, [a])
    files[path.name] = (data + b"!", mode)
    assert not backups.matching_backup_ids(files, [a])


def test_auto_backup_is_skipped_when_any_backup_holds_the_files(env):
    manual = create_backup(env.game, root=env.root, now=NOW)
    files = backups.read_save_dir(env.game)
    held = backups.create_auto_backup(env.game, files, root=env.root)
    assert held == backups.AutoBackupResult(backup=manual, created=False, deleted=[])

    result = backups.create_auto_backup(env.game, page(3), root=env.root, now=NOW)
    assert result.created and result.deleted == []
    new = result.backup
    assert (new.kind, new.label, new.chapter) == ("auto", "", "3")
    assert verify_backup(new, env.game) == page(3)
    held = backups.create_auto_backup(env.game, page(3), root=env.root)
    assert held == backups.AutoBackupResult(backup=new, created=False, deleted=[])
    assert [b.id for b in scan_backups(env.game, env.root).backups] == [new.id, manual.id]


def test_auto_backup_keeps_newest_ten_and_never_deletes_other_kinds(env):
    older = [
        create_backup(env.game, kind=kind, files=page(i), root=env.root, now=datetime(2025, 1, i))
        for i, kind in enumerate(("manual", "pre-restore", "edited"), start=1)
    ]
    made = []
    for n in range(11):
        result = backups.create_auto_backup(
            env.game, page(10 + n), root=env.root, now=datetime(2026, 1, 1, 9, n)
        )
        made.append(result.backup.id)
        assert [b.id for b in result.deleted] == ([] if n < 10 else [made[0]])
    assert [b.id for b in scan_backups(env.game, env.root).backups] == made[:0:-1] + [
        b.id for b in reversed(older)
    ]
    assert not (env.root / "testgame" / made[0]).exists()


def test_auto_backup_survives_pruning_when_older_autos_have_later_times(env):
    # A clock that ran ahead left ten auto backups dated after the new one.
    later = [
        backups.create_auto_backup(
            env.game, page(n), root=env.root, now=datetime(2027, 1, 1, 9, n)
        ).backup
        for n in range(10)
    ]
    result = backups.create_auto_backup(env.game, page(99), root=env.root, now=NOW)
    new = result.backup
    assert [b.id for b in result.deleted] == [later[0].id]
    assert new.path.is_dir()
    autos = [b.id for b in scan_backups(env.game, env.root).backups if b.kind == "auto"]
    assert sorted(autos) == sorted([new.id] + [b.id for b in later[1:]])


METADATA_CHANGES = [
    pytest.param(backups.keep_backup, (), {"kind": "manual"}, id="keep"),
    pytest.param(backups.rename_backup, ("  Café / ♥  ",), {"label": "Café / ♥"}, id="rename"),
]


@pytest.mark.parametrize(("change", "args", "expected"), METADATA_CHANGES)
def test_metadata_change_touches_only_its_field(env, change, args, expected):
    b = create_backup(
        env.game,
        kind="auto",
        label="Before the choice",
        source="2026-11-28_161500",
        changes={"forceful": ["20", "77"]},
        root=env.root,
    )
    path = b.path / "backup.json"
    meta = json.loads(path.read_text())
    meta["extra"] = {"notes": ["keep me"]}
    path.write_text(json.dumps(meta))
    path.chmod(0o600)
    copied = snapshot(b.files_dir)
    live = snapshot(env.save_dir)

    changed = change(env.game, b, *args, root=env.root)

    assert changed == backups.load_backup(b.path)
    assert json.loads(path.read_text()) == {**meta, **expected}
    assert path.stat().st_mode & 0o777 == 0o600
    assert snapshot(b.files_dir) == copied
    assert snapshot(env.save_dir) == live
    verify_backup(backups.load_backup(b.path), env.game)


@pytest.mark.parametrize("kind", ["manual", "pre-restore", "edited"])
def test_keep_refuses_non_auto_backup(env, kind):
    b = create_backup(env.game, kind=kind, root=env.root)
    with pytest.raises(BackupError):
        backups.keep_backup(env.game, b, root=env.root)
    assert backups.load_backup(b.path) == b


@pytest.mark.parametrize(("change", "args", "expected"), METADATA_CHANGES)
def test_metadata_change_refuses_stale_selection(env, change, args, expected):
    b = create_backup(env.game, kind="auto", root=env.root)
    backups.rename_backup(env.game, b, "newer", root=env.root)
    with pytest.raises(BackupError, match="has changed"):
        change(env.game, b, *args, root=env.root)
    current = backups.load_backup(b.path)
    assert (current.kind, current.label) == ("auto", "newer")


def test_rename_refuses_symlinked_backup(env, tmp_path):
    b = create_backup(env.game, label="original", root=env.root)
    elsewhere = b.path.rename(tmp_path / "elsewhere")
    b.path.symlink_to(elsewhere)
    with pytest.raises(BackupError):
        backups.rename_backup(env.game, b, "changed", root=env.root)
    assert backups.load_backup(elsewhere).label == "original"


def test_delete(env):
    before = snapshot(env.save_dir)
    b = create_backup(env.game, root=env.root, now=NOW)
    keep = create_backup(env.game, root=env.root, now=NOW)
    delete_backup(env.game, b, root=env.root)
    assert not b.path.exists()
    assert keep.path.exists()
    assert snapshot(env.save_dir) == before


def test_delete_refuses_outside_root(env, tmp_path):
    b = create_backup(env.game, root=env.root, now=NOW)
    elsewhere = backups.load_backup(b.path)
    moved = tmp_path / "elsewhere"
    b.path.rename(moved)
    fake = elsewhere.__class__(**{**elsewhere.__dict__, "path": moved})
    with pytest.raises(BackupError, match="not a backup"):
        delete_backup(env.game, fake, root=env.root)
    assert moved.exists()


def test_delete_refuses_symlinked_backup(env):
    # Auto pruning deletes without asking, so a link must not lead it to another folder.
    target = create_backup(env.game, kind="auto", root=env.root, now=NOW)
    link = target.path.with_name("2026-01-01_000000")
    link.symlink_to(target.path)
    with pytest.raises(BackupError, match="not deleting"):
        delete_backup(env.game, backups.load_backup(link), root=env.root)
    assert link.is_symlink()
    verify_backup(target, env.game)


@pytest.mark.parametrize(
    "change",
    [
        lambda game, b, root: delete_backup(game, b, root=root),
        lambda game, b, root: backups.keep_backup(game, b, root=root),
        lambda game, b, root: backups.rename_backup(game, b, "new", root=root),
    ],
    ids=["delete", "keep", "rename"],
)
def test_change_of_a_removed_backup_says_it_no_longer_exists(env, change):
    b = create_backup(env.game, kind="auto", root=env.root, now=NOW)
    shutil.rmtree(b.path)
    with pytest.raises(BackupError, match="no longer exists"):
        change(env.game, b, env.root)


def test_atomic_write_replaces_and_cleans_up(tmp_path, monkeypatch):
    p = tmp_path / "f"
    p.write_bytes(b"old")
    atomic_write(p, b"new", 0o640)
    assert p.read_bytes() == b"new" and (p.stat().st_mode & 0o777) == 0o640

    def fail(*a):
        raise OSError("replace failed")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match="replace failed"):
        atomic_write(p, b"newer", 0o640)
    assert p.read_bytes() == b"new"
    assert not any(x.name.startswith(TEMP_PREFIX) for x in tmp_path.iterdir())
