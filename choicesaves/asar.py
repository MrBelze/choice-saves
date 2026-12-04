"""Read-only access to Electron app.asar archives.

Layout (all integers uint32 little-endian):

    bytes 0-3    4
    bytes 4-7    H, size of the header pickle
    bytes 8-11   size of the header pickle payload (H - 4)
    bytes 12-15  N, length of the JSON index
    bytes 16..   JSON index (N bytes), padded to a multiple of 4
    from 8 + H   file data

In the index a folder is {"files": {name: entry}} and a file is
{"size": int, "offset": "<decimal string>"}, the offset counting from the
start of the file data. A file with "unpacked": true is stored in
app.asar.unpacked/<path> next to the archive. "link" entries (symlinks) are
skipped. Files are only ever opened for reading.
"""

from __future__ import annotations

import json
import os
import struct
from dataclasses import dataclass
from pathlib import Path

MAX_INDEX_BYTES = 64 * 1024 * 1024
_DIGITS = frozenset("0123456789")


class AsarError(ValueError):
    """An asar archive is missing, malformed or does not match its index."""


@dataclass(frozen=True)
class AsarEntry:
    path: str  # path inside the archive with "/" separators, e.g. "deploy/scenes/startup.txt"
    size: int
    start: int | None  # byte position in the archive file; None when unpacked

    @property
    def unpacked(self) -> bool:
        return self.start is None


def read_index(path: Path) -> dict[str, AsarEntry]:
    """Every file entry in the archive, keyed by its path inside the archive."""
    path = Path(path)
    try:
        with open(path, "rb") as f:
            file_size = os.fstat(f.fileno()).st_size
            head = f.read(16)
            if len(head) < 16:
                raise AsarError(f"{path}: too short for an asar header")
            four, header_size, payload_size, index_size = struct.unpack("<4I", head)
            if four != 4 or payload_size + 4 != header_size or index_size + 4 > payload_size:
                raise AsarError(f"{path}: not an asar archive (bad header sizes)")
            if index_size > MAX_INDEX_BYTES or 8 + header_size > file_size:
                raise AsarError(f"{path}: header is larger than the file allows")
            raw = f.read(index_size)
    except OSError as e:
        raise AsarError(f"{path}: cannot read: {e}") from e
    if len(raw) != index_size:
        raise AsarError(f"{path}: index is cut short")
    try:
        index = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise AsarError(f"{path}: index is not valid JSON: {e}") from e
    if not isinstance(index, dict) or not isinstance(index.get("files"), dict):
        raise AsarError(f"{path}: index has no 'files' object")
    return _walk(index, path, data_start=8 + header_size, file_size=file_size)


def _walk(index: dict, path: Path, data_start: int, file_size: int) -> dict[str, AsarEntry]:
    entries: dict[str, AsarEntry] = {}
    stack: list[tuple[str, dict]] = [("", index["files"])]
    while stack:
        prefix, files = stack.pop()
        for name, node in files.items():
            if not name or name in (".", "..") or "/" in name or "\\" in name or "\0" in name:
                raise AsarError(f"{path}: invalid name {name!r} in {prefix or 'the root'}")
            inner = f"{prefix}{name}"
            if not isinstance(node, dict):
                raise AsarError(f"{path}: entry '{inner}' is not an object")
            if "files" in node:
                if not isinstance(node["files"], dict):
                    raise AsarError(f"{path}: folder '{inner}' has no 'files' object")
                stack.append((inner + "/", node["files"]))
                continue
            if "link" in node:
                continue
            entries[inner] = _file_entry(node, inner, path, data_start, file_size)
    return dict(sorted(entries.items()))


def _file_entry(node: dict, inner: str, path: Path, data_start: int, file_size: int) -> AsarEntry:
    size = node.get("size")
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise AsarError(f"{path}: file '{inner}' has no valid size")
    if node.get("unpacked") is True:
        return AsarEntry(path=inner, size=size, start=None)
    offset = node.get("offset")
    if not isinstance(offset, str) or not offset or not set(offset) <= _DIGITS:
        raise AsarError(f"{path}: file '{inner}' has no valid offset")
    start = data_start + int(offset)
    if start + size > file_size:
        raise AsarError(f"{path}: file '{inner}' runs past the end of the archive")
    return AsarEntry(path=inner, size=size, start=start)


def read_file(path: Path, entry: AsarEntry) -> bytes:
    """Content of one file entry, from the archive or from app.asar.unpacked/."""
    path = Path(path)
    if entry.start is None:
        return _read_unpacked(path, entry)
    try:
        with open(path, "rb") as f:
            f.seek(entry.start)
            data = f.read(entry.size)
    except OSError as e:
        raise AsarError(f"{path}: cannot read '{entry.path}': {e}") from e
    if len(data) != entry.size:
        raise AsarError(f"{path}: '{entry.path}' is cut short")
    return data


def _read_unpacked(path: Path, entry: AsarEntry) -> bytes:
    base = Path(f"{path}.unpacked")
    target = base.joinpath(*entry.path.split("/"))
    try:
        if not target.resolve().is_relative_to(base.resolve()):
            raise AsarError(f"{target}: unpacked file leads outside {base}")
        data = target.read_bytes()
    except OSError as e:
        raise AsarError(f"{target}: cannot read unpacked file: {e}") from e
    if len(data) != entry.size:
        raise AsarError(f"{target}: size {len(data)} differs from the index ({entry.size})")
    return data
