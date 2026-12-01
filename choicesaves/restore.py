"""Restore: make the real save folder match a backup exactly.

This is the only code that writes to a game's save folder. It writes only
inside that folder, so Steam's remotecache.vdf next to it is never touched.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .backups import Backup, BackupError, create_backup, verify_backup
from .config import GameConfig
from .fsutil import FsError, atomic_write, fsync_dir, read_flat_dir
from .gamecheck import PROC, GameCheckError, is_running


class RestoreError(Exception):
    """The restore was refused or failed."""


class GameRunningError(RestoreError):
    """The game is running, so it could not load a restored save."""


@dataclass(frozen=True)
class RestoreResult:
    backup: Backup
    pre_restore: Backup | None  # None when no pre-restore backup was asked for
    written: list[str]
    removed: list[str]
    unchanged: list[str]


def check_not_running(game: GameConfig, proc_root: Path = PROC) -> None:
    try:
        running = is_running(game.executable, proc_root)
    except GameCheckError as e:
        raise RestoreError(f"cannot tell whether {game.name} is running: {e}") from e
    if running:
        raise GameRunningError(
            f"{game.name} is running. Quit the game first; it cannot reload a save while open."
        )


def restore(
    game: GameConfig,
    backup: Backup,
    *,
    pre_restore: bool = False,
    root: Path | None = None,
    proc_root: Path = PROC,
    now: datetime | None = None,
) -> RestoreResult:
    """Restore `backup`. With pre_restore, back up the current saves first."""
    check_not_running(game, proc_root)
    if backup.game != game.id:
        raise RestoreError(f"backup {backup.id} belongs to '{backup.game}', not '{game.id}'")
    try:
        files = verify_backup(backup)
    except BackupError as e:
        raise RestoreError(str(e)) from e
    if not game.save_dir.is_dir():
        raise RestoreError(f"save folder not found: {game.save_dir}")

    pre: Backup | None = None
    if pre_restore:
        try:
            pre = create_backup(
                game,
                kind="pre-restore",
                label=f"before restoring {backup.describe()}",
                root=root,
                now=now,
            )
            pre_files = verify_backup(pre)
        except (BackupError, OSError) as e:
            raise RestoreError(
                f"could not take the pre-restore backup, nothing restored: {e}"
            ) from e
        keep = f"Your saves from before the restore are in backup {pre.id} ({pre.describe()})."
    else:
        keep = "No pre-restore backup was taken."

    check_not_running(game, proc_root)
    try:
        current = read_flat_dir(game.save_dir)
    except FsError as e:
        raise RestoreError(f"cannot read the save folder, nothing restored: {e}") from e
    written: list[str] = []
    removed: list[str] = []
    unchanged: list[str] = []
    try:
        if pre is not None and current != pre_files:
            raise RestoreError("the save folder changed while the pre-restore backup was taken")
        for name, (data, mode) in files.items():
            if current.get(name) == (data, mode):
                unchanged.append(name)
                continue
            atomic_write(game.save_dir / name, data, mode)
            written.append(name)
        for name in sorted(current.keys() - files.keys()):
            os.unlink(game.save_dir / name)
            removed.append(name)
        fsync_dir(game.save_dir)

        after = read_flat_dir(game.save_dir)
        if after != files:
            wrong = sorted(n for n in after.keys() | files.keys() if after.get(n) != files.get(n))
            raise RestoreError(f"after writing, these files do not match the backup: {wrong}")
    except (RestoreError, FsError, OSError) as e:
        raise RestoreError(f"Restore failed: {e}. {keep}") from e

    return RestoreResult(
        backup=backup, pre_restore=pre, written=written, removed=removed, unchanged=unchanged
    )
