"""Stats report options and background builds for one game."""

from __future__ import annotations

import sys
import tkinter as tk
import traceback
from collections import Counter
from dataclasses import replace
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import ttk
from typing import TYPE_CHECKING

from . import statcli
from .backups import Backup, scan_backups
from .gui_common import WINDOW_CLASS, CheckBox, shortcut
from .text_viewer import TextViewer

if TYPE_CHECKING:
    from .gui import App

STATS_POLL_MS = 50


def _build_stats(
    inputs: statcli.Inputs, show_all: bool, results: SimpleQueue[tuple[bool, str]]
) -> None:
    """Worker thread: puts (True, report) or (False, error text). Only the Tk thread
    shows them."""
    try:
        results.put((True, statcli.report_text(inputs, show_all=show_all)))
    except statcli.REPORT_ERRORS as e:
        results.put((False, str(e)))
    except Exception:  # a bug: keep its traceback
        trace = traceback.format_exc()
        results.put((False, trace))
        print(trace, file=sys.stderr)


class StatsWindow(tk.Toplevel):
    def __init__(self, app: App, backup: Backup | None = None):
        super().__init__(app.root, class_=WINDOW_CLASS)
        self.game = app.game
        self._live = statcli.game_inputs(self.game, app.games_dir)
        self._backup_root = app.backup_root
        self._log = app.log
        self._poll_id: str | None = None
        self.title(f"Stats – {self.game.name}")

        options = ttk.Frame(self, padding=(10, 6, 10, 0))
        options.pack(fill="x")
        options.columnconfigure(1, weight=1)
        ttk.Label(options, text="Read from (--save-dir)").grid(row=0, column=0)
        self.source = ttk.Combobox(options, state="readonly", postcommand=self._refresh_sources)
        self.source.grid(row=0, column=1, sticky="ew", padx=8)
        self._set_sources(list(app.backups.values()), backup)
        self.source.bind("<<ComboboxSelected>>", self._build)
        self.show_all = CheckBox(
            options, text="Show text and true/false (--all)", command=self._build
        )
        self.show_all.grid(row=0, column=2)
        self.viewer = TextViewer(self)
        self.viewer.pack(fill="both", expand=True)
        self.viewer.text.focus_set()
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<F5>", shortcut(self.refresh))
        self._build()

    def _set_sources(self, backups: list[Backup], selected: Backup | None) -> None:
        # Keep a deleted or pruned selection so a refresh reports the missing
        # save folder instead of silently showing the live save.
        if selected and selected.id not in {b.id for b in backups}:
            backups.append(selected)
        ids = [b.id for b in backups]
        self._sources = [None, *backups]
        names = [f"{b.describe()} ({b.kind.capitalize()})" for b in backups]
        # Two backups can have the same timestamp, label and kind. Tk looks
        # up the selected index by its displayed string.
        counts = Counter(names)
        labels = [
            f"{name} [{b.id}]" if counts[name] > 1 else name
            for name, b in zip(names, backups, strict=True)
        ]
        self.source.configure(values=["Live saves", *labels])
        self.source.current(ids.index(selected.id) + 1 if selected else 0)

    def _refresh_sources(self) -> None:
        selected = self._sources[self.source.current()]
        try:
            scan = scan_backups(self.game, self._backup_root)
        except OSError as e:
            # The list is read each time it opens; log a lasting failure once.
            self._log.problem(self.game, "stats sources", f"Cannot list backups: {e}")
            return
        self._log.success(self.game, "stats sources", "Backups can be listed again.")
        self._set_sources(scan.backups, selected)

    def refresh(self) -> None:
        self._refresh_sources()
        self._build()

    def _build(self, event: tk.Event | None = None) -> None:
        # Only poll the newest request. Older workers have their own queues
        # and cannot replace a report after the user changes either option.
        replacing = self._poll_id is not None
        if replacing:
            self.master.after_cancel(self._poll_id)
        backup = self._sources[self.source.current()]
        inputs = replace(self._live, save_dir=backup.files_dir) if backup else self._live
        show_all = self.show_all.checked
        self.viewer.set_text(f"Building stats for {self.game.name}…")
        results: SimpleQueue[tuple[bool, str]] = SimpleQueue()
        worker = Thread(target=_build_stats, args=(inputs, show_all, results), daemon=True)
        worker.start()
        if not replacing:  # The log already shows the build this one replaces.
            self._log.write(self.game, "Building stats…")
        self._poll_id = self.master.after(STATS_POLL_MS, self._check_stats, results, worker)

    def _check_stats(self, results: SimpleQueue[tuple[bool, str]], worker: Thread) -> None:
        if worker.is_alive():
            self._poll_id = self.master.after(STATS_POLL_MS, self._check_stats, results, worker)
            return
        self._poll_id = None
        try:
            ok, text = results.get_nowait()
        except Empty:
            ok, text = False, "The report stopped without a result."

        if ok:
            self._log.write(self.game, "Stats report ready.")
            sections = statcli.report_sections(text)
        else:
            text = f"Cannot show stats for {self.game.name}: {text}"
            self._log.write(self.game, text, error=True)
            sections = []
        if self.winfo_exists():
            self.viewer.set_text(text, sections)
