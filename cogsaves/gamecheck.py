"""Is the game running? Matched by executable file, never by command-line text.

Each /proc/<pid>/exe is compared with the configured executable by device and
inode. os.stat follows the link to the real file, so this also works for a
process in another mount namespace. If the game was updated while running,
the link reads '<path> (deleted)', which is matched by path instead.
"""

from __future__ import annotations

import os
from pathlib import Path

PROC = Path("/proc")


class GameCheckError(Exception):
    """The running check cannot be done (e.g. the configured executable is missing)."""


def game_pids(executable: Path, proc_root: Path = PROC) -> list[int]:
    executable = Path(executable)
    try:
        target = os.stat(executable)
    except OSError as e:
        raise GameCheckError(f"game executable not found: {executable} ({e.strerror})") from e
    key = (target.st_dev, target.st_ino)
    names = {str(executable), f"{executable} (deleted)"}
    pids = []
    with os.scandir(proc_root) as entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            link = os.path.join(entry.path, "exe")
            try:
                st = os.stat(link)
                if (st.st_dev, st.st_ino) == key:
                    pids.append(int(entry.name))
                    continue
            except OSError:
                pass  # process gone, kernel thread, or not ours to read
            try:
                if os.readlink(link) in names:
                    pids.append(int(entry.name))
            except OSError:
                pass
    return sorted(pids)


def is_running(executable: Path, proc_root: Path = PROC) -> bool:
    return bool(game_pids(executable, proc_root))
