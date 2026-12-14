"""Display helpers shared by Choice Saves windows."""

from collections.abc import Iterable

from .backups import AUTO_KEEP, Backup


def chapter_text(b: Backup) -> str:
    return b.chapter if b.chapter is not None else "?"


def auto_remaining(backup: Backup, backups: Iterable[Backup]) -> str:
    """Number of new Auto backups before this one is pruned, in newest-first order."""
    autos = [b.id for b in backups if b.kind == "auto"]
    remaining = max(1, AUTO_KEEP - autos.index(backup.id))
    noun = "backup" if remaining == 1 else "backups"
    return f"{remaining} more auto {noun}"
