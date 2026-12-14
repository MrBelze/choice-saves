"""Restore and Delete confirmations for the selected backup."""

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
from .gui_common import auto_remaining, chapter_description


def restore_advice(game: GameConfig, root: Path) -> tuple[str, bool]:
    """Explain the pre-restore default using fresh saves and a verified matching copy."""
    try:
        files = read_save_dir(game)
    except (BackupError, OSError) as e:
        return f"Cannot read the current saves: {e}", True
    if not files:
        return "The save folder is empty, so there is nothing to back up.", False

    try:
        backups = scan_backups(game, root).backups
    except OSError as e:
        return f"Cannot check the backups: {e}", True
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
            return f"The current saves are in the kept backup {backup.describe()}.", False
        return (
            f"The current saves are only in an auto backup ({backup.when}), "
            f"which the app deletes after {auto_remaining(backup, backups)}.",
            True,
        )
    return "The current saves are not in any backup.", True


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


class BackupDialog(simpledialog.Dialog):
    """Cancel returns None. Restore returns the checkbox value and Delete returns True."""

    def __init__(
        self,
        parent: tk.Tk,
        backup: Backup,
        *,
        action: str,
        question: str,
        explanation: str,
        folder: str | None = None,
        pre_restore: bool | None = None,
    ):
        self.backup = backup
        self.action = action
        self.question = question
        self.explanation = explanation
        self.folder = folder
        self.pre_restore = (
            tk.BooleanVar(parent, value=pre_restore) if pre_restore is not None else None
        )
        super().__init__(parent, f"{action} backup")

    def body(self, master: tk.Frame) -> None:
        frame = ttk.Frame(master, padding=10)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=self.question, style="Heading.TLabel", wraplength=520).pack(
            anchor="w", pady=(0, 12)
        )
        _detail(frame, self.backup.describe())
        details = f"{self.backup.kind.capitalize()} · {chapter_description(self.backup)}"
        _detail(frame, details)
        if self.folder is not None:
            _detail(frame, f"Save folder: {self.folder}")
        _detail(frame, self.explanation, gap=12)
        if self.pre_restore is not None:
            ttk.Checkbutton(
                frame,
                text="Back up the current saves first (Pre-restore backup)",
                variable=self.pre_restore,
            ).pack(anchor="w", pady=(4, 0))

    def buttonbox(self) -> None:
        buttons = ttk.Frame(self, padding=(15, 0, 15, 15))
        buttons.pack(fill="x")
        cancel = ttk.Button(buttons, text="Cancel", command=self.cancel)
        accept = ttk.Button(buttons, text=self.action, command=self.ok)
        cancel.pack(side="right")
        accept.pack(side="right", padx=(0, 6))
        self.initial_focus = cancel if self.action == "Delete" else accept
        self.bind("<Escape>", self.cancel)
        for button in (accept, cancel):
            for sequence in ("<Return>", "<KP_Enter>"):
                button.bind(sequence, lambda e: e.widget.invoke())

    def apply(self) -> None:
        self.result = self.pre_restore.get() if self.pre_restore is not None else True
