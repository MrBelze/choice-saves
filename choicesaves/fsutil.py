"""Small file helpers: atomic writes with read-back, hashing, flat folder reads."""

from __future__ import annotations

import hashlib
import os
import stat
import tempfile
from pathlib import Path

TEMP_PREFIX = ".choicesaves-"


class FsError(OSError):
    """A file operation did not produce the expected result."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path: Path, data: bytes, mode: int) -> None:
    """Write data to path via a temp file in the same folder, then read it back.

    Readers see either the old file or the complete new one, never a partial write.
    """
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=TEMP_PREFIX, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    fsync_dir(path.parent)
    if path.read_bytes() != data:
        raise FsError(f"{path}: content read back differs from what was written")
    if stat.S_IMODE(path.stat().st_mode) != mode:
        raise FsError(f"{path}: mode read back differs from what was set")


def read_flat_dir(path: Path, prefix: str = "") -> dict[str, tuple[bytes, int]]:
    """Read every file in a folder whose name starts with `prefix`.

    Returns {name: (content, permission bits)}. A subfolder, symlink or other entry
    with the prefix raises, so callers never silently skip or follow something
    unexpected. Entries without the prefix are another program's and are ignored.
    """
    path = Path(path)
    if not path.is_dir():
        raise FsError(f"{path}: folder not found")
    files: dict[str, tuple[bytes, int]] = {}
    with os.scandir(path) as entries:
        for entry in entries:
            if not entry.name.startswith(prefix):
                continue
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                raise FsError(
                    f"{path}: '{entry.name}' is not a regular file; "
                    "only folders of plain files are supported"
                )
            with open(entry.path, "rb") as f:
                mode = stat.S_IMODE(os.fstat(f.fileno()).st_mode)
                data = f.read()
            files[entry.name] = (data, mode)
    return dict(sorted(files.items()))
