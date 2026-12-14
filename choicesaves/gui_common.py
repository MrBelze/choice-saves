"""Display helpers shared by Choice Saves windows."""

from collections.abc import Iterable
from datetime import date

from .backups import AUTO_KEEP, Backup

_SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
_NUMBERS = {word: str(n) for n, word in enumerate(_SMALL)}
for tens, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    _NUMBERS[word] = str(tens * 10)
    for units in range(1, 10):
        _NUMBERS[word + _SMALL[units]] = str(tens * 10 + units)
_NUMBERS["onehundred"] = "100"


def chapter_text(b: Backup) -> str:
    """Shorten numbered chapters, leaving unrecognised scene names intact."""
    if b.chapter is None:
        return "?"
    original = str(b.chapter)
    value = original.lower()
    for prefix in ("chapter", "chap_", "chap"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
            break
    if value.isdecimal():
        return value
    return _NUMBERS.get(value, original)


def chapter_description(b: Backup) -> str:
    text = chapter_text(b)
    return f"Chapter {text}" if text.isdecimal() or text == "?" else text


def date_text(b: Backup, today: date) -> str:
    days = (today - b.created.date()).days
    if days in (0, 1):
        day = "Today" if days == 0 else "Yesterday"
        return f"{day} {b.created:%H:%M:%S}"
    return b.when


def auto_remaining(backup: Backup, backups: Iterable[Backup]) -> str:
    """Number of new Auto backups before this one is pruned, in newest-first order."""
    autos = [b.id for b in backups if b.kind == "auto"]
    remaining = max(1, AUTO_KEEP - autos.index(backup.id))
    noun = "backup" if remaining == 1 else "backups"
    return f"{remaining} more auto {noun}"
