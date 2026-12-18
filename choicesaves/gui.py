"""Tkinter window. All save logic lives in the other modules; this only calls them."""

from __future__ import annotations

import argparse
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from tkinter import messagebox, ttk

from . import config as config_mod
from . import prefs, statcli
from .activity_log import ActivityLog
from .backup_list import BackupList
from .backups import (
    AUTO_KEEP,
    AutoBackupResult,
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
from .dialogs import ConfirmationDialog, backup_details, restore_advice
from .edit_dialog import EditDialog
from .editor import EditError, load_for_edit
from .gamecheck import PROC, running_executables
from .gui_common import (
    WINDOW_CLASS,
    auto_remaining,
    chapter_description,
    reveal,
    scroll_canvas,
    wheel_scrolls,
)
from .page_window import PageWindow
from .restore import RestoreError, restore
from .shortcuts import BackupAction, BackupMenu, bind_shortcuts
from .stats_window import StatsWindow

ICON_DIR = Path(__file__).with_name("icons")
POLL_MS = 2000
# Which backups each list filter shows. Kept is every backup the app never prunes.
FILTERS = {
    "All": lambda b: True,
    "Kept": lambda b: b.kind != "auto",
    "Auto": lambda b: b.kind == "auto",
}
# Sidebar status line for each running state and for a failed auto backup: text and colour.
STATES = {
    "running": ("● Running", "darkgreen"),
    "stopped": ("Not running", "gray35"),
    "unknown": ("⚠ Cannot tell if running", "firebrick"),
    "failed": ("⚠ Auto backup failed", "firebrick"),
}


@dataclass(eq=False)
class GameWatch:
    """One game's running state and auto backup progress, kept whichever game the
    window shows, so switching games never drops a pending auto backup."""

    state: str = "unknown"  # running / stopped / unknown
    blocked: str = ""  # why Restore is blocked, empty when the game is stopped
    previous: Files | None = None  # save folder at the last poll while running
    done: Files | None = None  # save folder last backed up or found held
    ran: bool = False  # seen running, and its quit backup is not done yet
    new: int = 0  # auto backups made while the window showed another game
    failed: bool = False  # the last auto backup failed

    @property
    def uses_files(self) -> bool:
        """The next poll needs the save files: the game runs, or it has quit and still
        owes its quit backup."""
        return self.state == "running" or (self.ran and self.state == "stopped")

    def poll(self, files: Files | None, back_up: Callable[[Files], bool]) -> None:
        """Pass the save files to back_up once they have settled or the game has quit.
        `files` is None when the folder cannot be read; back_up returns False when it
        fails, so the next poll tries again."""
        running = self.state == "running"
        # A failed running check ("unknown") neither starts nor ends a game.
        game_quit = self.ran and self.state == "stopped"
        previous, self.previous = self.previous, files if running else None
        # The game has finished writing once the folder reads the same at two polls in a
        # row, or as soon as it has quit. Each settled folder is handled once, so a backup
        # the user deletes is not made again until the files change.
        settled = (running and files == previous) or game_quit
        if settled and files and files != self.done:
            self.failed = not back_up(files)
            if not self.failed:
                self.done = files
        if running:
            self.ran = True
        elif game_quit and files is not None and (not files or files == self.done):
            self.ran = False  # otherwise the next poll tries the quit backup again


class App:
    def __init__(
        self,
        root: tk.Tk,
        games: list[GameConfig],
        backup_root: Path | None = None,
        proc_root: Path = PROC,
        last_game_file: Path | None = None,
        games_dir: Path = config_mod.GAMES_DIR,
        sidebar_icon: tk.PhotoImage | None = None,
    ):
        self.root = root
        self.sidebar_icon = sidebar_icon
        self.games = games
        self.games_dir = games_dir
        self.backup_root = backup_root or config_mod.backup_root()
        self.proc_root = proc_root
        self.last_game_file = last_game_file or prefs.last_game_path()
        self.backups: dict[str, Backup] = {}
        self.watches = [GameWatch() for _ in games]
        self._live_matches: set[str] = set()
        self._label_backup: Backup | None = None
        self._skip_page_warning = False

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
        for kind in FILTERS:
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
        self.restore_btn = ttk.Button(buttons, width=-1)
        self.keep_btn = ttk.Button(buttons, width=-1)
        self.edit_btn = ttk.Button(buttons, width=-1)
        self.page_btn = ttk.Button(buttons, width=-1)
        self.delete_btn = ttk.Button(buttons, width=-1)
        self.backup_actions = (
            BackupAction(
                "Restore…",
                self.on_restore,
                "Ctrl+R",
                self.restore_btn,
                enabled=lambda b: self.game_state == "stopped",
                default=True,
                explain_blocked=True,
            ),
            BackupAction(
                "Keep", self.on_keep, "Ctrl+K", self.keep_btn, enabled=lambda b: b.kind == "auto"
            ),
            BackupAction("Edit label", self.edit_label, "F2", self.label_entry),
            BackupAction("Edit stats…", self.on_edit, "Ctrl+E", self.edit_btn),
            BackupAction("Current page…", self.on_page, "Ctrl+P", self.page_btn),
            BackupAction("Stats for this backup…", self.on_backup_stats),
            BackupAction("Delete…", self.on_delete, "Delete", self.delete_btn, separate=True),
        )
        for action in self.backup_actions:
            if isinstance(action.widget, ttk.Button):
                action.widget.configure(text=action.caption, command=action.command)
                if action.separate:
                    action.widget.pack(side="right")
                else:
                    action.widget.pack(side="left", padx=(0, 6))

        self.restore_hint = ttk.Label(panel, wraplength=530)
        self.restore_hint.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        for line in (self.backup_info, self.restore_hint):
            line.bind("<Configure>", lambda e: e.widget.configure(wraplength=e.width))

    def _build_sidebar(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent)
        panel.grid(row=0, column=0, sticky="ns")
        panel.rowconfigure(1, weight=1)
        # Without an image, the label shows only its text.
        ttk.Label(
            panel, text="Games", style="Heading.TLabel", image=self.sidebar_icon, compound="left"
        ).grid(row=0, column=0, sticky="w", padx=8, pady=4 if self.sidebar_icon else 10)
        # Extra game configs or larger system fonts can exceed the available height.
        canvas = self.sidebar_canvas = scroll_canvas(panel, width=190)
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
        wheel_scrolls(canvas, [sidebar, *self.game_buttons, *self.game_statuses])

    def _reveal_game(self, index: int) -> None:
        button, status = self.game_buttons[index], self.game_statuses[index]
        bottom = status.winfo_y() + status.winfo_height()
        reveal(self.sidebar_canvas, button.winfo_y(), bottom, button.master.winfo_height())

    def _move_game(self, index: int) -> str:
        if 0 <= index < len(self.games):
            self.game_buttons[index].invoke()
        return "break"

    # ---- dialogs (wrapped so tests can replace them)

    def confirm_restore(self, backup: Backup, reason: str) -> bool | None:
        dialog = ConfirmationDialog(
            self.root,
            title="Restore backup",
            question=f"Replace the saves of {self.game.name} with this backup?",
            details=(*backup_details(backup), f"Save folder: {self.folder_path.get()}"),
            explanation=reason,
            checkbox="Back up the current saves first (Pre-restore backup)",
            buttons=("Restore", "Cancel"),
            focus="Restore",
        )
        return dialog.checked if dialog.result == "Restore" else None

    def confirm_delete(self, backup: Backup) -> bool:
        dialog = ConfirmationDialog(
            self.root,
            title="Delete backup",
            question="Delete this backup?",
            details=backup_details(backup),
            explanation="This cannot be undone.",
            buttons=("Delete", "Cancel"),
            focus="Cancel",
        )
        return dialog.result == "Delete"

    def confirm_page(self) -> bool:
        dialog = ConfirmationDialog(
            self.root,
            title="Spoiler warning",
            question="This window shows what each option on this save's page changes, and the "
            "game's own code from the page to the end of its scene.",
            explanation="It can reveal choices you have not seen yet, options the game hides "
            "from you, the stats they check and what they lead to.",
            checkbox="Don't ask again until Choice Saves closes",
            buttons=("Show the page", "Cancel"),
            focus="Show the page",
        )
        if dialog.result != "Show the page":
            return False
        self._skip_page_warning = dialog.checked
        return True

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

    @property
    def watch(self) -> GameWatch:
        return self.watches[self._selected_index]

    @property
    def game_state(self) -> str:
        """Whether the shown game runs: running, stopped or unknown."""
        return self.watch.state

    @property
    def restore_block_reason(self) -> str:
        """Why Restore is blocked for the shown game, empty when it is stopped."""
        return self.watch.blocked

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
        self.watch.new = 0  # the list now shows its new auto backups
        self.game_title.configure(text=self.game.name)
        self.folder_path.set(statcli.short(self.game.save_dir))
        self.folder_entry.xview_moveto(0)
        self.check_running()
        self.refresh()

    def on_game_selected(self, index: int) -> None:
        """The user picked a game in the list: show it and remember it for the next start."""
        self.game_buttons[index].focus_set()
        if index == self._selected_index:
            return  # Clicking the shown game again keeps its selection and scroll position.
        self.select_game(index)
        try:
            prefs.write_last_game(self.last_game_file, self.game.id)
        except OSError as e:
            self.log.write(self.game, f"Could not remember the selected game: {e}", error=True)

    def selected(self) -> Backup | None:
        sel = self.tree.selection()
        return self.backups.get(sel[0]) if sel else None

    def select_row(self, row: str) -> None:
        self.tree.focus_set()
        self.tree.focus(row)
        self.tree.selection_set(row)
        # Mouse actions run before the queued TreeviewSelect event.
        self._update_panel()

    def edit_label(self) -> None:
        if self.selected() is not None:
            self.label_entry.focus_set()
            self.label_entry.selection_range(0, tk.END)
            self.label_entry.icursor(tk.END)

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
        self._live_matches = self._live_ids(self._read_save_folder(self.game) if backups else None)
        for kind, shows in FILTERS.items():
            count = sum(map(shows, backups.values()))
            self.filter_buttons[kind].configure(text=f"{kind} {count}")
        self._show_backups(select)

    def _show_backups(self, select: str | None = None) -> None:
        # Only the view is filtered. Live detection and auto backups need the entire set.
        shows = FILTERS[self.filter_var.get()]
        if select in self.backups and not shows(self.backups[select]):
            # Back up now, Keep and Edit stats must reveal their result.
            self.filter_var.set("All")
            shows = FILTERS["All"]
        visible = [b for b in self.backups.values() if shows(b)]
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
        executables = [game.executable for game in self.games]
        try:
            running, errors = running_executables(executables, self.proc_root)
        except OSError as e:
            running, errors = set(), dict.fromkeys(executables, e)
        for game, watch in zip(self.games, self.watches, strict=True):
            error = errors.get(game.executable)
            if error is not None:
                watch.state = "unknown"
                watch.blocked = f"cannot tell whether {game.name} is running: {error}"
                self.log.problem(game, "running", watch.blocked[0].upper() + watch.blocked[1:])
            else:
                self.log.success(game, "running", "Running checks work again.")
                if game.executable in running:
                    watch.state = "running"
                    watch.blocked = f"{game.name} is running. Quit the game to restore."
                else:
                    watch.state, watch.blocked = "stopped", ""
        self._show_statuses()
        self._update_panel()

    def _show_statuses(self) -> None:
        """Draw each game's status line, and the window title."""
        for watch, status in zip(self.watches, self.game_statuses, strict=True):
            text, color = STATES["failed" if watch.failed else watch.state]
            if watch.new:
                text += f" · {watch.new} new"
            status.configure(text=text, foreground=color)
        # The warning shows on the taskbar while a game covers the window.
        warning = "⚠ " if any(watch.failed for watch in self.watches) else ""
        title = f"{warning}Choice Saves – {self.game.name}"
        if self.root.title() != title:  # Tk sends even an unchanged title to the window manager
            self.root.title(title)

    def _read_save_folder(self, game: GameConfig) -> Files | None:
        """The game's live save files, or None when they cannot be read. The game may be
        replacing files, so callers clear what depends on them and retry next poll."""
        try:
            files = read_save_dir(game)
        except (BackupError, OSError) as e:
            self.log.problem(game, "saves", f"Cannot read current saves: {e}")
            return None
        self.log.success(game, "saves", "The save folder can be read again.")
        return files

    def _live_ids(self, files: Files | None) -> set[str]:
        return matching_backup_ids(files, self.backups.values()) if files else set()

    def _update_live_matches(self, files: Files | None) -> None:
        matches = self._live_ids(files)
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
        for index, (game, watch) in enumerate(zip(self.games, self.watches, strict=True)):
            shown = index == self._selected_index
            # A hidden game's folder is read only when its poll needs it, and a missing one
            # is not an error: a game may run before it has saved.
            if shown or (watch.uses_files and game.save_dir.is_dir()):
                files = self._read_save_folder(game)
            else:
                files = None
            if shown:
                self._update_live_matches(files)
            watch.poll(files, partial(self._auto_backup, index))
        self._show_statuses()

    def _auto_backup(self, index: int, files: Files) -> bool:
        """Back up a game's live save files unless a backup already holds them. Returns
        False when it fails."""
        game = self.games[index]
        try:
            auto = create_auto_backup(game, files, root=self.backup_root)
            prune_error = None
        except PruneError as e:
            auto = AutoBackupResult(e.backup, created=True, deleted=[])
            prune_error = str(e)
        except (BackupError, OSError) as e:
            self.log.problem(game, "auto", f"Auto backup failed: {e}")
            return False
        if index == self._selected_index:
            # Refresh even when skipped: a backup the list did not show yet holds these files.
            self.refresh()
        elif auto.created:
            # The sidebar counts it until the game is shown. Pruning keeps only AUTO_KEEP.
            watch = self.watches[index]
            watch.new = min(watch.new + 1, AUTO_KEEP)
        self._show_in_following_windows(game, auto.backup)
        if not auto.created:
            # A skip also ends a failure: a backup holds the files.
            self.log.success(game, "auto", "Auto backups work again.")
            return True
        result = f"Created auto backup {auto.backup.describe()}."
        if auto.deleted:
            result += f" Deleted {len(auto.deleted)} older auto backup(s)."
        self.log.success(game, "auto", "Auto backups work again.", result)
        if prune_error:
            self.log.problem(game, "prune", prune_error)
        else:
            self.log.success(game, "prune", "Auto backup pruning works again.")
        return True

    def _show_in_following_windows(self, game: GameConfig, backup: Backup) -> None:
        """Show the backup that holds the game's live saves in the Current page windows
        that follow the game."""
        for window in self.root.winfo_children():
            if isinstance(window, PageWindow) and window.following and window.game == game:
                window.show_backup(backup)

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

        self.row_menu.update_actions(selected)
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
            renamed = rename_backup(self.game, backup, label, root=self.backup_root)
        except (BackupError, OSError) as e:
            self._reset_label()
            self.refresh()
            self._action_error("Rename failed", str(e))
            return False
        # Update the row in place so a pending click keeps its selection and focus.
        self._label_backup = self.backups[backup.id] = renamed
        self.tree.set(backup.id, "label", renamed.label)
        self.label_var.set(renamed.label)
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
        StatsWindow(self)

    def on_backup_stats(self) -> None:
        backup = self._backup_for_action()
        if backup is not None:
            StatsWindow(self, backup)

    def on_page(self) -> None:
        backup = self._backup_for_action()
        if backup is None:
            return
        following = backup.id in self._live_matches
        if self._skip_page_warning or self.confirm_page():
            # The watcher keeps running while the spoiler warning is open, so a newer
            # backup may hold the live saves now. The newest one comes first.
            if following and backup.id not in self._live_matches:
                live = (b for b in self.backups.values() if b.id in self._live_matches)
                backup = next(live, backup)
            PageWindow(self, backup, following=following)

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
        reason = restore_advice(self.game, self.backup_root)
        take_pre = self.confirm_restore(b, reason)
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
        self._show_in_following_windows(self.game, b)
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
            message += (
                f" The save folder had no {self.game.name} saves, "
                "so no pre-restore backup was taken."
            )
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


def _set_window_icons(root: tk.Tk) -> tk.PhotoImage | None:
    """Set the default icon of every window and return the small icon for the sidebar."""
    icons = {}
    for size in (256, 64, 32):
        try:
            icons[size] = tk.PhotoImage(master=root, file=ICON_DIR / f"choice-saves-{size}.png")
        except tk.TclError:
            pass  # A missing or unreadable size should not prevent startup.
    if icons:
        root.iconphoto(True, *icons.values())
    return icons.get(32)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="choice-saves", description=__doc__)
    parser.add_argument(
        "--games-dir", type=Path, default=config_mod.GAMES_DIR, help="folder with game configs"
    )
    args = parser.parse_args(argv)
    root = tk.Tk(className=WINDOW_CLASS)
    sidebar_icon = _set_window_icons(root)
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
    App(root, games, games_dir=args.games_dir, sidebar_icon=sidebar_icon)
    root.mainloop()
    return 0
