"""Read-only view of a backup's page, optionally following the game's saves."""

from __future__ import annotations

import heapq
import re
import tkinter as tk
import tkinter.font as tkfont
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import ttk
from typing import TYPE_CHECKING

from . import current_page, gamefiles, option_effects, savefile, statcli
from .backups import Backup, BackupError, verify_backup
from .config import GameConfig
from .current_page import Page
from .expression import Unknown
from .gui_common import WINDOW_CLASS, scroll_canvas, wheel_scrolls
from .option_effects import MISSING, Change, Effects, Place, where
from .text_viewer import TextViewer

if TYPE_CHECKING:
    from .gui import App


PageResult = tuple[Page, Effects] | str
_CELL_PAD = 10  # pixels a cell needs beyond its text


def _load_page(game: GameConfig, backup: Backup, results: SimpleQueue[PageResult]) -> None:
    """Read the page and follow its choices from the same copy, off the Tk thread."""
    try:
        files = verify_backup(backup, game)
        if game.main_file not in files:
            raise BackupError(f"backup {backup.id} has no '{game.main_save}' save")
        save = savefile.read_data(files[game.main_file][0], game.main_file)
        source = gamefiles.load_scenes(game.executable.parent)
        page = current_page.read_page(source.scenes, save)
        effects = option_effects.read_effects(source.scenes, save, current=page)
        results.put((page, effects))
    except (BackupError, OSError, ValueError) as e:
        results.put(str(e))


def _heading(page: Page) -> str:
    heading = f"Scene {page.scene}, line {page.line} to the end of the scene"
    for jump in page.jumps:
        last = jump.lines[-1]
        heading += f", after {last.text.strip()} at {jump.scene} line {last.number}"
    return heading


def _value(name: str, value: object) -> str:
    if value is MISSING:
        return "-"
    if isinstance(value, Unknown):
        return "?"
    return statcli.value_text({name: value}, name)


def _change(change: Change) -> tuple[str, str, str]:
    name = change.name + (" (temp)" if change.temp else "")
    return name, _value(change.name, change.before), _value(change.name, change.after)


def _line_number(place: Place | None, scene: str, *, prefix: str = "") -> str:
    if place is None:
        return ""
    if place.scene != scene:
        return f"{place.scene}:{place.line}"
    return f"{prefix}{place.line}"


def _choice_text(effects: Effects) -> str:
    stop = effects.page.stop
    at = where(stop.place, effects.scene)
    if effects.choice:
        heading = f"Choice at {at}, {stop.pages_on}."
        if not effects.page.changes:
            return heading + " Nothing changes before it."
    else:
        on = stop.pages_after
        if stop.kind == option_effects.CANNOT:
            heading = f"No choice. Stopped at {at}{on}: {stop.reason.rstrip('.')}."
        elif stop.kind == option_effects.END:
            heading = f"No choice: the game ends at {at}{on}."
        else:
            what = "text" if stop.kind == option_effects.INPUT_TEXT else "a number"
            heading = f"No choice: {at} asks for {what}{on}."
    before = []
    for change in effects.page.changes:
        name, old, new = _change(change)
        line = _line_number(change.place, effects.scene, prefix="line ")
        before.append(f"{name} {old} → {new}" + (f" ({line})" if line else ""))
    if before:
        heading += " Before it: " + ", ".join(before) + "."
    return heading


def _wrapped_label(frame: ttk.Frame) -> ttk.Label:
    """Keep long lists of changes and long option text from hiding the code."""
    canvas = scroll_canvas(frame, width=1)
    canvas.pack(side="left", fill="x", expand=True)
    scroll = ttk.Scrollbar(frame, command=canvas.yview)
    canvas.configure(yscrollcommand=scroll.set)
    label = ttk.Label(canvas)
    item = canvas.create_window(0, 0, anchor="nw", window=label)
    limit = 4 * tkfont.nametofont("TkDefaultFont").metrics("linespace") + 4

    def wrap(event: tk.Event) -> None:
        canvas.itemconfigure(item, width=event.width)
        label.configure(wraplength=max(1, event.width - 4))

    def resize(event: tk.Event) -> None:
        canvas.configure(height=min(event.height, limit), scrollregion=canvas.bbox(item))
        if event.height > limit:
            scroll.pack(side="right", fill="y")
        else:
            scroll.pack_forget()

    canvas.bind("<Configure>", wrap)
    label.bind("<Configure>", resize)
    wheel_scrolls(canvas, [label])
    return label


def _table(pane: ttk.Frame, columns: tuple[str, ...], *, tree: bool = False) -> ttk.Treeview:
    """Scroll long rows inside the pane without growing the window."""
    pane.grid_propagate(False)
    pane.columnconfigure(0, weight=1)
    pane.rowconfigure(0, weight=1)
    show = "tree headings" if tree else "headings"
    table = ttk.Treeview(pane, columns=columns, show=show, selectmode="browse")
    for column in columns:
        table.heading(column, text=column, anchor="w")
    vertical = ttk.Scrollbar(pane, command=table.yview)
    horizontal = ttk.Scrollbar(pane, orient="horizontal", command=table.xview)
    table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    table.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    if tree:
        table.heading("#0", text="Option or value", anchor="w")
        pane.configure(height=table.winfo_reqheight() + horizontal.winfo_reqheight())
    return table


def _column_widths(rows: list[tuple[str, ...]], minimums: tuple[int, ...]) -> list[int]:
    """Widths that fit each column's widest cell, but at least `minimums`. Only the
    longest cells by characters are measured: one Tk font measure takes most of a
    millisecond, and a page can have hundreds of cells."""
    font = tkfont.nametofont("TkDefaultFont")
    widths = []
    for column, minimum in enumerate(minimums):
        longest = heapq.nlargest(5, {row[column] for row in rows}, key=len)
        widths.append(max([minimum, *(font.measure(cell) + _CELL_PAD for cell in longest)]))
    return widths


def _clipped_text(table: ttk.Treeview, item: str) -> str:
    """Include the full text of cells that don't fit, even outside the code's scene."""
    font = tkfont.nametofont("TkDefaultFont")
    label = table.item(item, "text")
    indent = 50 if table.parent(item) else 30  # space for the tree's indent and arrow
    full = [label] if font.measure(label) + indent > table.column("#0", "width") else []
    for column, value in table.set(item).items():
        if font.measure(value) + _CELL_PAD > table.column(column, "width"):
            full.append(f"{column}: {value}")
    return " · ".join(full)


class PageWindow(tk.Toplevel):
    def __init__(self, app: App, backup: Backup, *, following: bool):
        super().__init__(app.root, class_=WINDOW_CLASS)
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
        summary = ttk.Frame(self)
        summary.pack(fill="x", padx=10, pady=(0, 6))
        self.choice = _wrapped_label(summary)

        split = ttk.Panedwindow(self, orient="vertical")
        split.pack(fill="both", expand=True)
        upper = ttk.Frame(split)
        split.add(upper, weight=1)
        self.options = _table(upper, ("Before", "After", "Line", "Shown"), tree=True)
        self._detail = ttk.Frame(upper)
        self._full_text = _wrapped_label(self._detail)
        self._places: dict[str, Place] = {}
        self.options.bind("<<TreeviewSelect>>", self._show_option)

        self.viewer = TextViewer(split)
        self.viewer.jump_bar.grid_remove()
        split.add(self.viewer, weight=1)
        text = self.viewer.text
        text.configure(width=76, height=16)
        text.tag_configure("start", background="#dcecf9")
        text.tag_configure("line", background="#b4d7f5")
        text.tag_configure("variable", background="#b7e9c2")
        text.tag_lower("variable", "match")
        text.tag_lower("line", "variable")
        text.tag_lower("start", "line")
        text.bind("<Button-1>", self._show_line, add=True)
        text.focus_set()

        pane = ttk.Frame(self.viewer.panes, width=345)
        self.viewer.panes.add(pane, weight=0)
        self.variables = _table(pane, ("Variable", "Value", "Lines"))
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
        self.choice.configure(text="")
        self.choice.master.yview_moveto(0)
        self.options.delete(*self.options.get_children())
        self._detail.grid_remove()
        self._places.clear()
        self.variables.delete(*self.variables.get_children())
        self.uses.configure(text="")
        self.viewer.set_text("Reading the current page…")
        results: SimpleQueue[PageResult] = SimpleQueue()
        worker = Thread(target=_load_page, args=(self.game, backup, results), daemon=True)
        worker.start()
        self._poll_id = self.master.after(50, self._check_page, results, worker)

    def _check_page(self, results: SimpleQueue[PageResult], worker: Thread) -> None:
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
            self._show_page(*result)

    def _show_page(self, page: Page, effects: Effects) -> None:
        self.page = page
        self.scene.configure(text=_heading(page))
        self.choice.configure(text=_choice_text(effects))
        self._show_options(effects)
        width = len(str(page.lines[-1].number))
        code = "\n".join(f"{line.number:>{width}}  {line.text}" for line in page.lines)
        self.viewer.set_text(code)
        self.viewer.text.tag_add("start", "1.0", "1.end")

        saved = {v.name: v.value for v in page.variables if v.source is not None}
        self.values = {v.name: statcli.value_text(saved, v.name) for v in page.variables}
        rows = [
            (var.name, self.values[var.name], " ".join(map(str, var.lines)))
            for var in page.variables
        ]
        for index, cells in enumerate(rows):
            self.variables.insert("", "end", iid=str(index), values=cells)
        for col, size in enumerate(_column_widths(rows, (125, 85, 110))):
            self.variables.column(col, width=size, minwidth=size)
        self.variables.xview_moveto(0)
        self.variables.yview_moveto(0)

    def _show_options(self, effects: Effects) -> None:
        table = self.options
        rows: list[tuple[str, ...]] = []

        def insert(
            parent: str, label: str, place: Place | None, cells: tuple[str, ...] = ()
        ) -> str:
            item = table.insert(parent, "end", text=label, values=cells, open=not parent)
            if place:
                self._places[item] = place
            if cells:
                rows.append(cells)
            return item

        for option in effects.options:
            line = _line_number(option.place, effects.scene)
            parent = insert("", option.text, option.place, ("", "", line, option.shown))
            for change in option.walk.changes:
                name, before, after = _change(change)
                line = _line_number(change.place, effects.scene)
                insert(parent, name, change.place, (before, after, line, ""))
            stop = option.walk.stop
            insert(parent, effects.then_text(stop), stop.place)
        # Let the option take the remaining space without pushing Shown off screen.
        table.column("#0", width=250, minwidth=250)
        widths = _column_widths(rows, (75, 75, 60, 175))
        for col, (size, limit) in enumerate(zip(widths, (110, 110, 110, 245), strict=True)):
            table.column(col, width=min(size, limit), stretch=False)
        table.xview_moveto(0)
        table.yview_moveto(0)

    def _show_option(self, event: tk.Event) -> None:
        self._detail.grid_remove()
        selected = self.options.selection()
        if self.page is None or not selected:
            return
        item = selected[0]
        if full := _clipped_text(self.options, item):
            self._full_text.configure(text=full)
            self._full_text.master.yview_moveto(0)
            self._detail.grid(row=2, column=0, columnspan=2, sticky="ew", padx=10, pady=4)
        place = self._places.get(item)
        if place and place.scene == self.page.scene:
            row = place.line - self.page.line + 1
            if 1 <= row <= len(self.page.lines):
                self.viewer.text.see(f"{row}.0")
                self._mark_line(row)

    def _show_line(self, event: tk.Event) -> None:
        if self.page is None:
            return
        text = self.viewer.text
        row = int(text.index(f"@{event.x},{event.y}").split(".")[0])
        bounds = text.dlineinfo(f"{row}.0")
        if not bounds or event.y >= bounds[1] + bounds[3]:
            return  # A click below the last line also maps to that line.
        self._mark_line(row)

    def _mark_line(self, row: int) -> None:
        text = self.viewer.text
        text.tag_remove("line", "1.0", "end")
        text.tag_add("line", f"{row}.0", f"{row}.end")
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
