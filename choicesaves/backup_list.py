"""Display the visible backup rows without changing the saved metadata."""

from __future__ import annotations

import tkinter.font as tkfont
from datetime import date
from tkinter import ttk

from .backups import Backup
from .gui_common import chapter_text, date_text


class BackupList(ttk.Treeview):
    def __init__(self, parent: ttk.Frame, bold: tkfont.Font):
        super().__init__(
            parent,
            columns=("date", "label", "chapter", "kind", "live"),
            show="headings",
            selectmode="browse",
        )
        self._today = date.today()
        self.tag_configure("live", font=bold)
        self.tag_configure("auto", foreground="gray45")
        # Start narrow enough for the minimum window. Label takes all extra width.
        for col, width in (
            ("date", 160),
            ("label", 55),
            ("chapter", 150),
            ("kind", 95),
            ("live", 48),
        ):
            self.heading(col, text=col.capitalize(), anchor="w")
            self.column(col, width=width, stretch=col == "label", anchor="w")

    def show_backups(self, backups: list[Backup], live: set[str], select: str | None) -> None:
        previous = self.get_children()
        selected = self.selection()
        # Anchor a scrolled list to the first visible backup when a new one is inserted.
        offset = round(self.yview()[0] * len(previous))
        anchor = previous[offset] if 0 < offset < len(previous) else None
        self.delete(*previous)
        self._today = date.today()
        for b in backups:
            tags, live_text = _live_style(b, b.id in live)
            values = (date_text(b, self._today), b.label, chapter_text(b), b.kind.capitalize())
            self.insert("", "end", iid=b.id, values=(*values, live_text), tags=tags)
        if anchor and self.exists(anchor):
            self.yview_moveto(self.index(anchor) / len(backups))
        else:
            self.yview_moveto(0)
        target = select or (selected[0] if selected else None)
        if target and self.exists(target):
            self.selection_set(target)
            self.focus(target)
            if select:
                self.see(target)

    def mark_live(self, backup: Backup, live: bool) -> None:
        tags, live_text = _live_style(backup, live)
        self.item(backup.id, tags=tags)
        self.set(backup.id, "live", live_text)

    def update_dates(self, backups: dict[str, Backup]) -> None:
        today = date.today()
        if today != self._today:
            self._today = today
            for key in self.get_children():
                self.set(key, "date", date_text(backups[key], today))


def _live_style(backup: Backup, live: bool) -> tuple[list[str], str]:
    """The row's tags and Live column text."""
    tags = ["auto"] if backup.kind == "auto" else []
    if live:
        tags.append("live")
    return tags, "Live" if live else ""
