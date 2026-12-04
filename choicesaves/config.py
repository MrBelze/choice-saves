"""Per-game config files (games/<id>.json).

All game-specific values live in these files. The game id is the file name
without .json and is also the name of the game's backup folder.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

GAMES_DIR = Path(__file__).resolve().parent.parent / "games"
BACKUP_ROOT = "~/.local/share/choice-saves"
OLD_BACKUP_ROOT = "~/.local/share/cog-saves"  # the folder before the rename to Choice Saves

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_REQUIRED = {"name", "save_dir", "file_prefix", "executable", "main_save", "edit_saves", "stats"}
_OPTIONAL = {"chapter_stat", "imports_from"}
_STAT_KEYS = {"name", "min", "max"}
_STAT_OPTIONAL = {"label", "group"}


class ConfigError(ValueError):
    """A game config file is missing, unreadable or invalid."""


@dataclass(frozen=True)
class StatSpec:
    name: str
    min: int
    max: int
    title: str | None = None
    group: str | None = None

    @property
    def label(self) -> str:
        """Name shown in the editor: the config's label, else the capitalized name."""
        return self.title or self.name.capitalize()


@dataclass(frozen=True)
class GameConfig:
    id: str
    name: str
    save_dir: Path
    file_prefix: str
    executable: Path
    main_save: str
    edit_saves: tuple[str, ...]
    chapter_stat: str | None
    stats: tuple[StatSpec, ...]
    imports_from: str | None = None  # game id of the earlier game whose save this one imports

    def file_name(self, suffix: str) -> str:
        """Save file name for a slot suffix, e.g. 'state' -> 'storePS...PSstate'."""
        return self.file_prefix + suffix

    @property
    def main_file(self) -> str:
        """File name of the save the game loads."""
        return self.file_name(self.main_save)

    @property
    def other_saves(self) -> tuple[str, ...]:
        """The edit_saves suffixes other than main_save."""
        return tuple(s for s in self.edit_saves if s != self.main_save)

    def stat(self, name: str) -> StatSpec:
        for spec in self.stats:
            if spec.name == name:
                return spec
        raise KeyError(name)


def backup_root() -> Path:
    """Folder that holds one backup folder per game.

    Backups made before the rename stay in the old folder. While the new folder
    does not exist, the old one is used for listing and for new backups, so
    nothing has to be moved. Once the new folder exists, it wins.
    """
    new = Path(os.path.expanduser(BACKUP_ROOT))
    old = Path(os.path.expanduser(OLD_BACKUP_ROOT))
    if not new.exists() and old.is_dir():
        return old
    return new


def load_game(path: Path) -> GameConfig:
    path = Path(path)
    game_id = path.stem
    where = f"{path}"
    if not _ID_RE.match(game_id):
        raise ConfigError(f"{where}: file name must be lowercase letters, digits, - or _")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"{where}: cannot read: {e}") from e
    except json.JSONDecodeError as e:
        raise ConfigError(f"{where}: not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: top level must be an object")

    missing = _REQUIRED - data.keys()
    if missing:
        raise ConfigError(f"{where}: missing fields: {', '.join(sorted(missing))}")
    unknown = data.keys() - _REQUIRED - _OPTIONAL
    if unknown:
        raise ConfigError(f"{where}: unknown fields: {', '.join(sorted(unknown))}")

    def text(key: str) -> str:
        value = data[key]
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"{where}: '{key}' must be a non-empty string")
        return value

    def abs_path(key: str) -> Path:
        p = Path(os.path.expanduser(text(key)))
        if not p.is_absolute():
            raise ConfigError(f"{where}: '{key}' must be an absolute path or start with ~")
        return p

    edit_saves = data["edit_saves"]
    if (
        not isinstance(edit_saves, list)
        or not edit_saves
        or not all(isinstance(s, str) and s for s in edit_saves)
    ):
        raise ConfigError(f"{where}: 'edit_saves' must be a non-empty list of strings")
    if len(set(edit_saves)) != len(edit_saves):
        raise ConfigError(f"{where}: 'edit_saves' has duplicates")
    main_save = text("main_save")
    if main_save not in edit_saves:
        raise ConfigError(f"{where}: 'main_save' must be one of 'edit_saves'")

    chapter_stat = data.get("chapter_stat")
    if chapter_stat is not None and (not isinstance(chapter_stat, str) or not chapter_stat):
        raise ConfigError(f"{where}: 'chapter_stat' must be a non-empty string or null")

    imports_from = data.get("imports_from")
    if imports_from is not None and (
        not isinstance(imports_from, str) or not _ID_RE.match(imports_from)
    ):
        raise ConfigError(f"{where}: 'imports_from' must be a game id or null")
    if imports_from == game_id:
        raise ConfigError(f"{where}: 'imports_from' cannot name the game itself")

    return GameConfig(
        id=game_id,
        name=text("name"),
        save_dir=abs_path("save_dir"),
        file_prefix=text("file_prefix"),
        executable=abs_path("executable"),
        main_save=main_save,
        edit_saves=tuple(edit_saves),
        chapter_stat=chapter_stat,
        stats=_load_stats(data["stats"], where),
        imports_from=imports_from,
    )


def _load_stats(raw: object, where: str) -> tuple[StatSpec, ...]:
    if not isinstance(raw, list) or not raw:
        raise ConfigError(f"{where}: 'stats' must be a non-empty list")
    specs: list[StatSpec] = []
    seen: set[str] = set()
    groups_done: set[str] = set()
    for i, item in enumerate(raw):
        at = f"{where}: stats[{i}]"
        if not isinstance(item, dict):
            raise ConfigError(f"{at} must be an object")
        if not _STAT_KEYS <= item.keys() <= _STAT_KEYS | _STAT_OPTIONAL:
            raise ConfigError(
                f"{at} must have the fields name, min, max and optionally label and group"
            )
        name, lo, hi = item["name"], item["min"], item["max"]
        if not isinstance(name, str) or not name:
            raise ConfigError(f"{at}: 'name' must be a non-empty string")
        for key, value in (("min", lo), ("max", hi)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ConfigError(f"{at}: '{key}' must be an integer")
        if lo > hi:
            raise ConfigError(f"{at}: 'min' is greater than 'max'")
        title = item.get("label")
        if "label" in item and (not isinstance(title, str) or not title.strip()):
            raise ConfigError(f"{at}: 'label' must be a non-empty string")
        group = item.get("group")
        if "group" in item and (not isinstance(group, str) or not group.strip()):
            raise ConfigError(f"{at}: 'group' must be a non-empty string")
        if name in seen:
            raise ConfigError(f"{at}: duplicate stat '{name}'")
        seen.add(name)
        previous = specs[-1].group if specs else None
        if group != previous:
            if group in groups_done:
                raise ConfigError(f"{at}: stats in group '{group}' must be listed together")
            if previous is not None:
                groups_done.add(previous)
        specs.append(StatSpec(name=name, min=lo, max=hi, title=title, group=group))
    return tuple(specs)


def config_path(game_id: str, games_dir: Path = GAMES_DIR) -> Path:
    """Path of games/<game_id>.json. Raises ConfigError, naming the known ids, if missing."""
    path = Path(games_dir) / f"{game_id}.json"
    if not path.is_file():
        known = sorted(p.stem for p in Path(games_dir).glob("*.json"))
        raise ConfigError(f"no config '{path}'; known game ids: {', '.join(known) or 'none'}")
    return path


def load_games(games_dir: Path = GAMES_DIR) -> list[GameConfig]:
    """Load every games/*.json, sorted by file name (game id). Any bad file raises."""
    paths = sorted(Path(games_dir).glob("*.json"))
    if not paths:
        raise ConfigError(f"{games_dir}: no game config files found")
    return [load_game(p) for p in paths]


def installed_games(games: list[GameConfig]) -> list[GameConfig]:
    """The games whose executable is on this PC, in the same order.

    The save folder is not checked: Steam keeps it after an uninstall.
    """
    return [g for g in games if g.executable.is_file()]
