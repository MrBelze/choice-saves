"""Read-only, session-only activity history for the main window."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import ttk

from .config import GameConfig
from .gui_common import ReadOnlyText


class ActivityLog(ttk.Frame):
    def __init__(self, parent: ttk.Panedwindow):
        super().__init__(parent)
        self._problems: dict[tuple[str, str], str] = {}
        self.text = ReadOnlyText(
            self,
            height=3,
            width=1,
            wrap="word",
            font="TkDefaultFont",
            padx=6,
            pady=3,
        )
        self.text.tag_configure("error", foreground="firebrick")
        scroll = ttk.Scrollbar(self, command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)

        self.menu = tk.Menu(self, tearoff=False)
        self.menu.add_command(label="Copy", command=self.text.copy_selection)
        self.menu.add_command(label="Clear", command=self._clear)
        self.text.bind("<Button-3>", self._popup)

    def write(self, game: GameConfig, message: str, *, error: bool = False) -> None:
        text = self.text
        follow = text.yview()[1] == 1.0 or not text.winfo_ismapped()
        stamp = datetime.now().strftime("%H:%M:%S")
        message = " ".join(message.splitlines())
        line = f"{stamp}  {game.name}  {'Error: ' if error else ''}{message}"
        text.configure(state="normal")
        if text.compare("end-1c", ">", "1.0"):
            text.insert("end", "\n", ())
        text.insert("end", line, ("error",) if error else ())
        text.configure(state="disabled")
        if follow:
            text.see("end")

    def problem(self, game: GameConfig, source: str, message: str) -> None:
        """A changed failure deserves a new entry, even before recovery."""
        key = (game.id, source)
        if self._problems.get(key) != message:
            self._problems[key] = message
            self.write(game, message, error=True)

    def success(self, game: GameConfig, source: str, recovery: str, result: str = "") -> None:
        """Combine the first successful result and its recovery notice in one entry."""
        if self._problems.pop((game.id, source), None) is not None:
            result = f"{recovery} {result}".rstrip()
        if result:
            self.write(game, result)

    def _clear(self) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    def _popup(self, event: tk.Event) -> None:
        self.menu.entryconfigure(
            "Copy", state="normal" if self.text.tag_ranges("sel") else "disabled"
        )
        self.menu.tk_popup(event.x_root, event.y_root)
