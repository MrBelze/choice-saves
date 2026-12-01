"""Stat editor. Works on backups only: reads one, writes the result as a new backup.

The game loads `main_save` (state) and rebuilds the other slot (statetemp) from
it on launch, so the values shown are the main save's. A changed stat is
written to every file in `edit_saves`, keeping each value's JSON type there.
All other files are copied byte for byte. The source backup is never written.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .backups import Backup, BackupError, Files, create_backup, verify_backup
from .config import GameConfig, StatSpec
from .savefile import (
    SaveFormatError,
    StateSave,
    get_stat,
    numeric_value,
    parse_state,
    with_stats,
)


class EditError(Exception):
    """The edit was refused or its result failed validation."""


@dataclass(frozen=True)
class StatRow:
    spec: StatSpec
    value: int | float | None  # value in the main save; None when not editable
    others: dict[str, int | float] = field(default_factory=dict)  # other files, if different
    problem: str | None = None

    @property
    def editable(self) -> bool:
        return self.problem is None


@dataclass(frozen=True)
class EditView:
    backup: Backup
    files: Files
    saves: dict[str, StateSave]  # suffix -> parsed save, main save first
    rows: list[StatRow]
    missing: list[str]  # edit_saves suffixes the backup does not have


def load_for_edit(game: GameConfig, backup: Backup) -> EditView:
    if backup.game != game.id:
        raise EditError(f"backup {backup.id} belongs to '{backup.game}', not '{game.id}'")
    try:
        files = verify_backup(backup)
    except BackupError as e:
        raise EditError(str(e)) from e
    if game.file_name(game.main_save) not in files:
        raise EditError(f"backup {backup.id} has no '{game.main_save}' save to edit")

    saves: dict[str, StateSave] = {}
    missing: list[str] = []
    for suffix in (game.main_save, *[s for s in game.edit_saves if s != game.main_save]):
        name = game.file_name(suffix)
        if name not in files:
            missing.append(suffix)
            continue
        try:
            saves[suffix] = parse_state(files[name][0], name)
        except SaveFormatError as e:
            raise EditError(str(e)) from e

    rows = [_row(spec, saves, game.main_save) for spec in game.stats]
    return EditView(backup=backup, files=files, saves=saves, rows=rows, missing=missing)


def _row(spec: StatSpec, saves: dict[str, StateSave], main: str) -> StatRow:
    values: dict[str, int | float] = {}
    for suffix, save in saves.items():
        try:
            values[suffix] = numeric_value(get_stat(save, spec.name))
        except SaveFormatError as e:
            return StatRow(spec=spec, value=None, problem=f"{suffix}: {e}")
    value = values.pop(main)
    others = {s: v for s, v in values.items() if v != value}
    return StatRow(spec=spec, value=value, others=others)


def create_edited_backup(
    game: GameConfig,
    backup: Backup,
    new_values: dict[str, int],
    label: str = "",
    *,
    root: Path | None = None,
    now: datetime | None = None,
) -> Backup:
    """Write a new 'edited' backup with the given stats changed. Returns it after verifying."""
    view = load_for_edit(game, backup)
    rows = {r.spec.name: r for r in view.rows}
    changes: dict[str, int] = {}
    for name, new in new_values.items():
        if name not in rows:
            raise EditError(f"'{name}' is not an editable stat of {game.name}")
        row = rows[name]
        if isinstance(new, bool) or not isinstance(new, int):
            raise EditError(f"{row.spec.label}: value must be a whole number")
        if not row.spec.min <= new <= row.spec.max:
            raise EditError(f"{row.spec.label}: {new} is outside {row.spec.min} to {row.spec.max}")
        if not row.editable:
            raise EditError(f"{row.spec.label} cannot be edited: {row.problem}")
        if new != row.value:
            changes[name] = new
    if not changes:
        raise EditError("no stat was changed")

    new_files = dict(view.files)
    edited_names: dict[str, StateSave] = {}  # file name -> original parsed save
    record: dict[str, list] = {}  # stat -> [old, new] as stored in the main save
    for suffix, save in view.saves.items():
        name = game.file_name(suffix)
        try:
            edited = with_stats(save, changes)
        except SaveFormatError as e:
            raise EditError(str(e)) from e
        data = edited.to_bytes()
        _check(save, data, name, changes)
        new_files[name] = (data, view.files[name][1])
        edited_names[name] = save
        if suffix == game.main_save:
            record = {n: [save.stats[n], edited.stats[n]] for n in changes}

    label = label.strip() or f"edited from {backup.describe()}"
    try:
        result = create_backup(
            game,
            kind="edited",
            label=label,
            files=new_files,
            source=backup.id,
            changes=record,
            root=root,
            now=now,
        )
        stored = verify_backup(result)
        verify_backup(backup)  # the source must still match its own record
    except (BackupError, OSError) as e:
        raise EditError(f"could not save the edited backup: {e}") from e

    if stored.keys() != view.files.keys():
        raise EditError("the edited backup does not have the same files as the source")
    for name, (data, mode) in stored.items():
        if name in edited_names:
            _check(edited_names[name], data, name, changes)
        elif (data, mode) != view.files[name]:
            raise EditError(f"{name} differs from the source backup")
    return result


def _check(before: StateSave, data: bytes, name: str, changes: dict[str, int]) -> None:
    """Re-read edited bytes and require that only the changed stats differ."""
    try:
        after = parse_state(data, name)
    except SaveFormatError as e:
        raise EditError(f"edited {name} does not parse: {e}") from e
    if after.key != before.key:
        raise EditError(f"edited {name}: key line changed")
    if {k: v for k, v in after.data.items() if k != "stats"} != {
        k: v for k, v in before.data.items() if k != "stats"
    }:
        raise EditError(f"edited {name}: data outside 'stats' changed")
    if list(after.stats) != list(before.stats):
        raise EditError(f"edited {name}: the list of stats changed")
    for key, old in before.stats.items():
        new = after.stats[key]
        if key in changes:
            if type(new) is not type(old) or numeric_value(new) != changes[key]:
                raise EditError(f"edited {name}: {key} is {new!r}, expected {changes[key]}")
        elif new != old or type(new) is not type(old):
            raise EditError(f"edited {name}: {key} changed but was not edited")
