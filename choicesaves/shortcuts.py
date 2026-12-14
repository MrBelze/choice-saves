"""Main-window shortcuts and the backup row menu."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from typing import TYPE_CHECKING

from .gui_common import with_caps_lock

if TYPE_CHECKING:
    from .gui import App


def _shortcut(command: Callable[[], object]) -> Callable[[tk.Event], str]:
    def run(event: tk.Event) -> str:
        command()
        return "break"

    return run


def bind_shortcuts(app: App) -> None:
    actions = {
        "<Control-b>": app.backup_btn.invoke,
        # The disabled Restore button can't explain a blocked keyboard attempt.
        "<Control-r>": app.on_restore,
        "<Control-k>": app.keep_btn.invoke,
        "<Control-e>": app.edit_btn.invoke,
        "<Control-l>": app.select_live,
        "<Control-t>": app.stats_btn.invoke,
        "<Control-o>": app.open_btn.invoke,
        "<F5>": app.refresh_btn.invoke,
    }
    for number, button in enumerate(app.game_buttons[:5], 1):
        actions[f"<Control-Key-{number}>"] = button.invoke
    for shortcut, command in actions.items():
        # Entry and Text have class bindings such as Ctrl+K (delete to end).
        # Handle these keys before the class runs, without binding child windows.
        for sequence in with_caps_lock(shortcut):
            for widget in (app.root, app.label_entry, app.folder_entry, app.log.text):
                widget.bind(sequence, _shortcut(command))

    for sequence in ("<Return>", "<KP_Enter>"):
        app.tree.bind(sequence, _shortcut(app.on_restore))
    app.tree.bind("<Delete>", _shortcut(app.delete_btn.invoke))
    app.tree.bind("<F2>", _shortcut(app.row_menu.edit_label))
    app.tree.bind("<Double-Button-1>", app.row_menu.double_click)
    app.tree.bind("<Button-3>", app.row_menu.right_click)
    for sequence in ("<Shift-F10>", "<Menu>"):
        app.tree.bind(sequence, _shortcut(app.row_menu.show_selected))


class BackupMenu(tk.Menu):
    def __init__(self, app: App):
        super().__init__(app.tree, tearoff=False)
        self.app = app
        self.add_command(label="Restore…", accelerator="Ctrl+R", command=app.on_restore)
        self.add_command(label="Keep", accelerator="Ctrl+K", command=app.keep_btn.invoke)
        self.add_command(label="Edit label", accelerator="F2", command=self.edit_label)
        self.add_command(label="Edit stats…", accelerator="Ctrl+E", command=app.edit_btn.invoke)
        self.add_command(label="Stats for this backup…", command=app.on_backup_stats)
        self.add_separator()
        self.add_command(label="Delete…", accelerator="Delete", command=app.delete_btn.invoke)

    def edit_label(self) -> None:
        if self.app.selected() is not None:
            entry = self.app.label_entry
            entry.focus_set()
            entry.selection_range(0, tk.END)
            entry.icursor(tk.END)

    def _select_clicked(self, event: tk.Event) -> bool:
        tree = self.app.tree
        if tree.identify_region(event.x, event.y) != "cell":
            return False
        row = tree.identify_row(event.y)
        if not row:
            return False
        tree.focus_set()
        tree.focus(row)
        tree.selection_set(row)
        # Update the action states before the queued TreeviewSelect event.
        self.app._update_panel()
        return self.app.selected() is not None

    def double_click(self, event: tk.Event) -> str:
        if self._select_clicked(event):
            self.app.on_restore()
        return "break"

    def right_click(self, event: tk.Event) -> str:
        if self._select_clicked(event):
            self._show(event.x_root, event.y_root)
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
            self._show(tree.winfo_rootx() + x, tree.winfo_rooty() + y + height)

    def _show(self, x: int, y: int) -> None:
        for button in (self.app.restore_btn, self.app.keep_btn):
            state = "disabled" if button.instate(["disabled"]) else "normal"
            self.entryconfigure(button.cget("text"), state=state)
        self.tk_popup(x, y)
