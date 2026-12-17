"""Edit stats dialog for a selected backup."""

from __future__ import annotations

import tkinter as tk
from itertools import groupby
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from .backups import Backup
from .editor import EditError, EditView, StatRow, create_edited_backup
from .gui_common import (
    WINDOW_CLASS,
    chapter_description,
    descendants,
    on_write,
    reveal,
    scroll_canvas,
    shortcut,
    wheel_scrolls,
)
from .savefile import fmt

if TYPE_CHECKING:
    from .gui import App


def _columns(rows: list[StatRow], height: int, row_height: int, heading_height: int):
    """Pack consecutive groups in order. Only oversized groups may span columns."""
    column = []
    remaining = height
    for group, members in groupby(rows, key=lambda row: row.spec.group):
        pending = list(members)
        header = heading_height if group else 0
        title = group
        while pending:
            size = header + len(pending) * row_height
            needed = size if size <= height else header + row_height
            if column and remaining < needed:
                yield column
                column = []
                remaining = height
            count = max(1, (remaining - header) // row_height)
            part, pending = pending[:count], pending[count:]
            column.append((title, part))
            remaining -= header + len(part) * row_height
            if group:
                title = f"{group} (cont.)"
    if column:
        yield column


def _shown(row: StatRow) -> str:
    return "" if row.value is None else fmt(row.value)


def _differs(row: StatRow, typed: str) -> bool:
    """Whether the typed text changes the stat. Text that is not a whole number is a
    change unless it is the value as shown, so a fractional value can stay as it is."""
    typed = typed.strip()
    try:
        return int(typed) != row.value
    except ValueError:
        return typed != _shown(row)


def _hints(row: StatRow) -> tuple[str, str]:
    """The note beside an editable stat: its other saves' values, and after an edit,
    the value it had."""
    others = ", ".join(
        f"{'temp' if slot == 'statetemp' else slot} {fmt(value)}"
        for slot, value in row.others.items()
    )
    return others, f"was {_shown(row)}"


class EditDialog:
    """Edit the configured stats of one backup and save the result as a new backup."""

    def __init__(self, app: App, view: EditView):
        self.app = app
        self.backup = backup = view.backup
        self.vars: dict[str, tk.StringVar] = {}
        self.rows: dict[str, StatRow] = {}
        # The window can switch games while the dialog is open (its grab can fail).
        self.game = game = app.game

        top = self.top = tk.Toplevel(app.root, class_=WINDOW_CLASS)
        top.withdraw()  # Let the window manager place the fully sized dialog.
        top.title(f"Edit stats – {game.name}")
        top.transient(app.root)
        frame = ttk.Frame(top, padding=10)
        frame.pack(fill="both", expand=True)

        wrap = min(680, int(top.winfo_screenwidth() * 0.85))
        ttk.Label(
            frame,
            text=f"Backup: {backup.describe()} ({chapter_description(backup)})",
            wraplength=wrap,
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        others = ", ".join(game.other_saves)
        note = (
            f"Values are from '{game.main_save}', the save the game loads. "
            f"A changed stat is written to '{game.main_save}'"
            + (f" and '{others}'" if others else "")
            + ". The original backup is not changed."
        )
        ttk.Label(frame, text=note, wraplength=wrap, foreground="gray30").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 0)
        )
        notes = []
        if any("statetemp" in row.others for row in view.rows):
            notes.append(
                "temp: the value in 'statetemp'. The current page sets it again on replay."
            )
        if view.missing:
            notes.append(f"This backup has no {', '.join(view.missing)} save.")
        if notes:
            ttk.Label(
                frame,
                text="\n".join(notes),
                wraplength=wrap,
                foreground="firebrick" if view.missing else "gray30",
            ).grid(row=2, column=0, columnspan=2, sticky="w")

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        canvas = self.canvas = scroll_canvas(frame)
        canvas.grid(row=3, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        self.scrollbar.grid(row=3, column=1, sticky="ns")
        across = ttk.Scrollbar(frame, orient="horizontal", command=canvas.xview)
        across.grid(row=4, column=0, sticky="ew")
        canvas.configure(yscrollcommand=self.scrollbar.set, xscrollcommand=across.set)
        self.rows_frame = ttk.Frame(canvas)
        canvas.create_window(0, 0, window=self.rows_frame, anchor="nw")
        self.info = ttk.Label(frame)
        self.info.grid(row=5, column=0, sticky="w", pady=(4, 0))
        self._build_footer(frame)

        # Measure the theme's widgets before deciding where groups break.
        sample = ttk.Spinbox(frame)
        heading = ttk.Label(frame, text="Group", style="Heading.TLabel")
        top.update_idletasks()
        fixed = frame.winfo_reqheight() - self.scrollbar.winfo_reqheight()
        limit = max(1, int(top.winfo_screenheight() * 0.8) - fixed)
        self._build_rows(view, limit, sample.winfo_reqheight() + 2, heading.winfo_reqheight() + 8)
        sample.destroy()
        heading.destroy()
        top.update_idletasks()
        width = self.rows_frame.winfo_reqwidth()
        height = self.rows_frame.winfo_reqheight()
        canvas.configure(
            width=min(width, int(top.winfo_screenwidth() * 0.9) - self.scrollbar.winfo_reqwidth()),
            height=min(height, limit),
            scrollregion=(0, 0, width, height),
        )
        top.minsize(self.footer.winfo_reqwidth() + 20, fixed + self.scrollbar.winfo_reqheight())
        # Let inline errors take space from the scrollable area, keeping the
        # buttons in place even when the editor already fills its height limit.
        top.update_idletasks()
        top.geometry(f"{frame.winfo_reqwidth()}x{frame.winfo_reqheight()}")

        wheel_scrolls(canvas, [self.rows_frame, *descendants(self.rows_frame)])
        top.bind("<Escape>", self.close)
        top.protocol("WM_DELETE_WINDOW", self.close)
        for key in ("Return", "KP_Enter"):
            top.bind(f"<Control-{key}>", shortcut(self.save))
        top.bind("<Prior>", lambda _: canvas.yview_scroll(-1, "pages"))
        top.bind("<Next>", lambda _: canvas.yview_scroll(1, "pages"))
        top.deiconify()
        try:
            top.grab_set()
        except tk.TclError:
            pass  # not viewable yet (e.g. in tests); the dialog still works

    def _build_footer(self, frame: ttk.Frame) -> None:
        footer = self.footer = ttk.Frame(frame)
        footer.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        footer.columnconfigure(1, weight=1)
        ttk.Label(footer, text="Label for the new backup").grid(row=0, column=0)
        self.label_var = tk.StringVar(self.top)
        ttk.Entry(footer, textvariable=self.label_var, width=20).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        self.change_count = ttk.Label(footer, text="0 changed", width=12)
        self.change_count.grid(row=0, column=2)
        self.error_label = ttk.Label(footer, foreground="firebrick", wraplength=460)
        buttons = ttk.Frame(footer)
        buttons.grid(row=2, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Reset", command=self.reset).pack(side="left")
        ttk.Button(buttons, text="Save as new backup", command=self.save).pack(side="left", padx=6)
        ttk.Button(buttons, text="Cancel", command=self.close).pack(side="left")

    def _build_rows(self, view: EditView, limit: int, row_height: int, heading_height: int) -> None:
        for index, groups in enumerate(_columns(view.rows, limit, row_height, heading_height)):
            column = ttk.Frame(self.rows_frame)
            column.grid(row=0, column=index, sticky="nw", padx=(0, 16))
            # Reserve the widest changed label and note before measuring the canvas.
            # Otherwise typing shifts later columns beyond the scroll region.
            measure = self.app.heading_font.measure
            stats = [row for _, rows in groups for row in rows]
            column.columnconfigure(0, minsize=max(measure(r.spec.label) for r in stats) + 12)
            notes = [note for r in stats if r.editable for note in _hints(r)]
            if notes:
                column.columnconfigure(2, minsize=max(map(measure, notes)) + 10)
            i = 0
            for title, rows in groups:
                if title:
                    ttk.Label(column, text=title, style="Heading.TLabel").grid(
                        row=i, column=0, columnspan=3, sticky="w", pady=(6, 2)
                    )
                    i += 1
                for row in rows:
                    self._add_stat(column, i, row)
                    i += 1
        reasons = [f"{r.spec.label}: {r.problem}" for r in view.rows if r.problem]
        if reasons:
            ttk.Label(
                self.rows_frame, text="\n".join(reasons), wraplength=560, foreground="gray30"
            ).grid(row=1, column=0, columnspan=self.rows_frame.grid_size()[0], sticky="w", pady=6)

    def _add_stat(self, column: ttk.Frame, i: int, row: StatRow) -> None:
        spec = row.spec
        label = ttk.Label(column, text=spec.label)
        label.grid(row=i, column=0, sticky="w", padx=(0, 8))
        box = ttk.Spinbox(column, from_=spec.min, to=spec.max, increment=1, width=6)
        box.grid(row=i, column=1, sticky="w", pady=1)
        hint = ttk.Label(column, foreground="gray30")
        hint.grid(row=i, column=2, sticky="w", padx=(6, 0))
        if not row.editable:
            box.state(["disabled"])
            hint.configure(text="not editable")
            return

        name = spec.name
        var = self.vars[name] = tk.StringVar(self.top, value=_shown(row))
        self.rows[name] = row
        box.configure(textvariable=var)
        box.bind("<FocusIn>", lambda e: self._reveal_stat(box, row))
        for event in ("<FocusOut>", "<Return>", "<KP_Enter>"):
            box.bind(event, lambda e: self._stat_value(name))
        original, was = _hints(row)
        hint.configure(text=original)

        def mark(*_args):
            changed = _differs(row, var.get())
            label.configure(font=self.app.heading_font if changed else "TkDefaultFont")
            hint.configure(text=was if changed else original)
            self.change_count.configure(text=f"{len(self.changed_names())} changed")

        on_write(var, box, mark)

    def _reveal_stat(self, box: ttk.Spinbox, row: StatRow) -> None:
        spec = row.spec
        self.info.configure(text=f"{spec.label}: {spec.min} to {spec.max}")
        column = box.master
        y = column.winfo_y() + box.winfo_y()
        reveal(self.canvas, y, y + box.winfo_height(), self.rows_frame.winfo_reqheight())
        x = column.winfo_x()
        right = x + column.winfo_width()
        reveal(self.canvas, x, right, self.rows_frame.winfo_reqwidth(), axis="x")

    def changed_names(self) -> list[str]:
        return [n for n, var in self.vars.items() if _differs(self.rows[n], var.get())]

    def reset(self) -> None:
        for name, var in self.vars.items():
            var.set(_shown(self.rows[name]))
        self.error_label.grid_remove()

    def confirm_discard(self) -> bool:
        return messagebox.askyesno(
            "Discard changes?",
            "Discard your changes to this backup?",
            parent=self.top,
            default="no",
        )

    def close(self, event: tk.Event | None = None) -> None:
        if not (self.changed_names() or self.label_var.get()) or self.confirm_discard():
            self.top.destroy()

    def _stat_value(self, name: str, *, saving: bool = False) -> int | None:
        """Clamp edited integers, leaving invalid text for the user to correct."""
        var, row = self.vars[name], self.rows[name]
        text = var.get().strip()
        if not _differs(row, text):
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
        return bounded if bounded != row.value else None  # Clamped back to the old value.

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
