"""Is the game running? Matched by executable file, never by command-line text.

Each /proc/<pid>/exe is compared with the configured executable by device and
inode. os.stat follows the link to the real file, so this also works for a
process in another mount namespace. If the game was updated while running,
the link reads '<path> (deleted)', which is matched by path instead.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

PROC = Path("/proc")


class GameCheckError(Exception):
    """The running check cannot be done (e.g. the configured executable is missing)."""


def _identity(executable: Path) -> tuple[tuple[int, int], tuple[str, str]]:
    try:
        target = os.stat(executable)
    except OSError as e:
        raise GameCheckError(f"game executable not found: {executable} ({e.strerror})") from e
    return (target.st_dev, target.st_ino), (str(executable), f"{executable} (deleted)")


def _scan(
    proc_root: Path, keys: dict[tuple[int, int], list[Path]], names: dict[str, list[Path]]
) -> dict[Path, list[int]]:
    """The pids of each executable, in one pass over /proc."""
    found: dict[Path, list[int]] = {}
    with os.scandir(proc_root) as entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            link = os.path.join(entry.path, "exe")
            try:
                st = os.stat(link)
                matches = keys.get((st.st_dev, st.st_ino))
            except OSError:
                matches = None  # process gone, kernel thread, or not ours to read
            if matches is None:
                try:
                    matches = names.get(os.readlink(link))
                except OSError:
                    pass
            for executable in matches or ():
                found.setdefault(executable, []).append(int(entry.name))
    return found


def game_pids(executable: Path, proc_root: Path = PROC) -> list[int]:
    executable = Path(executable)
    key, names = _identity(executable)
    found = _scan(proc_root, {key: [executable]}, {name: [executable] for name in names})
    return sorted(found.get(executable, []))


def is_running(executable: Path, proc_root: Path = PROC) -> bool:
    return bool(game_pids(executable, proc_root))


def running_executables(
    executables: Iterable[Path], proc_root: Path = PROC
) -> tuple[set[Path], dict[Path, GameCheckError]]:
    """The executables that run, from one pass over /proc, and the error of each one
    that cannot be checked. Raises OSError when /proc cannot be read."""
    keys: dict[tuple[int, int], list[Path]] = {}
    names: dict[str, list[Path]] = {}
    errors: dict[Path, GameCheckError] = {}
    for executable in dict.fromkeys(map(Path, executables)):
        try:
            key, exe_names = _identity(executable)
        except GameCheckError as e:
            errors[executable] = e
            continue
        keys.setdefault(key, []).append(executable)
        for name in exe_names:
            names.setdefault(name, []).append(executable)
    running = set(_scan(proc_root, keys, names)) if keys else set()
    return running, errors
