"""Confirmation dialogs and backup details."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import simpledialog, ttk

from .backups import (
    Backup,
    BackupError,
    matching_backup_ids,
    read_save_dir,
    scan_backups,
    verify_backup,
)
from .config import GameConfig
from .gui_common import CheckBox, auto_remaining, chapter_description


def restore_advice(game: GameConfig, root: Path) -> str:
    """Say where the current saves are kept, using fresh saves and a verified matching copy."""
    try:
        files = read_save_dir(game)
    except (BackupError, OSError) as e:
        return f"Cannot read the current saves: {e}"
    if not files:
        return f"The save folder has no {game.name} saves, so there is nothing to back up."

    try:
        backups = scan_backups(game, root).backups
    except OSError as e:
        return f"Cannot check the backups: {e}"
    matches = matching_backup_ids(files, backups)
    # Prefer a kept copy, then the newest matching Auto with the longest time left.
    for backup in sorted(backups, key=lambda b: b.kind == "auto"):
        if backup.id not in matches:
            continue
        try:
            verify_backup(backup, game)
        except (BackupError, OSError):
            continue  # Matching metadata alone cannot tell us if this copy is usable.
        if backup.kind != "auto":
            return f"The current saves are in the kept backup {backup.describe()}."
        return (
            f"The current saves are only in an auto backup ({backup.when}), "
            f"which the app deletes after {auto_remaining(backup, backups)}."
        )
    return "The current saves are not in any backup."


def _detail(parent: ttk.Frame, text: str, *, gap: int = 0) -> None:
    """Keep the confirmation buttons reachable even with very long backup labels."""
    label = ttk.Label(parent, text=text, wraplength=520)
    if label.winfo_reqheight() <= 100:
        label.pack(anchor="w", pady=(gap, 0))
        return
    label.destroy()
    row = ttk.Frame(parent)
    row.pack(fill="x", pady=(gap, 0))
    content = tk.Text(row, height=4, width=55, font="TkDefaultFont", wrap="word")
    scroll = ttk.Scrollbar(row, command=content.yview)
    content.insert("1.0", text)
    content.configure(state="disabled", yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    content.pack(fill="x", expand=True)


def backup_details(backup: Backup) -> tuple[str, str]:
    return (
        backup.describe(),
        f"{backup.kind.capitalize()} · {chapter_description(backup)}",
    )


class ConfirmationDialog(simpledialog.Dialog):
    """Return the chosen caption in result, or None on Escape or window close."""

    def __init__(
        self,
        parent: tk.Tk,
        *,
        title: str,
        question: str,
        explanation: str,
        buttons: tuple[str, str],
        focus: str,
        details: tuple[str, ...] = (),
        checkbox: str | None = None,
    ):
        if focus not in buttons or buttons[0] == buttons[1]:
            raise ValueError("Focus must name exactly one of two distinct buttons")
        self.question = question
        self.explanation = explanation
        self.buttons = buttons
        self.focus_caption = focus
        self.details = details
        self.checkbox = checkbox
        self.box: CheckBox | None = None
        self.checked = False
        super().__init__(parent, title)
        # Release the closed dialog's check box on the Tk thread. Otherwise its
        # reference back to the dialog can leave cleanup to a page reader thread.
        self.box = None

    def body(self, master: tk.Frame) -> None:
        frame = ttk.Frame(master, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=self.question, style="Heading.TLabel", wraplength=520).pack(
            anchor="w", pady=(0, 12)
        )
        for detail in self.details:
            _detail(frame, detail)
        _detail(frame, self.explanation, gap=12)
        if self.checkbox is not None:
            self.box = CheckBox(frame, text=self.checkbox)
            self.box.pack(anchor="w", pady=(4, 0))

    def buttonbox(self) -> None:
        buttons = ttk.Frame(self, padding=(15, 0, 15, 15))
        buttons.pack(fill="x")
        self.bind("<Escape>", self.cancel)
        for caption in reversed(self.buttons):
            button = ttk.Button(buttons, text=caption, command=lambda c=caption: self._choose(c))
            button.pack(side="right", padx=(0, 6 if caption == self.buttons[0] else 0))
            if caption == self.focus_caption:
                self.initial_focus = button
            for sequence in ("<Return>", "<KP_Enter>"):
                button.bind(sequence, lambda e: e.widget.invoke())

    def _choose(self, caption: str) -> None:
        self.result = caption
        if self.box is not None:
            self.checked = self.box.checked
        self.cancel()
