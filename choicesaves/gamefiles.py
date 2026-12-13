"""Find and read a ChoiceScript game's scene files in its install folder.

Places tried, in order; the first with a startup scene wins:

1. resources/app.asar (Electron builds): every entry in a folder named
   "scenes", e.g. deploy/scenes/startup.txt.
2. package.nw (NW.js builds): a zip or folder with scenes at its root
   or in a folder named "scenes".
3. A folder holding startup.txt (or startup.txt.json): the install folder
   itself, or any folder named "scenes" at most MAX_DEPTH levels below it.
   Symlinked folders are not followed.
4. An HTML file in the install folder with an inline allScenes object.

Scenes are found by listing, never by name. A scene with only a compiled
.txt.json file is read from its "lines" list. Files are only read.
"""

from __future__ import annotations

import json
import os
import re
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from .asar import AsarError, read_file, read_index

MAX_DEPTH = 6
_TXT = ".txt"
_COMPILED = ".txt.json"


class GameFilesError(ValueError):
    """No scenes were found, or a scene file could not be read."""


@dataclass(frozen=True)
class GameSource:
    description: str  # where the scenes came from, for the report
    scenes: dict[str, str]  # scene name without .txt -> text, sorted by name
    compiled: tuple[str, ...] = ()  # scenes read from .txt.json because .txt is missing


# scene name -> {".txt" or ".txt.json": function returning the file's bytes}
_Files = dict[str, dict[str, Callable[[], bytes]]]


def load_scenes(install_dir: Path) -> GameSource:
    install_dir = Path(install_dir)
    if not install_dir.is_dir():
        raise GameFilesError(f"{install_dir}: folder not found")
    tried: list[str] = []

    asar = install_dir / "resources" / "app.asar"
    if asar.is_file():
        source = _from_asar(asar)
        if source is not None:
            return source
        tried.append(f"{asar}: no 'scenes' folder with a startup scene")
    else:
        tried.append(f"{asar}: not found")

    package = install_dir / "package.nw"
    if package.is_file():
        source = _from_zip(package)
        if source is not None:
            return source
        tried.append(f"{package}: no startup scene")
    elif package.is_dir() and not package.is_symlink():
        folder = _find_scenes_dir(package)
        if folder is not None:
            return _from_folder(folder)
        tried.append(f"{package}: no startup scene within {MAX_DEPTH} levels")
    else:
        tried.append(f"{package}: not found")

    folder = _find_scenes_dir(install_dir)
    if folder is not None:
        return _from_folder(folder)
    tried.append(
        f"{install_dir}: no folder named 'scenes' with startup.txt within {MAX_DEPTH} levels"
    )

    source = _from_html(install_dir)
    if source is not None:
        return source
    tried.append(f"{install_dir}: no HTML file with a startup scene in allScenes")
    raise GameFilesError("no ChoiceScript scenes found:\n  " + "\n  ".join(tried))


def _from_html(install_dir: Path) -> GameSource | None:
    try:
        for path in sorted(install_dir.iterdir()):
            if path.suffix.lower() not in {".html", ".htm"} or not path.is_file():
                continue
            data = path.read_bytes()
            if b"allScenes" not in data:
                continue
            parser = _SceneParser(path)
            parser.feed(_decode(data, str(path)))
            parser.close()
            if parser.source is not None:
                return parser.source
    except OSError as e:
        raise GameFilesError(f"{install_dir}: cannot read HTML: {e}") from e
    return None


class _SceneParser(HTMLParser):
    """Read the compiler's inline assignment without executing game scripts."""

    _assignment = re.compile(r"(?:^|;)\s*(?:(?:var|let|const)\s+|window\.)?allScenes\s*=\s*(?=\{)")

    def __init__(self, path: Path):
        super().__init__()
        self.path = path
        self.in_script = False
        self.source: GameSource | None = None

    def handle_starttag(self, tag, attrs):
        self.in_script = tag == "script"

    def handle_endtag(self, tag):
        self.in_script = False

    def handle_data(self, data):
        if not self.in_script or self.source is not None:
            return
        for match in self._assignment.finditer(data):
            try:
                scenes, _ = json.JSONDecoder().raw_decode(data, match.end())
            except json.JSONDecodeError as e:
                raise GameFilesError(f"{self.path}: invalid allScenes JSON: {e}") from e
            if "startup" in scenes:
                texts = {
                    name: _scene_lines(scenes[name], f"{self.path}: {name}")
                    for name in sorted(scenes)
                }
                self.source = GameSource(str(self.path), texts)
                return


def _split_name(file_name: str) -> tuple[str, str] | None:
    """('chapter1', '.txt') for 'chapter1.txt'; None for files that are not scenes."""
    for suffix in (_COMPILED, _TXT):
        if file_name.endswith(suffix) and len(file_name) > len(suffix):
            return file_name[: -len(suffix)], suffix
    return None


def _from_asar(asar: Path) -> GameSource | None:
    try:
        index = read_index(asar)
    except AsarError as e:
        raise GameFilesError(str(e)) from e
    return _from_archive(asar, index, lambda name: read_file(asar, index[name]))


def _from_zip(package: Path) -> GameSource | None:
    try:
        with zipfile.ZipFile(package) as archive:
            return _from_archive(package, archive.namelist(), archive.read, allow_root=True)
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, zlib.error) as e:
        raise GameFilesError(f"{package}: cannot read zip: {e}") from e


def _from_archive(
    path: Path, names: Iterable[str], read: Callable[[str], bytes], *, allow_root: bool = False
) -> GameSource | None:
    """Read only the selected scene files, while the archive is still open."""
    groups: dict[str, _Files] = {}
    for inner in names:
        folder, _, file_name = inner.rpartition("/")
        if folder.rpartition("/")[2] != "scenes" and not (allow_root and not folder):
            continue
        split = _split_name(file_name)
        if split is None:
            continue
        name, suffix = split
        groups.setdefault(folder, {}).setdefault(name, {})[suffix] = lambda inner=inner: read(inner)
    with_startup = [folder for folder, files in groups.items() if "startup" in files]
    if not with_startup:
        return None
    folder = min(with_startup, key=lambda f: (f.count("/"), f))
    return _build(groups[folder], f"{path} ({folder}/)" if folder else str(path))


def _has_startup(folder: Path) -> bool:
    return any((folder / f"startup{suffix}").is_file() for suffix in (_TXT, _COMPILED))


def _find_scenes_dir(root: Path) -> Path | None:
    """The install folder or the shallowest 'scenes' folder holding a startup scene."""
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
            files.setdefault(name, {})[suffix] = lambda p=Path(e.path): p.read_bytes()
    return _build(files, str(folder))


def _build(files: _Files, description: str) -> GameSource:
    scenes: dict[str, str] = {}
    compiled: list[str] = []
    for name in sorted(files):
        readers = files[name]
        where = f"{description}: {name}"
        try:
            if _TXT in readers:
                scenes[name] = _decode(readers[_TXT](), where + _TXT)
            else:
                scenes[name] = _compiled_text(readers[_COMPILED](), where + _COMPILED)
                compiled.append(name)
        except (OSError, AsarError) as e:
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
