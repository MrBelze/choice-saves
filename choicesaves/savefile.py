"""ChoiceScript save files as written by the Choice of Games Steam builds.

A save file is the storage key on line 1, a newline, then the payload with no
trailing newline. For state saves the payload is compact JSON with a 'stats'
object. Other files (e.g. a display setting) have plain text payloads; backup
and restore treat every file as opaque bytes and only the editor parses JSON.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass

_NUMBER_RE = re.compile(r"^-?\d+(\.\d+)?$")


class SaveFormatError(ValueError):
    """A save file does not have the expected format."""


@dataclass(frozen=True)
class StateSave:
    key: bytes
    data: dict

    @property
    def stats(self) -> dict:
        return self.data["stats"]

    def to_bytes(self) -> bytes:
        return self.key + b"\n" + dump_json(self.data)


def dump_json(data: object) -> bytes:
    """Serialize the way the game does: compact, UTF-8, keys in original order."""
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def split(raw: bytes, file_name: str) -> tuple[bytes, bytes]:
    key, sep, payload = raw.partition(b"\n")
    if not sep or not key:
        raise SaveFormatError(f"{file_name}: no storage key line")
    return key, payload


def key_matches(key: bytes, file_name: str) -> bool:
    """Whether a storage key line belongs to the file: the game names files after it."""
    return bool(key) and file_name.endswith(key.decode("utf-8", "replace"))


def _load(raw: bytes, file_name: str) -> tuple[bytes, bytes, dict]:
    key, payload = split(raw, file_name)
    if not key_matches(key, file_name):
        raise SaveFormatError(f"{file_name}: key line {key!r} does not match the file name")
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise SaveFormatError(f"{file_name}: payload is not JSON: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("stats"), dict):
        raise SaveFormatError(f"{file_name}: payload has no 'stats' object")
    return key, payload, data


def parse_state(raw: bytes, file_name: str) -> StateSave:
    """Parse a state save for editing.

    Refuses files that would not re-serialize to exactly the same bytes, so an
    edit can never change anything except the stats it sets.
    """
    key, payload, data = _load(raw, file_name)
    if dump_json(data) != payload:
        raise SaveFormatError(
            f"{file_name}: re-serializing does not reproduce the file exactly; refusing to edit"
        )
    return StateSave(key=key, data=data)


def read_data(raw: bytes, file_name: str) -> dict:
    """The whole payload of a state save, for display only. Raises SaveFormatError.

    Unlike parse_state, it does not require an exact re-serialization, because
    nothing is written back.
    """
    return _load(raw, file_name)[2]


def read_stats(raw: bytes, file_name: str) -> dict:
    """The 'stats' object of a state save, for display only. Raises SaveFormatError."""
    return read_data(raw, file_name)["stats"]


def read_stat(raw: bytes, file_name: str, name: str) -> object | None:
    """Best-effort read of one stat for display (e.g. the chapter). None on any problem."""
    try:
        _, _, data = _load(raw, file_name)
    except SaveFormatError:
        return None
    return data["stats"].get(name)


def numeric_value(value: object) -> int | float:
    """Number held by a stat value, which may be a number or a numeric string."""
    if isinstance(value, bool):
        raise SaveFormatError("value is a boolean, not a number")
    if isinstance(value, int | float):
        return value
    if isinstance(value, str) and _NUMBER_RE.match(value):
        return float(value) if "." in value else int(value)
    raise SaveFormatError(f"value {value!r} is not a number")


def tidy(value: int | float) -> int | float:
    """A whole-number float as an int (2.0 -> 2); anything else unchanged."""
    return int(value) if float(value).is_integer() else value


def fmt(value: int | float) -> str:
    """A number for display, without a trailing '.0'."""
    return str(tidy(value))


def like_type(old: object, new: int) -> object:
    """New value in the same JSON type as the old one ("20" -> "77", 28 -> 77)."""
    numeric_value(old)  # rejects booleans and non-numeric strings
    if isinstance(old, str):
        return str(new)
    if isinstance(old, float):
        return float(new)
    return int(new)


def get_stat(save: StateSave, name: str) -> object:
    if name not in save.stats:
        raise SaveFormatError(f"stat '{name}' is not in the save")
    return save.stats[name]


def with_stats(save: StateSave, changes: dict[str, int]) -> StateSave:
    """Copy of the save with the given stats set, each keeping its existing type."""
    data = copy.deepcopy(save.data)
    for name, new in changes.items():
        if isinstance(new, bool) or not isinstance(new, int):
            raise SaveFormatError(f"new value for '{name}' must be an integer")
        old = get_stat(save, name)
        try:
            data["stats"][name] = like_type(old, new)
        except SaveFormatError as e:
            raise SaveFormatError(f"stat '{name}': {e}") from e
    return StateSave(key=save.key, data=data)
