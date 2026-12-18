import json
import os
import shutil
import struct
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from choicesaves import config
from choicesaves.config import GameConfig, load_game
from choicesaves.savefile import read_data

REAL_HOME = Path(os.path.expanduser("~")).resolve()
FIXTURES = Path(__file__).parent / "fixtures"
SCENES = FIXTURES / "testgame_scenes"  # the test game's scene files
PREFIX = "storePStestgamePS"
STATE = PREFIX + "state"
TEMP = PREFIX + "statetemp"
PREF = PREFIX + "preferredBackground"


def fixture_save() -> dict:
    """The payload of the test game's state save in tests/fixtures."""
    return read_data((FIXTURES / "testgame/remote" / STATE).read_bytes(), STATE)


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    """Point HOME at a temp folder so '~' never reaches the real Steam, backup or state folders."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    assert Path(os.path.expanduser("~")).resolve() != REAL_HOME
    return home


@pytest.fixture(autouse=True)
def env_file(tmp_path, monkeypatch):
    """Point configs at a temp .env, not yet written, so the real one is never read.

    STEAM_ACCOUNT_ID is removed from the environment for the same reason.
    """
    path = tmp_path / ".env"
    monkeypatch.setattr(config, "ENV_FILE", path)
    monkeypatch.delenv("STEAM_ACCOUNT_ID", raising=False)
    return path


@dataclass
class Env:
    game: GameConfig
    save_dir: Path
    vdf: Path
    root: Path
    exe: Path


@pytest.fixture
def env(tmp_path, fake_home) -> Env:
    """A synthetic test game: save folder, Steam-like sibling vdf, exe and backup root."""
    app_dir = fake_home / "steam/userdata/1/999"
    shutil.copytree(FIXTURES / "testgame", app_dir)
    save_dir = app_dir / "remote"
    for p in save_dir.iterdir():
        p.chmod(0o775)
    exe = fake_home / "games/TestGame/TestGame"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"\x7fELF fake")
    exe.chmod(0o755)
    cfg = {
        "name": "Test Game",
        "save_dir": "~/steam/userdata/1/999/remote",
        "file_prefix": PREFIX,
        "executable": "~/games/TestGame/TestGame",
        "main_save": "state",
        "edit_saves": ["state", "statetemp"],
        "chapter_stat": "chapter",
        "stats": [
            {"name": n, "min": 0, "max": 100}
            for n in ("forceful", "devious", "mystical", "health", "otavia")
        ],
    }
    cfg_path = tmp_path / "games/testgame.json"
    cfg_path.parent.mkdir()
    cfg_path.write_text(json.dumps(cfg))
    game = load_game(cfg_path)
    assert game.save_dir == save_dir
    return Env(
        game=game,
        save_dir=save_dir,
        vdf=app_dir / "remotecache.vdf",
        root=fake_home / ".local/share/choice-saves",
        exe=exe,
    )


@pytest.fixture
def shared_game(env) -> GameConfig:
    """A second game that keeps its saves in the test game's folder, as Guns of Infinity
    does in Sabres of Infinity's."""
    game = replace(env.game, id="sequel", name="Sequel", file_prefix="storePSsequelPS")
    for suffix in ("state", "statetemp"):
        text = f'PSsequelPS{suffix}\n{{"stats":{{"chapter":"5"}}}}'
        (env.save_dir / game.file_name(suffix)).write_text(text)
    return game


def page(n: int | str) -> dict[str, tuple[bytes, int]]:
    """The save files the test game writes after a choice on page n, a number or a scene
    name stored as its chapter: only its state save."""
    text = f'PStestgamePSstate\n{{"stats":{{"chapter":"{n}"}}}}'
    return {STATE: (text.encode(), 0o664)}


def run_game(proc: Path, exe: Path, pid: int = 4242) -> None:
    """Make the fake /proc show a process of `exe`, as the running check reads it."""
    (proc / str(pid)).mkdir()
    os.symlink(exe, proc / str(pid) / "exe")


def snapshot(folder: Path) -> dict[str, tuple[bytes, int, int]]:
    """Content, mode and mtime of every file, to prove a folder was not touched."""
    return {
        p.name: (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns)
        if p.is_file()
        else ("dir", p.stat().st_mtime_ns)
        for p in sorted(folder.iterdir())
    }


def tree_snapshot(folder: Path) -> dict[str, tuple]:
    """Content, mode and mtime of every entry below a folder, to prove nothing was written."""
    out: dict[str, tuple] = {".": ("dir", folder.stat().st_mode, folder.stat().st_mtime_ns)}
    for p in sorted(folder.rglob("*")):
        st = p.lstat()
        rel = str(p.relative_to(folder))
        if p.is_symlink():
            out[rel] = ("link", os.readlink(p), st.st_mtime_ns)
        elif p.is_dir():
            out[rel] = ("dir", st.st_mode, st.st_mtime_ns)
        else:
            out[rel] = (p.read_bytes(), st.st_mode, st.st_mtime_ns)
    return out


def asar_bytes(index: dict | bytes, data: bytes) -> bytes:
    """An asar archive: size pickle, header pickle holding the JSON index (or these raw
    bytes), then file data."""
    raw = index if isinstance(index, bytes) else json.dumps(index).encode("utf-8")
    pad = -len(raw) % 4
    payload = 4 + len(raw) + pad
    return struct.pack("<4I", 4, payload + 4, payload, len(raw)) + raw + b"\0" * pad + data


def make_asar(
    path: Path,
    files: dict[str, bytes],
    unpacked: Iterable[str] = (),
    links: dict[str, str] | None = None,
) -> Path:
    """Write a small asar archive; paths in `unpacked` go to <path>.unpacked/ instead."""
    unpacked = set(unpacked)
    index: dict = {"files": {}}
    data = bytearray()

    def folder(parts: list[str]) -> dict:
        node = index
        for part in parts:
            node = node["files"].setdefault(part, {"files": {}})
        return node["files"]

    for inner, content in files.items():
        parts = inner.split("/")
        if inner in unpacked:
            entry = {"size": len(content), "unpacked": True}
            target = Path(f"{path}.unpacked", *parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        else:
            entry = {"size": len(content), "offset": str(len(data))}
            data += content
        folder(parts[:-1])[parts[-1]] = entry
    for inner, target in (links or {}).items():
        parts = inner.split("/")
        folder(parts[:-1])[parts[-1]] = {"link": target}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(asar_bytes(index, bytes(data)))
    return path


def make_zip(path: Path, files: dict[str, str | bytes]) -> Path:
    """Write a small zip archive, such as an NW.js package.nw."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for inner, content in files.items():
            archive.writestr(inner, content)
    return path
