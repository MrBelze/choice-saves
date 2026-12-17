"""Display helpers shared by Choice Saves windows."""

import re
import tkinter as tk
from collections.abc import Callable, Iterable, Iterator
from datetime import date
from tkinter import ttk

from .backups import AUTO_KEEP, Backup

WINDOW_CLASS = "Choicesaves"


class AppWindow(tk.Toplevel):
    """A window in the app's class, which the desktop launcher in README.md matches.

    Tk gives a plain Toplevel the class Toplevel. Dialogs built on simpledialog and
    message boxes cannot take a class, but GNOME groups those transient dialogs with
    their parent window.
    """

    def __init__(self, master: tk.Misc):
        super().__init__(master, class_=WINDOW_CLASS)


_SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
_NUMBERS = {word: str(n) for n, word in enumerate(_SMALL)}
for tens, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    _NUMBERS[word] = str(tens * 10)
    for units in range(1, 10):
        _NUMBERS[word + _SMALL[units]] = str(tens * 10 + units)
_NUMBERS["onehundred"] = "100"


def chapter_text(b: Backup) -> str:
    """Shorten numbered chapters, leaving unrecognised scene names intact."""
    if b.chapter is None:
        return "?"
    original = str(b.chapter)
    value = original.lower()
    for prefix in ("chapter", "chap_", "chap"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
            break
    if value.isdecimal():
        return value
    return _NUMBERS.get(value, original)


def chapter_description(b: Backup) -> str:
    text = chapter_text(b)
    return f"Chapter {text}" if text.isdecimal() or text == "?" else text


def date_text(b: Backup, today: date) -> str:
    days = (today - b.created.date()).days
    if days in (0, 1):
        day = "Today" if days == 0 else "Yesterday"
        return f"{day} {b.created:%H:%M:%S}"
    return b.when


def auto_remaining(backup: Backup, backups: Iterable[Backup]) -> str:
    """Number of new Auto backups before this one is pruned, in newest-first order."""
    autos = [b.id for b in backups if b.kind == "auto"]
    remaining = max(1, AUTO_KEEP - autos.index(backup.id))
    noun = "backup" if remaining == 1 else "backups"
    return f"{remaining} more auto {noun}"


SHIFT = 0x1  # Shift in a Tk event's state


def scroll_canvas(parent: tk.Misc, **options: object) -> tk.Canvas:
    """A canvas that scrolls a frame of widgets, in the theme's frame colour."""
    background = ttk.Style().lookup("TFrame", "background")
    return tk.Canvas(parent, height=1, highlightthickness=0, background=background, **options)


def wheel_scrolls(canvas: tk.Canvas, widgets: Iterable[tk.Misc]) -> None:
    """Scroll the canvas with the mouse wheel over it or over any of widgets, sideways
    with Shift held. A widget's own bindings run before its class bindings, so a
    spinbox keeps its value."""

    def wheel(event: tk.Event) -> str:
        up = event.num == 4 or event.delta > 0
        scroll = canvas.xview_scroll if event.state & SHIFT else canvas.yview_scroll
        scroll(-1 if up else 1, "units")
        return "break"

    for widget in (canvas, *widgets):
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, wheel)


def with_caps_lock(sequence: str) -> tuple[str, ...]:
    """The sequence and, for a Ctrl+letter shortcut, its uppercase form, which Tk reports
    while Caps Lock is on."""
    letter = re.fullmatch(r"<Control-([a-z])>", sequence)
    return (sequence, f"<Control-{letter[1].upper()}>") if letter else (sequence,)


def reveal(canvas: tk.Canvas, start: int, end: int, size: int, axis: str = "y") -> None:
    """Scroll the canvas so that its content from start to end shows along axis ("y"
    or "x"). size is the height or width of all its content."""
    if axis == "y":
        to_canvas, moveto, shown = canvas.canvasy, canvas.yview_moveto, canvas.winfo_height()
    else:
        to_canvas, moveto, shown = canvas.canvasx, canvas.xview_moveto, canvas.winfo_width()
    if start < to_canvas(0):
        moveto(start / size)
    elif end > to_canvas(shown):
        moveto((end - shown) / size)


def descendants(widget: tk.Misc) -> Iterator[tk.Misc]:
    """Every widget inside widget, at any depth."""
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def shortcut(command: Callable[[], object]) -> Callable[[tk.Event], str]:
    """A key binding that runs command and stops the class bindings."""

    def run(event: tk.Event) -> str:
        command()
        return "break"

    return run


def on_write(var: tk.Variable, widget: tk.Misc, callback: Callable[..., object]) -> None:
    """Call callback whenever var changes, until widget is destroyed."""
    trace = var.trace_add("write", callback)
    widget.bind("<Destroy>", lambda e: var.trace_remove("write", trace), add=True)


class CheckBox(ttk.Checkbutton):
    """A check box that starts clear. Without a variable of its own, a ttk check box is
    drawn half-ticked, so this one keeps its variable for as long as it lives."""

    def __init__(self, parent: tk.Misc, **options: object):
        self.var = tk.BooleanVar(parent, value=False)
        super().__init__(parent, variable=self.var, **options)

    @property
    def checked(self) -> bool:
        return self.var.get()


class ReadOnlyText(tk.Text):
    """Selectable text with keyboard copy even when editing is disabled."""

    def __init__(self, parent: tk.Misc, **options):
        super().__init__(parent, state="disabled", takefocus=True, exportselection=False, **options)
        for sequence in with_caps_lock("<Control-a>"):
            self.bind(sequence, self._select_all)
        for sequence in with_caps_lock("<Control-c>"):
            self.bind(sequence, self.copy_selection)
        self.bind("<Button-1>", lambda e: self.focus_set())

    def set_text(self, content: str) -> None:
        """Show content in place of the current text."""
        self.configure(state="normal")
        self.delete("1.0", "end")
        self.insert("1.0", content)
        self.configure(state="disabled")

    def append(self, content: str, tags: tuple[str, ...] = ()) -> None:
        self.configure(state="normal")
        self.insert("end", content, tags)
        self.configure(state="disabled")

    def _select_all(self, event: tk.Event) -> str:
        self.tag_add("sel", "1.0", "end-1c")
        return "break"

    def copy_selection(self, event: tk.Event | None = None) -> str:
        if self.tag_ranges("sel"):
            selection = self.get("sel.first", "sel.last")
            self.clipboard_clear()
            self.clipboard_append(selection)
        return "break"
