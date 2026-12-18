"""Backups of a game's save folder.

Layout: <backup root>/<game id>/<YYYY-MM-DD_HHMMSS>[_N]/
    backup.json   metadata and the size, SHA-256 and mode of every file
    remote/       exact copy of the game's files in the save folder

A backup is built in a hidden '.partial-*' folder and renamed into place only
when complete, then read back and verified.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from . import config as config_mod
from .config import GameConfig
from .fsutil import FsError, atomic_write, fsync_dir, read_flat_dir, sha256
from .savefile import read_stat

FORMAT = 1
META = "backup.json"
FILES_DIR = "remote"
PARTIAL_PREFIX = ".partial-"
KINDS = ("manual", "auto", "pre-restore", "edited")
AUTO_KEEP = 10  # newest auto backups kept per game

Files = dict[str, tuple[bytes, int]]


class BackupError(Exception):
    """A backup could not be created, read, verified, updated or deleted."""


@dataclass(frozen=True)
class FileInfo:
    size: int
    sha256: str
    mode: int


@dataclass(frozen=True)
class Backup:
    path: Path
    game: str
    created: datetime
    label: str
    kind: str
    chapter: str | None
    files: dict[str, FileInfo]
    source: str | None = None
    changes: dict[str, list] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.path.name

    @property
    def files_dir(self) -> Path:
        return self.path / FILES_DIR

    @property
    def when(self) -> str:
        return self.created.strftime("%Y-%m-%d %H:%M:%S")

    def describe(self) -> str:
        return f"{self.when} – {self.label}" if self.label else self.when


def game_dir(game: GameConfig, root: Path | None = None) -> Path:
    return (root or config_mod.backup_root()) / game.id


def chapter_of(game: GameConfig, files: Files) -> str | None:
    if not game.chapter_stat:
        return None
    name = game.main_file
    if name not in files:
        return None
    value = read_stat(files[name][0], name, game.chapter_stat)
    return None if value is None else str(value)


def read_save_dir(game: GameConfig) -> Files:
    """The game's own files in its save folder, which another game may share."""
    try:
        return read_flat_dir(game.save_dir, game.file_prefix)
    except FsError as e:
        raise BackupError(f"cannot read the save folder: {e}") from e


def matching_backup_ids(files: Files, backups: Iterable[Backup]) -> set[str]:
    """Compare names and contents with recorded hashes, ignoring permissions and times."""
    hashes = {name: sha256(data) for name, (data, _) in files.items()}
    return {
        b.id
        for b in backups
        if hashes.keys() == b.files.keys()
        and all(hashes[name] == info.sha256 for name, info in b.files.items())
    }


def _write_metadata(path: Path, meta: dict, mode: int) -> None:
    data = json.dumps(meta, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
    atomic_write(path / META, data, mode)


def create_backup(
    game: GameConfig,
    *,
    kind: str = "manual",
    label: str = "",
    files: Files | None = None,
    source: str | None = None,
    changes: dict[str, list] | None = None,
    root: Path | None = None,
    now: datetime | None = None,
) -> Backup:
    """Create and verify a backup of `files`, or of the save folder when files is None."""
    if kind not in KINDS:
        raise BackupError(f"unknown backup kind '{kind}'")
    if files is None:
        files = read_save_dir(game)
    if not files:
        raise BackupError("there are no files to back up")
    now = (now or datetime.now()).astimezone()
    gdir = game_dir(game, root)
    gdir.mkdir(parents=True, exist_ok=True)

    meta = {
        "format": FORMAT,
        "game": game.id,
        "created": now.isoformat(timespec="seconds"),
        "label": label.strip(),
        "kind": kind,
        "chapter": chapter_of(game, files),
        "source": source,
        "changes": changes or {},
        "files": {
            name: {"size": len(data), "sha256": sha256(data), "mode": mode}
            for name, (data, mode) in sorted(files.items())
        },
    }

    tmp = Path(tempfile.mkdtemp(dir=gdir, prefix=PARTIAL_PREFIX))
    try:
        (tmp / FILES_DIR).mkdir()
        for name, (data, mode) in files.items():
            atomic_write(tmp / FILES_DIR / name, data, mode)
        _write_metadata(tmp, meta, 0o644)
        final = _free_name(gdir, now)
        os.rename(tmp, final)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    fsync_dir(gdir)

    backup = load_backup(final)
    stored = verify_backup(backup)
    if stored != files:
        raise BackupError(f"{final}: stored files differ from the source")
    return backup


def _free_name(gdir: Path, now: datetime) -> Path:
    base = now.strftime("%Y-%m-%d_%H%M%S")
    candidate = gdir / base
    n = 2
    while candidate.exists():
        candidate = gdir / f"{base}_{n}"
        n += 1
    return candidate


def load_backup(path: Path) -> Backup:
    backup, _ = _read_metadata(path)
    return backup


def _read_metadata(path: Path) -> tuple[Backup, dict]:
    path = Path(path)
    try:
        meta = json.loads((path / META).read_text(encoding="utf-8"))
        if meta.get("format") != FORMAT:
            raise BackupError(f"{path}: unsupported backup format {meta.get('format')!r}")
        if meta["kind"] not in KINDS:
            raise BackupError(f"{path}: unknown backup kind {meta['kind']!r}")
        files = {
            name: FileInfo(size=int(f["size"]), sha256=str(f["sha256"]), mode=int(f["mode"]))
            for name, f in meta["files"].items()
        }
        created = datetime.fromisoformat(meta["created"])
        if created.tzinfo is None:
            # A time without an offset (e.g. a hand edit) is local time. Sorting it
            # next to the app's own times would raise if it stayed naive.
            created = created.astimezone()
        backup = Backup(
            path=path,
            game=str(meta["game"]),
            created=created,
            label=str(meta["label"]),
            kind=meta["kind"],
            chapter=meta["chapter"],
            files=files,
            source=meta.get("source"),
            changes=dict(meta.get("changes") or {}),
        )
        return backup, meta
    except BackupError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise BackupError(f"{path}: cannot read {META}: {e}") from e


def verify_backup(backup: Backup, game: GameConfig | None = None) -> Files:
    """Read the backup's files and check them against its metadata. Returns the files.

    Given `game`, also check that the backup is one of that game's, and return only the
    game's own files: before v1.4, a backup copied the whole save folder."""
    if game is not None and backup.game != game.id:
        raise BackupError(f"backup {backup.id} belongs to '{backup.game}', not '{game.id}'")
    try:
        files = read_flat_dir(backup.files_dir)
    except FsError as e:
        raise BackupError(f"backup {backup.id}: {e}") from e
    problems = []
    for name in sorted(backup.files.keys() - files.keys()):
        problems.append(f"missing file {name}")
    for name in sorted(files.keys() - backup.files.keys()):
        problems.append(f"unexpected file {name}")
    for name in sorted(backup.files.keys() & files.keys()):
        info, (data, mode) = backup.files[name], files[name]
        if len(data) != info.size or sha256(data) != info.sha256:
            problems.append(f"{name} does not match its recorded hash")
        elif mode != info.mode:
            problems.append(f"{name} mode {mode:o} differs from recorded {info.mode:o}")
    if problems:
        raise BackupError(f"backup {backup.id} is damaged: " + "; ".join(problems))
    if game is not None:
        files = {name: file for name, file in files.items() if game.owns(name)}
    return files


@dataclass(frozen=True)
class Scan:
    backups: list[Backup]
    problems: list[str]


def scan_backups(game: GameConfig, root: Path | None = None) -> Scan:
    """All backups of a game, newest first, plus folders that could not be read."""
    gdir = game_dir(game, root)
    backups: list[Backup] = []
    problems: list[str] = []
    if gdir.is_dir():
        for entry in sorted(gdir.iterdir()):
            if entry.name.startswith(".") or not entry.is_dir():
                continue
            try:
                b = load_backup(entry)
            except BackupError as e:
                problems.append(str(e))
                continue
            if b.game != game.id:
                problems.append(f"{entry}: belongs to game '{b.game}'")
                continue
            backups.append(b)
    backups.sort(key=lambda b: (b.created, b.id), reverse=True)
    return Scan(backups=backups, problems=problems)


def rename_backup(game: GameConfig, backup: Backup, label: str, root: Path | None = None) -> Backup:
    """Change only the label, keeping even metadata fields we don't interpret. Returns
    the backup as it is now on disk."""
    return _update_metadata(game, backup, root, label=label.strip())


def keep_backup(game: GameConfig, backup: Backup, root: Path | None = None) -> Backup:
    """Make an auto backup manual so it no longer counts toward the auto limit. Returns
    the backup as it is now on disk."""
    if backup.kind != "auto":
        raise BackupError("Only auto backups can be kept.")
    return _update_metadata(game, backup, root, kind="manual")


def _own_folder(game: GameConfig, backup: Backup, root: Path | None, action: str) -> Path:
    """The backup's folder, checked to be directly in the game's backup folder and not
    reached through a link, before `action` changes or removes it."""
    path = backup.path
    metadata = path / META
    if not path.exists() and not path.is_symlink():
        # For example, pruned by an auto backup while a dialog was open.
        raise BackupError(f"backup {backup.id} no longer exists; not {action}")
    if (
        backup.game != game.id
        or path.name.startswith(".")
        or path.is_symlink()
        or metadata.is_symlink()
        or not metadata.is_file()
        or path.parent.resolve() != game_dir(game, root).resolve()
    ):
        raise BackupError(f"{path} is not a backup of {game.name}; not {action}")
    return path


def _update_metadata(game: GameConfig, backup: Backup, root: Path | None, **changes: str) -> Backup:
    path = _own_folder(game, backup, root, "updating")
    metadata = path / META
    current, meta = _read_metadata(path)
    if current != backup:
        raise BackupError(f"Backup {backup.id} has changed. Check the backup and try again.")
    meta.update(changes)
    _write_metadata(path, meta, stat.S_IMODE(metadata.stat().st_mode))
    return replace(current, **changes)


class PruneError(BackupError):
    """An auto backup was made, but an older one could not be deleted."""

    def __init__(self, backup: Backup, error: Exception):
        super().__init__(f"could not delete an older auto backup: {error}")
        self.backup = backup


@dataclass(frozen=True)
class AutoBackupResult:
    backup: Backup  # The new auto backup or the newest existing match.
    created: bool
    deleted: list[Backup]


def create_auto_backup(
    game: GameConfig,
    files: Files,
    *,
    keep: int = AUTO_KEEP,
    root: Path | None = None,
    now: datetime | None = None,
) -> AutoBackupResult:
    """Back up `files` as an auto backup unless a backup already holds them, then delete
    the oldest auto backups so that `keep` are left. The new backup and other kinds
    are never deleted, even when a clock change gave older auto backups later times."""
    backups = scan_backups(game, root).backups
    matches = matching_backup_ids(files, backups)
    if matches:
        held = next(b for b in backups if b.id in matches)
        return AutoBackupResult(held, created=False, deleted=[])
    new = create_backup(game, kind="auto", files=files, root=root, now=now)
    others = [b for b in scan_backups(game, root).backups if b.kind == "auto" and b.id != new.id]
    old = others[max(keep - 1, 0) :]
    try:
        for b in old:
            delete_backup(game, b, root)
    except (BackupError, OSError) as e:
        raise PruneError(new, e) from e
    return AutoBackupResult(new, created=True, deleted=old)


def delete_backup(game: GameConfig, backup: Backup, root: Path | None = None) -> None:
    path = _own_folder(game, backup, root, "deleting")
    shutil.rmtree(path)
    if path.exists():
        raise BackupError(f"{path} still exists after deleting")
    fsync_dir(path.parent)
