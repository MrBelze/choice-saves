"""Tkinter window. All save logic lives in the other modules; this only calls them."""

from __future__ import annotations

import argparse
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from . import config as config_mod
from .backups import Backup, BackupError, create_backup, delete_backup, scan_backups
from .config import ConfigError, GameConfig, load_games
from .gamecheck import PROC, GameCheckError, is_running
from .restore import RestoreError, restore

POLL_MS = 2000
KIND_LABELS = {"manual": "Manual", "pre-restore": "Pre-restore", "edited": "Edited"}


class App:
    def __init__(
        self,
        root: tk.Tk,
        games: list[GameConfig],
        backup_root: Path | None = None,
        proc_root: Path = PROC,
    ):
        self.root = root
        self.games = games
        self.backup_root = backup_root or config_mod.backup_root()
        self.proc_root = proc_root
        self.backups: dict[str, Backup] = {}
        self.game_state = "unknown"  # running / stopped / unknown
        self._poll_id: str | None = None

        root.title("CoG Saves")
        root.minsize(720, 380)
        self._build()
        self.select_game(0)
        self._poll()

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
        self.game_box.bind(
            "<<ComboboxSelected>>", lambda e: self.select_game(self.game_box.current())
        )
        self.running_label = ttk.Label(top, text="")
        self.running_label.pack(side="left")

        self.folder_label = ttk.Label(self.root, text="", foreground="gray30")
        self.folder_label.pack(fill="x", **pad)

        mid = ttk.Frame(self.root)
        mid.pack(fill="both", expand=True, **pad)
        cols = ("date", "label", "chapter", "kind")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="browse")
        for col, title, width, stretch in (
            ("date", "Date", 160, False),
            ("label", "Label", 300, True),
            ("chapter", "Chapter", 70, False),
            ("kind", "Kind", 100, False),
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
        self.restore_btn = ttk.Button(buttons, text="Restore…", command=self.on_restore)
        self.delete_btn = ttk.Button(buttons, text="Delete…", command=self.on_delete)
        self.refresh_btn = ttk.Button(buttons, text="Refresh", command=self.refresh)
        for b in (self.backup_btn, self.restore_btn, self.delete_btn):
            b.pack(side="left", padx=(0, 6))
        self.refresh_btn.pack(side="right")

        self.status = ttk.Label(self.root, text="", anchor="w", relief="sunken")
        self.status.pack(fill="x", side="bottom")

    # ---- dialogs (wrapped so tests can replace them)

    def ask_label(self) -> str | None:
        return simpledialog.askstring("Back up now", "Label (optional):", parent=self.root)

    def confirm(self, title: str, message: str) -> bool:
        return messagebox.askyesno(title, message, parent=self.root, icon="warning")

    def info(self, title: str, message: str) -> None:
        messagebox.showinfo(title, message, parent=self.root)

    def error(self, title: str, message: str) -> None:
        messagebox.showerror(title, message, parent=self.root)

    # ---- state

    @property
    def game(self) -> GameConfig:
        return self.games[self.game_box.current()]

    def select_game(self, index: int) -> None:
        self.game_box.current(index)
        self.folder_label.config(text=f"Save folder: {self.game.save_dir}")
        self.check_running()
        self.refresh()

    def selected(self) -> Backup | None:
        sel = self.tree.selection()
        return self.backups.get(sel[0]) if sel else None

    def set_status(self, text: str) -> None:
        self.status.config(text=text)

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
                values=(
                    b.created.strftime("%Y-%m-%d %H:%M:%S"),
                    b.label,
                    b.chapter if b.chapter is not None else "?",
                    KIND_LABELS.get(b.kind, b.kind),
                ),
            )
        if keep in self.backups:
            self.tree.selection_set(keep)
            self.tree.see(keep)
        if scan.problems:
            self.set_status(f"{len(scan.problems)} folder(s) could not be read: {scan.problems[0]}")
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

    def _poll(self) -> None:
        self.check_running()
        self._poll_id = self.root.after(POLL_MS, self._poll)

    def _update_buttons(self) -> None:
        has = self.selected() is not None
        self.delete_btn.state(["!disabled"] if has else ["disabled"])
        can_restore = has and self.game_state == "stopped"
        self.restore_btn.state(["!disabled"] if can_restore else ["disabled"])

    # ---- actions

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

    def on_restore(self) -> None:
        b = self.selected()
        if b is None:
            return
        self.check_running()
        if self.game_state != "stopped":
            self.error("Restore blocked", self.running_label.cget("text"))
            return
        chapter = b.chapter if b.chapter is not None else "?"
        if not self.confirm(
            "Restore backup",
            f"Replace the saves in\n{self.game.save_dir}\nwith this backup?\n\n"
            f"{b.describe()}\nChapter {chapter}, {KIND_LABELS.get(b.kind, b.kind)}\n\n"
            "A pre-restore backup of the current saves is taken first.",
        ):
            return
        try:
            r = restore(self.game, b, root=self.backup_root, proc_root=self.proc_root)
        except RestoreError as e:
            self.refresh()
            self.error("Restore failed", str(e))
            return
        self.refresh(select=b.id)
        self.set_status(f"Restored {b.describe()}. Previous saves: {r.pre_restore.describe()}.")
        self.info(
            "Restored",
            f"Restored {b.describe()} and checked every file.\n\n"
            f"Written: {len(r.written)}, removed: {len(r.removed)}, "
            f"already identical: {len(r.unchanged)}.\n\n"
            f"Your previous saves are in the backup\n{r.pre_restore.describe()}.",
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cog-saves", description=__doc__)
    parser.add_argument(
        "--games-dir", type=Path, default=config_mod.GAMES_DIR, help="folder with game configs"
    )
    args = parser.parse_args(argv)
    root = tk.Tk()
    try:
        games = load_games(args.games_dir)
    except ConfigError as e:
        root.withdraw()
        messagebox.showerror("CoG Saves", f"Cannot load game configs:\n\n{e}")
        return 1
    App(root, games)
    root.mainloop()
    return 0
