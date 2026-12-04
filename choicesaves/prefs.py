"""Small app state kept between runs: the game picked last in the Game list.

It lives in the XDG state folder, not the backup folder: creating
~/.local/share/choice-saves would end the fallback to the old cog-saves folder.
"""

from __future__ import annotations

import os
from pathlib import Path

from .fsutil import atomic_write

STATE_DIR_NAME = "choice-saves"
LAST_GAME_FILE = "last-game"


def last_game_path() -> Path:
    """$XDG_STATE_HOME/choice-saves/last-game, or ~/.local/state/... when it is unset.

    A relative XDG_STATE_HOME is ignored, as the XDG spec says.
    """
    base = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not base.is_absolute():
        base = Path(os.path.expanduser("~/.local/state"))
    return base / STATE_DIR_NAME / LAST_GAME_FILE


def read_last_game(path: Path) -> str | None:
    """The remembered game id, or None if there is none or it cannot be read."""
    try:
        text = Path(path).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return text or None


def write_last_game(path: Path, game_id: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, f"{game_id}\n".encode(), 0o644)
