import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from cogsaves.config import GameConfig, load_game

REAL_HOME = Path(os.path.expanduser("~")).resolve()
FIXTURES = Path(__file__).parent / "fixtures"
PREFIX = "storePStestgamePS"


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    """Point HOME at a temp folder so '~' never reaches the real Steam or backup folders."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    assert Path(os.path.expanduser("~")).resolve() != REAL_HOME
    return home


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
        root=fake_home / ".local/share/cog-saves",
        exe=exe,
    )


def snapshot(folder: Path) -> dict[str, tuple[bytes, int, int]]:
    """Content, mode and mtime of every file, to prove a folder was not touched."""
    return {
        p.name: (p.read_bytes(), p.stat().st_mode, p.stat().st_mtime_ns)
        if p.is_file()
        else ("dir", p.stat().st_mtime_ns)
        for p in sorted(folder.iterdir())
    }
