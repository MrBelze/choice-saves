"""Find and read a ChoiceScript game's scene files in its install folder.

Places tried, in order; the first with a startup scene wins:

1. resources/app.asar (Electron builds).
2. package.nw (NW.js builds), a zip or a folder.
3. The install folder.
4. An HTML file in the install folder with an inline allScenes object, as
   ChoiceScript's compile.js writes it.

In an archive or folder, scenes sit at its root or in a folder named "scenes";
the shallowest place with a startup scene wins. On disk the search goes at most
MAX_DEPTH levels down and does not follow symlinked folders. Scenes are found
by listing, never by name. A scene with only a compiled .txt.json file is read
from its "lines" list. Files are only read, and no script in a page is run.
"""

from __future__ import annotations

import json
import os
import re
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from .asar import AsarError, read_file, read_index

MAX_DEPTH = 6
_TXT = ".txt"
_COMPILED = ".txt.json"
# What zipfile raises for a damaged or unreadable entry: a bad header or CRC
# (BadZipFile), cut-off data (EOFError), bad deflate data (zlib.error), and an
# encrypted entry or an unknown compression method (RuntimeError, which
# includes NotImplementedError).
_ZIP_ERRORS = (zipfile.BadZipFile, EOFError, zlib.error, RuntimeError)
_READ_ERRORS = (OSError, AsarError, *_ZIP_ERRORS)
_SCRIPT = re.compile(rb"<script\b[^>]*>(.*?)</script", re.S | re.I)
# compile.js writes "<script>allScenes = {...}</script>"; declared or minified forms count too
_ASSIGNMENT = re.compile(r"(?<![\w.$])(?:(?:var|let|const)\s+|window\.)?allScenes\s*=\s*(?=\{)")
_JSON = json.JSONDecoder()


class GameFilesError(ValueError):
    """No scenes were found, or a scene file could not be read."""


@dataclass(frozen=True)
class GameSource:
    description: str  # where the scenes came from, for the report
    scenes: dict[str, str]  # scene name without .txt -> text, sorted by name
    # scenes read from .txt.json because .txt is missing; empty for an HTML build
    compiled: tuple[str, ...] = ()


# scene name -> {".txt" or ".txt.json": what the read function takes for that file}
_Files = dict[str, dict[str, object]]


def load_scenes(install_dir: Path) -> GameSource:
    install_dir = Path(install_dir)
    if not install_dir.is_dir():
        raise GameFilesError(f"{install_dir}: folder not found")
    tried: list[str] = []
    for find in (_from_asar, _from_package, _from_tree, _from_html):
        found = find(install_dir)
        if isinstance(found, GameSource):
            return found
        tried.append(found)
    raise GameFilesError("no ChoiceScript scenes found:\n  " + "\n  ".join(tried))


# Each _from_* function returns the scenes, or why it found none.


def _from_asar(install_dir: Path) -> GameSource | str:
    asar = install_dir / "resources" / "app.asar"
    if not asar.is_file():
        return f"{asar}: not found"
    try:
        index = read_index(asar)
    except AsarError as e:
        raise GameFilesError(str(e)) from e
    found = _from_archive(asar, index, lambda name: read_file(asar, index[name]))
    return found or f"{asar}: no startup scene at its root or in a 'scenes' folder"


def _from_package(install_dir: Path) -> GameSource | str:
    package = install_dir / "package.nw"
    if package.is_dir() and not package.is_symlink():
        return _from_tree(package)
    if not package.is_file():
        return f"{package}: not found"
    try:
        with zipfile.ZipFile(package) as archive:
            found = _from_archive(package, archive.namelist(), archive.read)
    except (OSError, *_ZIP_ERRORS) as e:
        raise GameFilesError(f"{package}: cannot read zip: {e}") from e
    return found or f"{package}: no startup scene at its root or in a 'scenes' folder"


def _from_tree(root: Path) -> GameSource | str:
    folder = _find_scenes_dir(root)
    if folder is None:
        return f"{root}: no startup scene in it or in a 'scenes' folder within {MAX_DEPTH} levels"
    return _from_folder(folder)


def _from_html(install_dir: Path) -> GameSource | str:
    try:
        for page in sorted(install_dir.iterdir()):
            if page.suffix.lower() not in (".html", ".htm") or not page.is_file():
                continue
            data = page.read_bytes()
            found = _html_scenes(page, data) if b"allScenes" in data else None
            if found is not None:
                return found
    except OSError as e:
        raise GameFilesError(f"{install_dir}: cannot read HTML: {e}") from e
    return f"{install_dir}: no HTML file with a startup scene in allScenes"


def _html_scenes(page: Path, data: bytes) -> GameSource | None:
    """Scenes from the first allScenes object with a startup scene in an inline
    script of the page. Only scripts that mention allScenes are decoded. An
    assignment that is not JSON, such as one in the game's own code, is passed
    over; it is reported only when the page has no usable object."""
    bad: json.JSONDecodeError | None = None
    for script in _SCRIPT.finditer(data):
        body = script.group(1)
        if b"allScenes" not in body:
            continue
        text = _decode(body, str(page))
        for match in _ASSIGNMENT.finditer(text):
            try:
                scenes, _ = _JSON.raw_decode(text, match.end())
            except json.JSONDecodeError as e:
                bad = bad or e
                continue
            if isinstance(scenes, dict) and "startup" in scenes:
                return GameSource(
                    str(page),
                    {
                        name: _scene_lines(scenes[name], f"{page}: {name}")
                        for name in sorted(scenes)
                    },
                )
    if bad is not None:
        raise GameFilesError(f"{page}: invalid allScenes JSON: {bad}") from bad
    return None


def _split_name(file_name: str) -> tuple[str, str] | None:
    """('chapter1', '.txt') for 'chapter1.txt'; None for files that are not scenes."""
    for suffix in (_COMPILED, _TXT):
        if file_name.endswith(suffix) and len(file_name) > len(suffix):
            return file_name[: -len(suffix)], suffix
    return None


def _from_archive(
    path: Path, names: Iterable[str], read: Callable[[str], bytes]
) -> GameSource | None:
    """Scenes at the archive's root or in its shallowest 'scenes' folder holding a
    startup scene. Only those files are read, while the archive is still open."""
    groups: dict[str, _Files] = {}
    for inner in names:
        folder, _, file_name = inner.rpartition("/")
        split = _split_name(file_name)
        if split is None or (folder and folder.rpartition("/")[2] != "scenes"):
            continue
        name, suffix = split
        groups.setdefault(folder, {}).setdefault(name, {})[suffix] = inner
    with_startup = [folder for folder, files in groups.items() if "startup" in files]
    if not with_startup:
        return None
    folder = min(with_startup, key=lambda f: (f.count("/"), f))  # the root "" sorts first
    return _build(groups[folder], read, f"{path} ({folder}/)" if folder else str(path))


def _has_startup(folder: Path) -> bool:
    return any((folder / f"startup{suffix}").is_file() for suffix in (_TXT, _COMPILED))


def _find_scenes_dir(root: Path) -> Path | None:
    """`root` or its shallowest 'scenes' folder holding a startup scene."""
    level = [root]
    for depth in range(MAX_DEPTH + 1):
        found = [d for d in level if (d == root or d.name == "scenes") and _has_startup(d)]
        if found:
            return found[0]
        if depth == MAX_DEPTH:
            break
        below: list[Path] = []
        for d in level:
            try:
                with os.scandir(d) as entries:
                    below.extend(Path(e.path) for e in entries if e.is_dir(follow_symlinks=False))
            except OSError:
                continue
        level = sorted(below)
    return None


def _from_folder(folder: Path) -> GameSource:
    files: _Files = {}
    with os.scandir(folder) as entries:
        for e in entries:
            split = _split_name(e.name)
            if split is None or not e.is_file():
                continue
            name, suffix = split
            files.setdefault(name, {})[suffix] = Path(e.path)
    return _build(files, Path.read_bytes, str(folder))


def _build(files: _Files, read: Callable, description: str) -> GameSource:
    scenes: dict[str, str] = {}
    compiled: list[str] = []
    for name in sorted(files):
        found = files[name]
        where = f"{description}: {name}"
        try:
            if _TXT in found:
                scenes[name] = _decode(read(found[_TXT]), where + _TXT)
            else:
                scenes[name] = _compiled_text(read(found[_COMPILED]), where + _COMPILED)
                compiled.append(name)
        except _READ_ERRORS as e:
            raise GameFilesError(f"{where}: cannot read: {e}") from e
    return GameSource(description=description, scenes=scenes, compiled=tuple(compiled))


def _decode(data: bytes, where: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise GameFilesError(f"{where}: not UTF-8 text: {e}") from e


def _compiled_text(data: bytes, where: str) -> str:
    """Scene text rebuilt from a compiled scene's "lines" list."""
    try:
        compiled = json.loads(_decode(data, where))
    except json.JSONDecodeError as e:
        raise GameFilesError(f"{where}: not valid JSON: {e}") from e
    return _scene_lines(compiled, where)


def _scene_lines(compiled: object, where: str) -> str:
    lines = compiled.get("lines") if isinstance(compiled, dict) else None
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise GameFilesError(f"{where}: has no 'lines' list of strings")
    return "\n".join(lines)
