"""Tkinter window. All save logic lives in the other modules; this only calls them."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkfont
import traceback
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import messagebox, simpledialog, ttk

from . import config as config_mod
from . import prefs, statcli
from .backups import (
    Backup,
    BackupError,
    Files,
    PruneError,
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
from .editor import EditError, EditView, create_edited_backup, load_for_edit
from .gamecheck import PROC, GameCheckError, is_running
from .restore import RestoreError, restore
from .savefile import fmt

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
        self._auto_previous: Files | None = None  # save folder at the last poll while running
        self._auto_done: Files | None = None  # save folder last backed up or found held
        self._game_ran = False  # seen running, and its quit backup is not done yet
        self._stats_status = ""
        self._status_text = ""

        root.title("Choice Saves")
        root.minsize(720, 380)
        self._build()
        self.select_game(self._start_index())
        self._poll_id = self.root.after(POLL_MS, self._poll)

    # ---- layout

    def _build(self) -> None:
        pad = {"padx": 8, "pady": 4}
        top = ttk.Frame(self.root)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Game:").pack(side="left")
        self.game_box = ttk.Combobox(
            top, state="readonly", values=[g.name for g in self.games], width=30
        )
        self.game_box.pack(side="left", padx=(4, 12))
        self.game_box.bind("<<ComboboxSelected>>", lambda e: self.on_game_selected())
        self.stats_btn = ttk.Button(top, text="Stats…", command=self.on_stats)
        self.stats_btn.pack(side="right")
        self.running_label = ttk.Label(top, text="")
        self.running_label.pack(side="left")

        folder_row = ttk.Frame(self.root)
        folder_row.pack(fill="x", **pad)
        self.open_btn = ttk.Button(folder_row, text="Open save file", command=self.on_open_save)
        self.open_btn.pack(side="right")
        self.refresh_btn = ttk.Button(folder_row, text="Refresh", width=-1, command=self.refresh)
        self.refresh_btn.pack(side="right", padx=6)
        # width=1: long text is clipped instead of widening the window
        self.folder_label = ttk.Label(folder_row, text="", foreground="gray30", width=1)
        self.folder_label.pack(side="left", fill="x", expand=True)

        mid = ttk.Frame(self.root)
        mid.pack(fill="both", expand=True, **pad)
        cols = ("date", "label", "chapter", "kind", "live")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="browse")
        for col, title, width, stretch in (
            ("date", "Date", 160, False),
            ("label", "Label", 300, True),
            ("chapter", "Chapter", 70, False),
            ("kind", "Kind", 100, False),
            ("live", "Live", 55, False),
        ):
            self.tree.heading(col, text=title, anchor="w")
            self.tree.column(col, width=width, stretch=stretch, anchor="w")
        scroll = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_buttons())

        buttons = ttk.Frame(self.root)
        buttons.pack(fill="x", **pad)
        self.backup_btn = ttk.Button(buttons, text="Back up now", command=self.on_backup)
        self.keep_btn = ttk.Button(buttons, text="Keep", width=-1, command=self.on_keep)
        self.rename_btn = ttk.Button(buttons, text="Rename…", command=self.on_rename)
        self.edit_btn = ttk.Button(buttons, text="Edit stats…", command=self.on_edit)
        self.restore_btn = ttk.Button(buttons, text="Restore…", command=self.on_restore)
        self.delete_btn = ttk.Button(buttons, text="Delete…", command=self.on_delete)
        # off at every start: pre-restore backups are opt-in
        self.pre_restore_var = tk.BooleanVar(value=False)
        self.pre_restore_box = ttk.Checkbutton(
            buttons, text="Back up current saves first", variable=self.pre_restore_var
        )
        for b in (
            self.backup_btn,
            self.keep_btn,
            self.rename_btn,
            self.edit_btn,
            self.restore_btn,
            self.pre_restore_box,
            self.delete_btn,
        ):
            b.pack(side="left", padx=(0, 6))

        self.status = ttk.Label(self.root, text="", anchor="w", relief="sunken", width=1)
        self.status.pack(fill="x", side="bottom")

    # ---- dialogs (wrapped so tests can replace them)

    def ask_label(self) -> str | None:
        return simpledialog.askstring("Back up now", "Label (optional):", parent=self.root)

    def ask_rename(self, label: str) -> str | None:
        return simpledialog.askstring(
            "Rename backup", "Label (optional):", initialvalue=label, parent=self.root
        )

    def confirm(self, title: str, message: str) -> bool:
        return messagebox.askyesno(title, message, parent=self.root, icon="warning")

    def info(self, title: str, message: str) -> None:
        messagebox.showinfo(title, message, parent=self.root)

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
        return self.games[self.game_box.current()]

    def _start_index(self) -> int:
        """The game picked last time, else the first. It may no longer be installed."""
        last = prefs.read_last_game(self.last_game_file)
        ids = [g.id for g in self.games]
        return ids.index(last) if last in ids else 0

    def select_game(self, index: int) -> None:
        self.game_box.current(index)
        self.folder_label.config(text=f"Save folder: {self.game.save_dir}")
        self._auto_previous = self._auto_done = None
        self._game_ran = False
        self.check_running()
        self.refresh()

    def on_game_selected(self) -> None:
        """The user picked a game in the list: show it and remember it for the next start."""
        self.select_game(self.game_box.current())
        try:
            prefs.write_last_game(self.last_game_file, self.game.id)
        except OSError as e:
            self.set_status(f"Could not remember the selected game: {e}")

    def selected(self) -> Backup | None:
        sel = self.tree.selection()
        return self.backups.get(sel[0]) if sel else None

    def set_status(self, text: str) -> None:
        self._status_text = text
        self.status.config(text="  ".join(filter(None, (self._stats_status, text))))

    def refresh(self, select: str | None = None) -> None:
        keep = select or (self.selected().id if self.selected() else None)
        scan = scan_backups(self.game, self.backup_root)
        self.backups = {b.id: b for b in scan.backups}
        self.tree.delete(*self.tree.get_children())
        for b in scan.backups:
            self.tree.insert(
                "",
                "end",
                iid=b.id,
                values=(b.when, b.label, _chapter(b), b.kind.capitalize(), ""),
            )
        self._live_matches.clear()
        if self.backups:
            self._update_live_matches(self._read_save_folder())
        if keep in self.backups:
            self.tree.selection_set(keep)
            self.tree.see(keep)
        # Always set, so a problem of another game or one fixed since does not linger.
        # Actions that report a result set the status after their refresh.
        if scan.problems:
            self.set_status(f"{len(scan.problems)} folder(s) could not be read: {scan.problems[0]}")
        else:
            self.set_status("")
        self._update_buttons()

    def check_running(self) -> None:
        try:
            running = is_running(self.game.executable, self.proc_root)
            self.game_state = "running" if running else "stopped"
            text = (
                f"{self.game.name} is running – restore is blocked"
                if running
                else f"{self.game.name} is not running"
            )
            color = "firebrick" if running else "darkgreen"
        except GameCheckError as e:
            self.game_state = "unknown"
            text, color = f"Restore blocked: {e}", "firebrick"
        self.running_label.config(text=text, foreground=color)
        self._update_buttons()

    def _read_save_folder(self) -> Files | None:
        """The live save files, or None when they cannot be read. The game may be
        replacing files, so callers clear what depends on them and retry next poll."""
        try:
            return read_save_dir(self.game)
        except (BackupError, OSError):
            return None

    def _update_live_matches(self, files: Files | None) -> None:
        matches = set() if files is None else matching_backup_ids(files, self.backups.values())
        for backup_id in matches ^ self._live_matches:
            self.tree.set(backup_id, "live", "Yes" if backup_id in matches else "")
        self._live_matches = matches

    def _poll(self) -> None:
        # Schedule the next poll even after an error, so auto backups do not stop.
        self._poll_id = self.root.after(POLL_MS, self._poll)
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
        try:
            new, deleted = create_auto_backup(self.game, files, root=self.backup_root)
        except PruneError as e:
            self._auto_done = files
            self.refresh()
            self.set_status(f"Created auto backup {e.backup.describe()}, but {e}.")
            return
        except (BackupError, OSError) as e:
            self.set_status(f"Auto backup failed: {e}")
            return
        self._auto_done = files
        # Refresh even when skipped: a backup the list did not show yet holds these files.
        self.refresh()
        if new is not None:
            status = f"Created auto backup {new.describe()}."
            if deleted:
                status += f" Deleted {len(deleted)} older auto backup(s)."
            self.set_status(status)

    def _update_buttons(self) -> None:
        selected = self.selected()
        has = selected is not None
        _enable(self.keep_btn, has and selected.kind == "auto")
        _enable(self.delete_btn, has)
        _enable(self.rename_btn, has)
        _enable(self.edit_btn, has)
        _enable(self.restore_btn, has and self.game_state == "stopped")

    # ---- actions

    def on_stats(self) -> None:
        game = self.game
        inputs = statcli.game_inputs(game, self.games_dir)
        results: SimpleQueue[tuple[bool, str]] = SimpleQueue()
        worker = Thread(target=_build_stats, args=(inputs, results), daemon=True)
        worker.start()
        self._set_stats_status(f"Building stats for {game.name}…")
        self.root.after(STATS_POLL_MS, self._check_stats, game.name, results, worker)

    def _set_stats_status(self, message: str) -> None:
        _enable(self.stats_btn, not message)
        self._stats_status = message
        # Keep any backup or refresh message set while the report was building.
        self.set_status(self._status_text)

    def _check_stats(
        self, name: str, results: SimpleQueue[tuple[bool, str]], worker: Thread
    ) -> None:
        try:
            ok, text = results.get_nowait()
        except Empty:
            if worker.is_alive():
                self.root.after(STATS_POLL_MS, self._check_stats, name, results, worker)
                return
            try:  # it may have finished just after the first look
                ok, text = results.get_nowait()
            except Empty:
                ok, text = False, "The report stopped without a result."

        self._set_stats_status("")
        if ok:
            self._show_stats(name, text)
        else:
            self.error(f"Cannot show stats for {name}", text)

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
        label = self.ask_label()
        if label is None:
            return
        try:
            b = create_backup(self.game, label=label, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.error("Backup failed", str(e))
            return
        self.refresh(select=b.id)
        self.set_status(f"Created and verified backup {b.describe()} ({len(b.files)} files).")

    def on_keep(self) -> None:
        b = self.selected()
        if b is None:
            return
        try:
            keep_backup(self.game, b, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.refresh()
            self.error("Keep failed", str(e))
            return
        self.refresh(select=b.id)
        self.set_status(f"Kept backup {b.when} as a manual backup.")

    def on_rename(self) -> None:
        b = self.selected()
        if b is None:
            return
        label = self.ask_rename(b.label)
        if label is None or label.strip() == b.label:
            return
        try:
            rename_backup(self.game, b, label, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.refresh()
            self.error("Rename failed", str(e))
            return
        self.refresh(select=b.id)
        self.set_status(f"Updated label for backup {b.when}.")

    def on_edit(self) -> EditDialog | None:
        b = self.selected()
        if b is None:
            return None
        try:
            view = load_for_edit(self.game, b)
        except EditError as e:
            self.error("Cannot edit this backup", str(e))
            return None
        return EditDialog(self, view)

    def on_restore(self) -> None:
        b = self.selected()
        if b is None:
            return
        self.check_running()
        if self.game_state != "stopped":
            self.error("Restore blocked", self.running_label.cget("text"))
            return
        take_pre = self.pre_restore_var.get()
        if not self.confirm(
            "Restore backup",
            f"Replace the saves in\n{self.game.save_dir}\nwith this backup?\n\n"
            f"{b.describe()}\nChapter {_chapter(b)}, {b.kind.capitalize()}\n\n"
            + (
                "A pre-restore backup of the current saves is taken first."
                if take_pre
                else "The current saves are not backed up first."
            ),
        ):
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
            self.error("Restore failed", str(e))
            return
        self.refresh(select=b.id)
        status = f"Restored {b.describe()}."
        message = (
            f"Restored {b.describe()} and checked every file.\n\n"
            f"Written: {len(r.written)}, removed: {len(r.removed)}, "
            f"already identical: {len(r.unchanged)}."
        )
        if r.pre_restore is not None:
            status += f" Previous saves: {r.pre_restore.describe()}."
            message += f"\n\nYour previous saves are in the backup\n{r.pre_restore.describe()}."
        elif take_pre:
            message += "\n\nThe save folder was empty, so no pre-restore backup was taken."
        self.set_status(status)
        self.info("Restored", message)

    def on_open_save(self) -> None:
        """Open the main save in the real save folder for hand edits. The app writes nothing."""
        path = self.game.save_dir / self.game.main_file
        if not path.is_file():
            self.error("Cannot open save file", f"Save file not found:\n{path}")
            return
        try:
            self.open_path(path)
        except OSError as e:
            self.error("Cannot open save file", f"Could not start xdg-open for\n{path}\n\n{e}")
            return
        self.set_status(
            f"Opened {path.name}. Save your changes while the game is closed, "
            "or it may overwrite them."
        )

    def on_delete(self) -> None:
        b = self.selected()
        if b is None:
            return
        if not self.confirm(
            "Delete backup", f"Delete this backup?\n\n{b.describe()}\n\nThis cannot be undone."
        ):
            return
        try:
            delete_backup(self.game, b, root=self.backup_root)
        except (BackupError, OSError) as e:
            self.refresh()
            self.error("Delete failed", str(e))
            return
        self.refresh()
        self.set_status(f"Deleted backup {b.describe()}.")


class EditDialog:
    """Edit the configured stats of one backup and save the result as a new backup."""

    def __init__(self, app: App, view: EditView):
        self.app = app
        self.backup = backup = view.backup
        self.vars: dict[str, tk.StringVar] = {}
        self.initial: dict[str, str] = {}
        # The window can switch games while the dialog is open (its grab can fail).
        self.game = game = app.game

        top = self.top = tk.Toplevel(app.root)
        top.withdraw()  # Let the window manager place the fully sized dialog.
        top.title(f"Edit stats – {game.name}")
        top.transient(app.root)
        frame = ttk.Frame(top, padding=10)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text=f"Backup: {backup.describe()} (chapter {_chapter(backup)})").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        others = ", ".join(game.other_saves)
        note = (
            f"Values are from '{game.main_save}', the save the game loads. "
            f"A changed stat is written to '{game.main_save}'"
            + (f" and '{others}'" if others else "")
            + ". The original backup is not changed."
        )
        ttk.Label(frame, text=note, wraplength=460, foreground="gray30").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 8)
        )
        if view.missing:
            ttk.Label(
                frame,
                text=f"This backup has no {', '.join(view.missing)} save; only the others change.",
                foreground="firebrick",
            ).grid(row=2, column=0, columnspan=3, sticky="w")

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        canvas = self.canvas = tk.Canvas(
            frame,
            height=1,
            highlightthickness=0,
            background=ttk.Style().lookup("TFrame", "background"),
        )
        canvas.grid(row=3, column=0, columnspan=2, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        self.scrollbar.grid(row=3, column=2, sticky="ns")
        canvas.configure(yscrollcommand=self.scrollbar.set)
        self.rows_frame = ttk.Frame(canvas)
        canvas.create_window(0, 0, window=self.rows_frame, anchor="nw")
        self._build_rows(view)

        footer = self.footer = ttk.Frame(frame)
        footer.grid(row=4, column=0, columnspan=3, sticky="ew")
        footer.columnconfigure(2, weight=1)
        ttk.Label(footer, text="Label for the new backup:").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(10, 0)
        )
        self.label_var = tk.StringVar(value="")
        ttk.Entry(footer, textvariable=self.label_var, width=40).grid(
            row=0, column=2, sticky="we", pady=(10, 0)
        )
        buttons = ttk.Frame(footer)
        buttons.grid(row=1, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="Cancel", command=top.destroy).pack(side="right")
        ttk.Button(buttons, text="Save as new backup", command=self.save).pack(
            side="right", padx=(0, 6)
        )

        # The scrollbar sets the minimum height of the list row during measurement.
        top.update_idletasks()
        fixed = frame.winfo_reqheight() - self.scrollbar.winfo_reqheight()
        height = self.rows_frame.winfo_reqheight()
        width = self.rows_frame.winfo_reqwidth()
        canvas.configure(
            width=width,
            height=min(height, max(1, int(top.winfo_screenheight() * 0.85) - fixed)),
            scrollregion=(0, 0, width, height),
        )
        top.update_idletasks()
        top.minsize(frame.winfo_reqwidth(), fixed + self.scrollbar.winfo_reqheight())

        # Handle the wheel before Tk's spinbox class can change a stat.
        for widget in [self.rows_frame, *self.rows_frame.winfo_children()]:
            widget.bindtags((str(canvas), *widget.bindtags()))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            canvas.bind(event, self._wheel)
        top.bind("<Prior>", lambda _: canvas.yview_scroll(-1, "pages"))
        top.bind("<Next>", lambda _: canvas.yview_scroll(1, "pages"))
        top.deiconify()
        try:
            top.grab_set()
        except tk.TclError:
            pass  # not viewable yet (e.g. in tests); the dialog still works

    def _build_rows(self, view: EditView) -> None:
        frame = self.rows_frame
        self.heading_font = tkfont.nametofont("TkDefaultFont").copy()
        self.heading_font.configure(weight="bold")
        i = 0
        group = None
        for row in view.rows:
            spec = row.spec
            if spec.group is not None and spec.group != group:
                ttk.Label(frame, text=spec.group, font=self.heading_font).grid(
                    row=i, column=0, columnspan=3, sticky="w", pady=(8, 2)
                )
                i += 1
            group = spec.group
            ttk.Label(frame, text=spec.label).grid(row=i, column=0, sticky="w", padx=(0, 10))
            text = "" if row.value is None else fmt(row.value)
            var = tk.StringVar(value=text)
            box = ttk.Spinbox(
                frame, from_=spec.min, to=spec.max, increment=1, textvariable=var, width=6
            )
            box.grid(row=i, column=1, sticky="w", pady=1)
            box.bind("<FocusIn>", self._reveal_stat)
            if row.editable:
                self.vars[spec.name] = var
                self.initial[spec.name] = text
                for event in ("<FocusOut>", "<Return>", "<KP_Enter>"):
                    box.bind(event, lambda e, name=spec.name: self._stat_value(name))
                hint = ", ".join(f"{s}: {fmt(v)}" for s, v in row.others.items())
                if hint:
                    hint += " (the current page changes this stat again when it replays)"
            else:
                box.state(["disabled"])
                hint = f"not editable: {row.problem}"
            ttk.Label(frame, text=hint, foreground="gray30").grid(
                row=i, column=2, sticky="w", padx=(10, 0)
            )
            i += 1

    def _wheel(self, event: tk.Event) -> str:
        up = event.num == 4 or event.delta > 0
        self.canvas.yview_scroll(-1 if up else 1, "units")
        return "break"

    def _reveal_stat(self, event: tk.Event) -> None:
        """Keep the focused spinbox visible when tabbing through the list."""
        canvas = self.canvas
        y = event.widget.winfo_y()
        bottom = y + event.widget.winfo_height()
        if y < canvas.canvasy(0):
            canvas.yview_moveto(y / self.rows_frame.winfo_reqheight())
        elif bottom > canvas.canvasy(canvas.winfo_height()):
            canvas.yview_moveto(
                (bottom - canvas.winfo_height()) / self.rows_frame.winfo_reqheight()
            )

    def _stat_value(self, name: str, *, saving: bool = False) -> int | None:
        """Clamp edited integers, leaving invalid text for the user to correct."""
        var = self.vars[name]
        text = var.get().strip()
        if text == self.initial[name]:
            return None  # Older saves can already exceed the configured limits.
        spec = self.game.stat(name)
        try:
            value = int(text)
        except ValueError:
            if saving:
                raise EditError(f"{spec.label}: '{text}' is not a whole number") from None
            return None
        bounded = max(spec.min, min(value, spec.max))
        if bounded != value:
            var.set(str(bounded))
        return bounded

    def changed_values(self) -> dict[str, int]:
        """Read all edits, including a field that still has focus when saving."""
        values = {}
        for name in self.vars:
            value = self._stat_value(name, saving=True)
            if value is not None:
                values[name] = value
        return values

    def save(self) -> Backup | None:
        try:
            values = self.changed_values()
            new = create_edited_backup(
                self.game,
                self.backup,
                values,
                self.label_var.get(),
                root=self.app.backup_root,
            )
        except EditError as e:
            self.app.error("Edit not saved", str(e))
            return None
        self.top.destroy()
        self.app.refresh(select=new.id)
        self.app.set_status(f"Created edited backup {new.describe()}.")
        changes = "\n".join(
            f"{self.game.stat(n).label}: {old} → {new_value}"
            for n, (old, new_value) in new.changes.items()
        )
        self.app.info(
            "Edited backup created",
            f"Created {new.describe()}:\n\n{changes}\n\n"
            "Restore it to use it in the game. The original backup is unchanged.",
        )
        return new


def _chapter(b: Backup) -> str:
    return b.chapter if b.chapter is not None else "?"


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
