"""Display helpers shared by Choice Saves windows."""

from .backups import Backup


def chapter_text(b: Backup) -> str:
    return b.chapter if b.chapter is not None else "?"
