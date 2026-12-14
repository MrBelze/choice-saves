"""Edit stats dialog for a selected backup."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import TYPE_CHECKING

from .backups import Backup
from .editor import EditError, EditView, create_edited_backup
from .gui_common import chapter_description
from .savefile import fmt

if TYPE_CHECKING:
    from .gui import App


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

        ttk.Label(frame, text=f"Backup: {backup.describe()} ({chapter_description(backup)})").grid(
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
        self.error_label = ttk.Label(footer, foreground="firebrick", wraplength=460)
        buttons = ttk.Frame(footer)
        buttons.grid(row=2, column=0, columnspan=3, sticky="e", pady=(10, 0))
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
        top.bind("<Escape>", lambda e: top.destroy())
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
            message = f"Edit not saved: {e}"
            self.error_label.configure(text=message)
            self.error_label.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
            self.app.log.write(self.game, message, error=True)
            return None
        self.top.destroy()
        if self.app.game.id == self.game.id:
            self.app.refresh(select=new.id)
        changes = ", ".join(
            f"{self.game.stat(n).label}: {old} → {new_value}"
            for n, (old, new_value) in new.changes.items()
        )
        self.app.log.write(self.game, f"Created edited backup {new.describe()}. {changes}")
        return new
