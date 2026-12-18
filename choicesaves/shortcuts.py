"""Main-window shortcuts and the backup row menu."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from tkinter import ttk
from typing import TYPE_CHECKING

from .gui_common import shortcut, with_caps_lock

if TYPE_CHECKING:
    from .backups import Backup
    from .gui import App


@dataclass(frozen=True)
class BackupAction:
    caption: str
    command: Callable[[], object]
    key: str = ""
    widget: ttk.Button | ttk.Entry | None = None
    enabled: Callable[[Backup], bool] = lambda backup: True
    default: bool = False
    explain_blocked: bool = False
    separate: bool = False

    def invoke(self) -> None:
        # Restore must explain blocked attempts even when its button is disabled.
        if self.explain_blocked or self.widget is None or self.widget.instate(["!disabled"]):
            self.command()


def bind_shortcuts(app: App) -> None:
    actions = {
        "<Control-b>": app.backup_btn.invoke,
        "<Control-l>": app.select_live,
        "<Control-t>": app.stats_btn.invoke,
        "<Control-o>": app.open_btn.invoke,
        "<F5>": app.refresh_btn.invoke,
    }
    for action in app.backup_actions:
        if action.key.startswith("Ctrl+"):
            letter = action.key.removeprefix("Ctrl+").lower()
            actions[f"<Control-{letter}>"] = action.invoke
        elif action.key:
            app.tree.bind(f"<{action.key}>", shortcut(action.invoke))
        if action.default:
            for event in ("<Return>", "<KP_Enter>"):
                app.tree.bind(event, shortcut(action.invoke))
            app.tree.bind("<Double-Button-1>", partial(app.row_menu.double_click, action))
    for number, button in enumerate(app.game_buttons[:9], 1):
        actions[f"<Control-Key-{number}>"] = button.invoke
    for key, command in actions.items():
        # Entry and Text have class bindings such as Ctrl+K (delete to end).
        # Handle these keys before the class runs, without binding child windows.
        for sequence in with_caps_lock(key):
            for widget in (app.root, app.label_entry, app.folder_entry, app.log.text):
                widget.bind(sequence, shortcut(command))

    app.tree.bind("<Button-3>", app.row_menu.right_click)
    for sequence in ("<Shift-F10>", "<Menu>"):
        app.tree.bind(sequence, shortcut(app.row_menu.show_selected))


class BackupMenu(tk.Menu):
    def __init__(self, app: App):
        super().__init__(app.tree, tearoff=False)
        self.app = app
        self.items = []
        for action in app.backup_actions:
            if action.separate:
                self.add_separator()
            self.add_command(label=action.caption, accelerator=action.key, command=action.invoke)
            self.items.append((self.index(tk.END), action))

    def update_actions(self, selected: Backup | None) -> None:
        for index, action in self.items:
            enabled = selected is not None and action.enabled(selected)
            if action.widget is not None:
                action.widget.state(["!disabled"] if enabled else ["disabled"])
            self.entryconfigure(index, state="normal" if enabled else "disabled")

    def _select_clicked(self, event: tk.Event) -> bool:
        tree = self.app.tree
        if tree.identify_region(event.x, event.y) != "cell":
            return False
        row = tree.identify_row(event.y)
        if not row:
            return False
        self.app.select_row(row)
        return self.app.selected() is not None

    def double_click(self, action: BackupAction, event: tk.Event) -> str:
        if self._select_clicked(event):
            action.invoke()
        return "break"

    def right_click(self, event: tk.Event) -> str:
        if self._select_clicked(event):
            self.tk_popup(event.x_root, event.y_root)
        return "break"

    def show_selected(self) -> None:
        backup = self.app.selected()
        if backup is None:
            return
        tree = self.app.tree
        tree.see(backup.id)
        bounds = tree.bbox(backup.id)
        if bounds:
            x, y, _, height = bounds
            self.tk_popup(tree.winfo_rootx() + x, tree.winfo_rooty() + y + height)
