"""Read-only view of a backup's page, optionally following the game's saves."""

from __future__ import annotations

import re
import tkinter as tk
import tkinter.font as tkfont
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import ttk
from typing import TYPE_CHECKING

from . import current_page, gamefiles, savefile, statcli
from .backups import Backup, BackupError, verify_backup
from .config import GameConfig
from .current_page import Page
from .text_viewer import TextViewer

if TYPE_CHECKING:
    from .gui import App


def _load_page(game: GameConfig, backup: Backup, results: SimpleQueue[Page | str]) -> None:
    """Read the selected copy and the installed scenes off the Tk thread."""
    try:
        files = verify_backup(backup, game)
        if game.main_file not in files:
            raise BackupError(f"backup {backup.id} has no '{game.main_save}' save")
        save = savefile.read_data(files[game.main_file][0], game.main_file)
        source = gamefiles.load_scenes(game.executable.parent)
        results.put(current_page.read_page(source.scenes, save))
    except (BackupError, OSError, ValueError) as e:
        results.put(str(e))


def _heading(page: Page) -> str:
    heading = f"Scene {page.scene}, line {page.line} to the end of the scene"
    for jump in page.jumps:
        last = jump.lines[-1]
        heading += f", after {last.text.strip()} at {jump.scene} line {last.number}"
    return heading


class PageWindow(tk.Toplevel):
    def __init__(self, app: App, backup: Backup, *, following: bool):
        super().__init__(app.root)
        self.game = app.game
        self.following = following
        self._backup: Backup | None = None
        self._poll_id: str | None = None
        self.title(f"Current page – {self.game.name}")
        self.bind("<Escape>", lambda e: self.destroy())
        self.backup_line = ttk.Label(self, width=1)
        self.backup_line.pack(fill="x", padx=10, pady=(8, 0))
        self.scene = ttk.Label(self, width=1)
        self.scene.pack(fill="x", padx=10, pady=4)
        self.scene.bind("<Configure>", lambda e: self.scene.configure(wraplength=e.width))

        self.viewer = TextViewer(self)
        self.viewer.jump_bar.grid_remove()
        self.viewer.pack(fill="both", expand=True)
        text = self.viewer.text
        text.configure(width=76)
        text.tag_configure("start", background="#dcecf9")
        text.tag_configure("variable", background="#b7e9c2")
        text.tag_lower("variable", "match")
        text.tag_lower("start", "variable")
        text.bind("<Button-1>", self._show_line, add=True)
        text.focus_set()

        self.variables = self._variable_table()
        self.variables.bind("<<TreeviewSelect>>", self._highlight)
        self.uses = ttk.Label(self.viewer.details, width=1)
        self.uses.pack(fill="x", padx=10, pady=(6, 0))
        self.uses.bind("<Configure>", lambda e: self.uses.configure(wraplength=e.width))

        self.show_backup(backup)

    def show_backup(self, backup: Backup) -> None:
        if self._backup == backup:
            return
        self._backup = backup
        # A previous read can finish after this one. Only poll the newest worker.
        if self._poll_id is not None:
            self.master.after_cancel(self._poll_id)
        label = f"Backup: {backup.describe()} · {backup.kind.capitalize()}"
        self.backup_line.configure(text=label + (" · Following game" if self.following else ""))
        self.page: Page | None = None
        self.scene.configure(text="")
        self.variables.delete(*self.variables.get_children())
        self.uses.configure(text="")
        self.viewer.set_text("Reading the current page…")
        results: SimpleQueue[Page | str] = SimpleQueue()
        worker = Thread(target=_load_page, args=(self.game, backup, results), daemon=True)
        worker.start()
        self._poll_id = self.master.after(50, self._check_page, results, worker)

    def _variable_table(self) -> ttk.Treeview:
        # Long values and line lists scroll inside the pane, without growing the window.
        pane = ttk.Frame(self.viewer.panes, width=345)
        pane.grid_propagate(False)
        self.viewer.panes.add(pane, weight=0)
        pane.columnconfigure(0, weight=1)
        pane.rowconfigure(0, weight=1)
        columns = ("Variable", "Value", "Lines")
        table = ttk.Treeview(pane, columns=columns, show="headings", selectmode="browse")
        for column in columns:
            table.heading(column, text=column, anchor="w")
        vertical = ttk.Scrollbar(pane, command=table.yview)
        horizontal = ttk.Scrollbar(pane, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        return table

    def _check_page(self, results: SimpleQueue[Page | str], worker: Thread) -> None:
        if not self.winfo_exists():
            return
        if worker.is_alive():
            self._poll_id = self.master.after(50, self._check_page, results, worker)
            return
        self._poll_id = None
        try:
            result = results.get_nowait()
        except Empty:
            result = "The page reader stopped without a result."
        if isinstance(result, str):
            self.viewer.set_text(f"Cannot show the current page: {result}")
        else:
            self._show_page(result)

    def _show_page(self, page: Page) -> None:
        self.page = page
        self.scene.configure(text=_heading(page))
        width = len(str(page.lines[-1].number))
        code = "\n".join(f"{line.number:>{width}}  {line.text}" for line in page.lines)
        self.viewer.set_text(code)
        self.viewer.text.tag_add("start", "1.0", "1.end")

        saved = {v.name: v.value for v in page.variables if v.source is not None}
        self.values = {v.name: statcli.value_text(saved, v.name) for v in page.variables}
        font = tkfont.nametofont("TkDefaultFont")
        widths = [125, 85, 110]
        for index, var in enumerate(page.variables):
            cells = (var.name, self.values[var.name], " ".join(map(str, var.lines)))
            self.variables.insert("", "end", iid=str(index), values=cells)
            for col, cell in enumerate(cells):
                widths[col] = max(widths[col], font.measure(cell) + 10)
        for col, size in enumerate(widths):
            self.variables.column(col, width=size, minwidth=size)
        self.variables.xview_moveto(0)
        self.variables.yview_moveto(0)

    def _show_line(self, event: tk.Event) -> None:
        if self.page is None:
            return
        text = self.viewer.text
        row = int(text.index(f"@{event.x},{event.y}").split(".")[0])
        bounds = text.dlineinfo(f"{row}.0")
        if not bounds or event.y >= bounds[1] + bounds[3]:
            return  # A click below the last line also maps to that line.
        line = self.page.lines[row - 1]
        uses = ", ".join(f"{name} {self.values[name]}" for name in line.names)
        self.uses.configure(text=f"Line {line.number} uses: {uses or 'no variables'}")

    def _highlight(self, event: tk.Event) -> None:
        if self.page is None:
            return
        text = self.viewer.text
        text.tag_remove("variable", "1.0", "end")
        for selected in self.variables.selection():
            var = self.page.variables[int(selected)]
            word = re.compile(rf"\b{re.escape(var.name)}\b", re.I | re.ASCII)
            # Only search lines the reader identifies as uses, never unrelated prose.
            for number in var.lines:
                row = number - self.page.line + 1
                for match in word.finditer(text.get(f"{row}.0", f"{row}.end")):
                    text.tag_add("variable", f"{row}.0+{match.start()}c", f"{row}.0+{match.end()}c")
