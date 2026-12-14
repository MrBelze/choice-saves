"""Tkinter window. All save logic lives in the other modules; this only calls them."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkfont
import traceback
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import messagebox, ttk

from . import config as config_mod
from . import prefs, statcli
from .activity_log import ActivityLog
from .backup_list import BackupList
from .backups import (
    Backup,
    BackupError,
    Files,
    PruneError,
    Scan,
    create_auto_backup,
    create_backup,
    delete_backup,
    keep_backup,
    matching_backup_ids,
    read_save_dir,
    rename_backup,
    scan_backups,
)
from .config import ConfigError, GameConfig, installed_games, load_games
from .dialogs import BackupDialog, restore_advice
from .edit_dialog import EditDialog
from .editor import EditError, load_for_edit
from .gamecheck import PROC, GameCheckError, is_running
from .gui_common import auto_remaining, chapter_description
from .restore import RestoreError, restore
from .shortcuts import BackupMenu, bind_shortcuts

POLL_MS = 2000
STATS_POLL_MS = 50


def _build_stats(inputs: statcli.Inputs, results: SimpleQueue[tuple[bool, str]]) -> None:
    """Worker thread: puts (True, report) or (False, error text). Only the Tk thread
    shows them."""
    try:
        results.put((True, statcli.report_text(inputs)))
    except statcli.REPORT_ERRORS as e:
        results.put((False, str(e)))
    except Exception:  # a bug: keep its traceback
        trace = traceback.format_exc()
        results.put((False, trace))
        print(trace, file=sys.stderr)


def _enable(widget: ttk.Widget, on: bool) -> None:
    widget.state(["!disabled"] if on else ["disabled"])


class App:
    def __init__(
        self,
        root: tk.Tk,
        games: list[GameConfig],
        backup_root: Path | None = None,
        proc_root: Path = PROC,
        last_game_file: Path | None = None,
        games_dir: Path = config_mod.GAMES_DIR,
    ):
        self.root = root
        self.games = games
        self.games_dir = games_dir
        self.backup_root = backup_root or config_mod.backup_root()
        self.proc_root = proc_root
        self.last_game_file = last_game_file or prefs.last_game_path()
        self.backups: dict[str, Backup] = {}
        self.game_state = "unknown"  # running / stopped / unknown
        self._live_matches: set[str] = set()
        self._label_backup: Backup | None = None
        self._auto_previous: Files | None = None  # save folder at the last poll while running
        self._auto_done: Files | None = None  # save folder last backed up or found held
        self._game_ran = False  # seen running, and its quit backup is not done yet

        root.geometry("900x560")
        root.minsize(760, 440)
        self._build()
        self.select_game(self._start_index())
        self.tree.focus_set()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._poll_id = self.root.after(POLL_MS, self._poll)

    # ---- layout

    def _build(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        font = tkfont.nametofont("TkDefaultFont")
        self.heading_font = font.copy()
        self.heading_font.configure(weight="bold")
        style.configure("Heading.TLabel", font=self.heading_font)
        style.configure("Treeview.Heading", font=self.heading_font)
        style.configure("Treeview", rowheight=font.metrics("linespace") + 8)
        style.configure("Game.Toolbutton", anchor="w", wraplength=168, padding=(7, 4))
        style.map(
            "Game.Toolbutton",
            background=[("selected", "#305b80")],
            foreground=[("selected", "white")],
        )

        panes = ttk.Panedwindow(self.root, orient="vertical")
        panes.pack(fill="both", expand=True)
        upper = ttk.Frame(panes)
        panes.add(upper, weight=1)
        upper.columnconfigure(1, weight=1)
        upper.rowconfigure(0, weight=1)
        self._build_sidebar(upper)
        main = ttk.Frame(upper, padding=8)
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        top = ttk.Frame(main)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        self.game_title = ttk.Label(top, style="Heading.TLabel", wraplength=295)
        self.game_title.grid(row=0, column=0, sticky="w")
        self.backup_btn = ttk.Button(top, text="Back up now", command=self.on_backup)
        self.backup_btn.grid(row=0, column=1, padx=6)
        self.stats_btn = ttk.Button(top, text="Stats…", command=self.on_stats)
        self.stats_btn.grid(row=0, column=2)

        folder_row = ttk.Frame(main)
        folder_row.grid(row=1, column=0, sticky="ew", pady=8)
        folder_row.columnconfigure(1, weight=1)
        ttk.Label(folder_row, text="Save folder").grid(row=0, column=0)
        self.folder_path = tk.StringVar()
        self.folder_entry = ttk.Entry(folder_row, textvariable=self.folder_path, state="readonly")
        self.folder_entry.grid(row=0, column=1, sticky="ew", padx=6)
        self.open_btn = ttk.Button(folder_row, text="Open save file", command=self.on_open_save)
        self.open_btn.grid(row=0, column=2)
        self.refresh_btn = ttk.Button(folder_row, text="Refresh", width=-1, command=self.refresh)
        self.refresh_btn.grid(row=0, column=3, padx=(6, 0))

        filters = ttk.Frame(main)
        filters.grid(row=2, column=0, sticky="w", pady=(0, 6))
        ttk.Label(filters, text="Show").pack(side="left", padx=(0, 6))
        self.filter_var = tk.StringVar(value="All")
        self.filter_buttons = {}
        for kind in ("All", "Kept", "Auto"):
            button = ttk.Radiobutton(
                filters,
                variable=self.filter_var,
                value=kind,
                style="Toolbutton",
                command=self._change_filter,
            )
            button.pack(side="left", padx=(0, 4))
            self.filter_buttons[kind] = button

        mid = ttk.Frame(main)
        mid.grid(row=3, column=0, sticky="nsew")
        self.tree = BackupList(mid, self.heading_font)
        scroll = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_panel())

        self._build_panel(main)

        self.log = ActivityLog(panes)
        panes.add(self.log, weight=0)
        self.row_menu = BackupMenu(self)
        bind_shortcuts(self)

    def _build_panel(self, main: ttk.Frame) -> None:
        panel = ttk.Frame(main)
        panel.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="Label").grid(row=0, column=0, padx=(0, 6))
        self.label_var = tk.StringVar()
        self.label_entry = ttk.Entry(panel, textvariable=self.label_var)
        self.label_entry.grid(row=0, column=1, sticky="ew")
        for event in ("<Return>", "<KP_Enter>", "<FocusOut>"):
            self.label_entry.bind(event, lambda e: self._save_label())
        self.label_entry.bind("<Escape>", lambda e: self._reset_label())

        self.backup_info = ttk.Label(panel, wraplength=530)
        self.backup_info.grid(row=1, column=0, columnspan=2, sticky="ew", pady=4)
        buttons = ttk.Frame(panel)
        buttons.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.restore_btn = ttk.Button(buttons, text="Restore…", width=-1, command=self.on_restore)
        self.keep_btn = ttk.Button(buttons, text="Keep", width=-1, command=self.on_keep)
        self.edit_btn = ttk.Button(buttons, text="Edit stats…", width=-1, command=self.on_edit)
        self.delete_btn = ttk.Button(buttons, text="Delete…", width=-1, command=self.on_delete)
        for widget in (self.restore_btn, self.keep_btn, self.edit_btn):
            widget.pack(side="left", padx=(0, 6))
        self.delete_btn.pack(side="right")

        self.restore_hint = ttk.Label(panel, wraplength=530)
        self.restore_hint.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        for line in (self.backup_info, self.restore_hint):
            line.bind("<Configure>", lambda e: e.widget.configure(wraplength=e.width))

    def _build_sidebar(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent)
        panel.grid(row=0, column=0, sticky="ns")
        panel.rowconfigure(1, weight=1)
        ttk.Label(panel, text="Games", style="Heading.TLabel").grid(
            row=0, column=0, sticky="w", padx=8, pady=10
        )
        # Extra game configs or larger system fonts can exceed the available height.
        canvas = self.sidebar_canvas = tk.Canvas(
            panel,
            width=190,
            height=1,
            highlightthickness=0,
            background=ttk.Style().lookup("TFrame", "background"),
        )
        canvas.grid(row=1, column=0, sticky="ns")
        canvas.bind("<Map>", lambda e: canvas.after_idle(self._reveal_game, self._selected_index))
        scroll = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
        scroll.grid(row=1, column=1, sticky="ns")

        def update_scroll(first: str, last: str) -> None:
            scroll.set(first, last)
            if float(first) == 0 and float(last) == 1:
                scroll.grid_remove()
            else:
                scroll.grid()

        canvas.configure(yscrollcommand=update_scroll)
        sidebar = ttk.Frame(canvas)
        canvas.create_window(0, 0, window=sidebar, anchor="nw", width=190)
        sidebar.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        sidebar.columnconfigure(0, weight=1)
        self.game_index = tk.IntVar()
        self.game_buttons = []
        self.game_statuses = []
        for i, game in enumerate(self.games):
            button = ttk.Radiobutton(
                sidebar,
                text=game.name,
                style="Game.Toolbutton",
                variable=self.game_index,
                value=i,
                command=lambda index=i: self.on_game_selected(index),
            )
            button.grid(row=2 * i, column=0, sticky="ew", padx=3)
            button.bind("<FocusIn>", lambda e, index=i: self._reveal_game(index))
            button.bind("<Up>", lambda e, index=i: self._move_game(index - 1))
            button.bind("<Down>", lambda e, index=i: self._move_game(index + 1))
            status = ttk.Label(sidebar, wraplength=172)
            status.grid(row=2 * i + 1, column=0, sticky="w", padx=9, pady=(0, 7))
            status.bind("<Button-1>", lambda e, b=button: b.invoke())
            self.game_buttons.append(button)
            self.game_statuses.append(status)

    def _reveal_game(self, index: int) -> None:
        canvas = self.sidebar_canvas
        button = self.game_buttons[index]
        status = self.game_statuses[index]
        top = button.winfo_y()
        bottom = status.winfo_y() + status.winfo_height()
        height = button.master.winfo_height()
        if top < canvas.canvasy(0):
            canvas.yview_moveto(top / height)
        elif bottom > canvas.canvasy(canvas.winfo_height()):
            canvas.yview_moveto((bottom - canvas.winfo_height()) / height)

    def _move_game(self, index: int) -> str:
        if 0 <= index < len(self.games):
            self.game_buttons[index].invoke()
        return "break"

    # ---- dialogs (wrapped so tests can replace them)

    def confirm_restore(self, backup: Backup, reason: str, default: bool) -> bool | None:
        return BackupDialog(
            self.root,
            backup,
            action="Restore",
            question=f"Replace the saves of {self.game.name} with this backup?",
            folder=self.folder_path.get(),
            explanation=reason,
            pre_restore=default,
        ).result

    def confirm_delete(self, backup: Backup) -> bool:
        dialog = BackupDialog(
            self.root,
            backup,
            action="Delete",
            question="Delete this backup?",
            explanation="This cannot be undone.",
        )
        return dialog.result is True

    def error(self, title: str, message: str) -> None:
        messagebox.showerror(title, message, parent=self.root)

    def open_path(self, path: Path) -> None:
        """Open a file in the desktop's default app, without waiting for it."""
        subprocess.Popen(
            ["xdg-open", str(path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    # ---- state

    @property
    def game(self) -> GameConfig:
        return self.games[self._selected_index]

    def _start_index(self) -> int:
        """The game picked last time, else the first. It may no longer be installed."""
        last = prefs.read_last_game(self.last_game_file)
        ids = [g.id for g in self.games]
        return ids.index(last) if last in ids else 0

    def select_game(self, index: int) -> None:
        # Save while the original game still owns the field, even if IDs coincide.
        self._save_label()
        self.tree.selection_remove(*self.tree.selection())
        self.tree.yview_moveto(0)
        self._selected_index = index
        self.game_index.set(index)
        self.root.title(f"Choice Saves – {self.game.name}")
        self.game_title.configure(text=self.game.name)
        folder = self.game.save_dir
        home = Path.home()
        if folder.is_relative_to(home):
            folder = Path("~") / folder.relative_to(home)
        self.folder_path.set(str(folder))
        self.folder_entry.xview_moveto(0)
        self._auto_previous = self._auto_done = None
        self._game_ran = False
        self.check_running()
        self.refresh()

    def on_game_selected(self, index: int) -> None:
        """The user picked a game in the list: show it and remember it for the next start."""
        self.game_buttons[index].focus_set()
        if index == self._selected_index:
            return  # Keep a pending quit backup when the current game is clicked again.
        self.select_game(index)
        try:
            prefs.write_last_game(self.last_game_file, self.game.id)
        except OSError as e:
            self.log.write(self.game, f"Could not remember the selected game: {e}", error=True)

    def selected(self) -> Backup | None:
        sel = self.tree.selection()
        return self.backups.get(sel[0]) if sel else None

    def _action_error(self, title: str, message: str) -> None:
        self.log.write(self.game, f"{title}: {message}", error=True)
        self.error(title, message)

    def refresh(self, select: str | None = None) -> None:
        try:
            scan = scan_backups(self.game, self.backup_root)
        except OSError as e:
            scan = Scan(backups=[], problems=[str(e)])
        backups = {b.id: b for b in scan.backups}
        if scan.problems:
            details = " | ".join(scan.problems)
            self.log.problem(
                self.game, "scan", f"{len(scan.problems)} folder(s) could not be read: {details}"
            )
            # Preserve a draft if the scan couldn't read its backup.
            if self._label_changed() and self._label_backup.id not in backups:
                return
        else:
            self.log.success(self.game, "scan", "Backup folders can be read again.")
        self.backups = backups
        files = self._read_save_folder() if backups else None
        self._live_matches = matching_backup_ids(files, backups.values()) if files else set()
        auto = sum(b.kind == "auto" for b in backups.values())
        counts = {"All": len(backups), "Kept": len(backups) - auto, "Auto": auto}
        for kind, count in counts.items():
            self.filter_buttons[kind].configure(text=f"{kind} {count}")
        self._show_backups(select)

    def _show_backups(self, select: str | None = None) -> None:
        # Only the view is filtered. Live detection and auto backups need the entire set.
        kind = self.filter_var.get()
        visible = list(self.backups.values())
        if kind != "All":
            want_auto = kind == "Auto"
            filtered = [b for b in visible if (b.kind == "auto") == want_auto]
            if select in self.backups and self.backups[select] not in filtered:
                # Back up now, Keep and Edit stats must reveal their result.
                self.filter_var.set("All")
            else:
                visible = filtered
        self.tree.show_backups(visible, self._live_matches, select)
        self._update_panel()

    def _change_filter(self) -> None:
        self._save_label()
        self._show_backups()

    def select_live(self) -> None:
        if not self._save_label():
            return
        matches = [key for key in self.backups if key in self._live_matches]
        if matches:
            target = next((key for key in matches if self.tree.exists(key)), matches[0])
            self._show_backups(target)
            self.tree.focus_set()
        else:
            self.log.write(self.game, "No live backup found.")

    def check_running(self) -> None:
        for i, game in enumerate(self.games):
            try:
                running = is_running(game.executable, self.proc_root)
            except (GameCheckError, OSError) as e:
                state, text, color = "unknown", "⚠ Cannot tell if running", "firebrick"
                reason = f"cannot tell whether {game.name} is running: {e}"
                self.log.problem(
                    game, "running", f"Cannot tell whether {game.name} is running: {e}"
                )
            else:
                self.log.success(game, "running", "Running checks work again.")
                if running:
                    state, text, color = "running", "● Running", "darkgreen"
                else:
                    state, text, color = "stopped", "Not running", "gray35"
                reason = f"{game.name} is running. Quit the game to restore." if running else ""
            self.game_statuses[i].configure(text=text, foreground=color)
            if i == self._selected_index:
                self.game_state = state
                self.restore_block_reason = reason
        self._update_panel()

    def _read_save_folder(self) -> Files | None:
        """The live save files, or None when they cannot be read. The game may be
        replacing files, so callers clear what depends on them and retry next poll."""
        try:
            files = read_save_dir(self.game)
        except (BackupError, OSError) as e:
            self.log.problem(self.game, "saves", f"Cannot read current saves: {e}")
            return None
        self.log.success(self.game, "saves", "The save folder can be read again.")
        return files

    def _update_live_matches(self, files: Files | None) -> None:
        matches = set() if files is None else matching_backup_ids(files, self.backups.values())
        for backup_id in matches ^ self._live_matches:
            if self.tree.exists(backup_id):
                self.tree.mark_live(self.backups[backup_id], backup_id in matches)
        self._live_matches = matches
        self._update_hint(self.selected())

    def _poll(self) -> None:
        # Schedule the next poll even after an error, so auto backups do not stop.
        self._poll_id = self.root.after(POLL_MS, self._poll)
        self.tree.update_dates(self.backups)
        self.check_running()
        running = self.game_state == "running"
        # A failed running check ("unknown") neither starts nor ends a game.
        game_quit = self._game_ran and self.game_state == "stopped"
        files = self._read_save_folder()
        self._update_live_matches(files)
        previous, self._auto_previous = self._auto_previous, files if running else None
        # The game has finished writing once the folder reads the same at two polls in a
        # row, or as soon as it has quit. Each settled folder is handled once, so a backup
        # the user deletes is not made again until the files change.
        settled = (running and files == previous) or game_quit
        if settled and files and files != self._auto_done:
            self._auto_backup(files)
        if running:
            self._game_ran = True
        elif game_quit and files is not None and (not files or files == self._auto_done):
            self._game_ran = False  # otherwise the next poll tries the quit backup again

    def _auto_backup(self, files: Files) -> None:
        """Back up the live save files unless a backup already holds them. After a
        failure, the next poll tries again."""
        if self._live_matches:
            self._auto_done = files
            return
        prune_error = None
        try:
            new, deleted = create_auto_backup(self.game, files, root=self.backup_root)
        except PruneError as e:
            new, deleted = e.backup, []
            prune_error = str(e)
        except (BackupError, OSError) as e:
            self.log.problem(self.game, "auto", f"Auto backup failed: {e}")
            return
        self._auto_done = files
        # Refresh even when skipped: a backup the list did not show yet holds these files.
        self.refresh()
        if new is None:
            return
        result = f"Created auto backup {new.describe()}."
        if deleted:
            result += f" Deleted {len(deleted)} older auto backup(s)."
        self.log.success(self.game, "auto", "Auto backups work again.", result)
        if prune_error:
            self.log.problem(self.game, "prune", prune_error)
        else:
            self.log.success(self.game, "prune", "Auto backup pruning works again.")

    def _update_panel(self) -> None:
        previous = self._label_backup
        selected = self.selected()
        if previous is not None and (selected is None or previous.path != selected.path):
            # Tree selection can change before the entry receives FocusOut.
            if not self._save_label():
                return  # The failed save already refreshed the panel.
        # A refresh must preserve a draft and its original metadata for the stale-write check.
        if selected != self._label_backup and not self._label_changed():
            self._label_backup = selected
            self._reset_label()

        has = selected is not None
        _enable(self.label_entry, has)
        _enable(self.keep_btn, has and selected.kind == "auto")
        _enable(self.delete_btn, has)
        _enable(self.edit_btn, has)
        _enable(self.restore_btn, has and self.game_state == "stopped")
        self.backup_info.configure(text=self._backup_info(selected) if selected else "")
        self._update_hint(selected)

    def _backup_info(self, backup: Backup) -> str:
        text = f"{backup.when} · {chapter_description(backup)} · {backup.kind.capitalize()}"
        if backup.kind == "auto":
            remaining = auto_remaining(backup, self.backups.values())
            text += f" · deleted after {remaining} unless you keep it"
        return text

    def _update_hint(self, backup: Backup | None) -> None:
        if self.restore_block_reason:
            text = f"Blocked: {self.restore_block_reason}"
        elif backup is None:
            text = "Select a backup to restore."
        elif backup.id in self._live_matches:
            text = "This backup is live: the save folder already holds these files."
        elif backup.kind == "edited":
            text = "Restore this backup to use the edited stats in the game."
        else:
            text = "Restore replaces the saves in the save folder with this backup."
        self.restore_hint.configure(
            text=text, foreground="firebrick" if self.restore_block_reason else "gray25"
        )

    def _label_changed(self) -> bool:
        return self._label_backup is not None and self.label_var.get() != self._label_backup.label

    def _reset_label(self) -> None:
        # Escape should show the latest saved text even after an external rename.
        if self._label_backup is not None:
            current = self.backups.get(self._label_backup.id)
            if current is not None and current.path == self._label_backup.path:
                self._label_backup = current
        self.label_var.set(self._label_backup.label if self._label_backup else "")
        self.label_entry.xview_moveto(0)

    def _save_label(self) -> bool:
        backup = self._label_backup
        if backup is None or not self._label_changed():
            return True
        label = self.label_var.get().strip()
        if label == backup.label:
            self._reset_label()
            return True
        try:
            rename_backup(self.game, backup, label, root=self.backup_root)
        except (BackupError, OSError) as e:
            self._reset_label()
            self.refresh()
            self._action_error("Rename failed", str(e))
            return False
        # Update the row in place so a pending click keeps its selection and focus.
        self._label_backup = self.backups[backup.id] = replace(backup, label=label)
        self.tree.set(backup.id, "label", label)
        self.label_var.set(label)
        self.log.write(self.game, f"Updated label for backup {backup.when}.")
        return True

    def _close(self) -> None:
        if self._save_label():
            self.root.destroy()

    def _backup_for_action(self) -> Backup | None:
        # A button can be invoked without first taking focus from the entry.
        return self.selected() if self._save_label() else None

    # ---- actions

    def on_stats(self) -> None:
        game = self.game
        inputs = statcli.game_inputs(game, self.games_dir)
        results: SimpleQueue[tuple[bool, str]] = SimpleQueue()
        worker = Thread(target=_build_stats, args=(inputs, results), daemon=True)
        worker.start()
        _enable(self.stats_btn, False)
        self.log.write(game, "Building stats…")
        self.root.after(STATS_POLL_MS, self._check_stats, game, results, worker)

    def _check_stats(
        self, game: GameConfig, results: SimpleQueue[tuple[bool, str]], worker: Thread
    ) -> None:
        try:
            ok, text = results.get_nowait()
        except Empty:
            if worker.is_alive():
                self.root.after(STATS_POLL_MS, self._check_stats, game, results, worker)
                return
            try:  # it may have finished just after the first look
                ok, text = results.get_nowait()
            except Empty:
                ok, text = False, "The report stopped without a result."

        _enable(self.stats_btn, True)
        if ok:
            self.log.write(game, "Stats report ready.")
        else:
            text = f"Cannot show stats for {game.name}: {text}"
            self.log.write(game, text, error=True)
        self._show_stats(game.name, text)

    def _show_stats(self, name: str, report: str) -> None:
        top = tk.Toplevel(self.root)
        top.title(f"Stats – {name}")
        top.rowconfigure(0, weight=1)
        top.columnconfigure(0, weight=1)
        text = tk.Text(top, font="TkFixedFont", wrap="none", width=110, height=32)
        vertical = ttk.Scrollbar(top, orient="vertical", command=text.yview)
        horizontal = ttk.Scrollbar(top, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        text.insert("1.0", report)
        text.configure(state="disabled")
        text.focus_set()
        top.bind("<Escape>", lambda e: top.destroy())

    def on_backup(self) -> None:
        if not self._save_label():
            return
        try:
            b = create_backup(self.game, root=self.backup_root)
        except (BackupError, OSError) as e:
            self._action_error("Backup failed", str(e))
            return
        self.refresh(select=b.id)
        self.label_entry.focus_set()
        self.log.write(
            self.game, f"Created and verified backup {b.describe()} ({len(b.files)} files)."
        )

    def on_keep(self) -> None:
        b = self._backup_for_action()
        if b is None:
            return
        try:
            keep_backup(self.game, b, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.refresh()
            self._action_error("Keep failed", str(e))
            return
        self.refresh(select=b.id)
        self.log.write(self.game, f"Kept backup {b.when} as a manual backup.")

    def on_edit(self) -> EditDialog | None:
        b = self._backup_for_action()
        if b is None:
            return None
        try:
            view = load_for_edit(self.game, b)
        except EditError as e:
            self._action_error("Cannot edit this backup", str(e))
            return None
        return EditDialog(self, view)

    def on_restore(self) -> None:
        b = self._backup_for_action()
        if b is None:
            return
        was_stopped = self.game_state == "stopped"
        self.check_running()
        if self.game_state != "stopped":
            self.log.write(self.game, f"Restore blocked: {self.restore_block_reason}", error=True)
            if was_stopped and self.game_state == "running":
                self.error("Restore blocked", self.restore_block_reason)
            return
        reason, default = restore_advice(self.game, self.backup_root)
        take_pre = self.confirm_restore(b, reason, default)
        if take_pre is None:
            return
        try:
            r = restore(
                self.game,
                b,
                pre_restore=take_pre,
                root=self.backup_root,
                proc_root=self.proc_root,
            )
        except RestoreError as e:
            self.refresh()
            self._action_error("Restore failed", str(e))
            return
        self.refresh(select=b.id)
        message = (
            f"Restored {b.describe()} and checked every file. "
            f"Written: {len(r.written)}, removed: {len(r.removed)}, "
            f"already identical: {len(r.unchanged)}."
        )
        if r.pre_restore is not None:
            message += (
                f" Your previous saves are in the Pre-restore backup {r.pre_restore.describe()}."
            )
        elif take_pre:
            message += " The save folder was empty, so no pre-restore backup was taken."
        self.log.write(self.game, message)

    def on_open_save(self) -> None:
        """Open the main save in the real save folder for hand edits. The app writes nothing."""
        path = self.game.save_dir / self.game.main_file
        if not path.is_file():
            self._action_error("Cannot open save file", f"Save file not found:\n{path}")
            return
        try:
            self.open_path(path)
        except OSError as e:
            self._action_error(
                "Cannot open save file", f"Could not start xdg-open for\n{path}\n\n{e}"
            )
            return
        self.log.write(
            self.game,
            f"Opened {path.name}. Save your changes while the game is closed, "
            "or it may overwrite them.",
        )

    def on_delete(self) -> None:
        b = self._backup_for_action()
        if b is None:
            return
        if not self.confirm_delete(b):
            return
        neighbor = None
        if self.tree.exists(b.id):
            neighbor = self.tree.next(b.id) or self.tree.prev(b.id) or None
        try:
            delete_backup(self.game, b, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.refresh()
            self._action_error("Delete failed", str(e))
            return
        self.refresh(select=neighbor)
        self.log.write(self.game, f"Deleted backup {b.describe()}.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="choice-saves", description=__doc__)
    parser.add_argument(
        "--games-dir", type=Path, default=config_mod.GAMES_DIR, help="folder with game configs"
    )
    args = parser.parse_args(argv)
    root = tk.Tk()
    try:
        supported = load_games(args.games_dir)
    except ConfigError as e:
        root.withdraw()
        messagebox.showerror("Choice Saves", f"Cannot load game configs:\n\n{e}")
        return 1
    games = installed_games(supported)
    if not games:
        root.withdraw()
        names = "\n".join(g.name for g in supported)
        messagebox.showerror(
            "Choice Saves", f"None of the supported games is installed on this PC:\n\n{names}"
        )
        return 1
    App(root, games, games_dir=args.games_dir)
    root.mainloop()
    return 0
