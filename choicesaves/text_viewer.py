"""Scrollable, searchable text for report windows."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Sequence
from tkinter import ttk

from .gui_common import CheckBox, ReadOnlyText, on_write, with_caps_lock


class TextViewer(ttk.Frame):
    def __init__(self, parent: tk.Misc):
        super().__init__(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        sections = self.jump_bar = ttk.Frame(self, padding=6)
        sections.grid(row=0, column=0, sticky="ew")
        ttk.Label(sections, text="Jump to").pack(side="left", padx=4)
        self.jump = ttk.Combobox(sections, state="readonly", width=48)
        self.jump.pack(side="left", fill="x")
        self.jump.bind("<<ComboboxSelected>>", self._jump)

        # A second pane can sit beside the text without narrowing the find bar.
        self.panes = ttk.Panedwindow(self, orient="horizontal")
        self.panes.grid(row=1, column=0, sticky="nsew")
        body = ttk.Frame(self.panes)
        self.panes.add(body, weight=1)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        text = self.text = ReadOnlyText(body, font="TkFixedFont", wrap="none", width=110, height=32)
        vertical = ttk.Scrollbar(body, orient="vertical", command=text.yview)
        horizontal = ttk.Scrollbar(body, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        text.tag_configure("match", background="#fff29d", foreground="black")
        text.tag_configure("current", background="#ffae52", foreground="black")
        text.tag_raise("sel")

        self.details = ttk.Frame(self)
        self.details.grid(row=2, column=0, sticky="ew")
        bar = ttk.Frame(self, padding=6)
        bar.grid(row=3, column=0, sticky="ew")
        bar.columnconfigure(1, weight=1)
        ttk.Label(bar, text="Find").grid(row=0, column=0, padx=4)
        self._query = tk.StringVar(self)
        self.find = ttk.Entry(bar, textvariable=self._query, width=12)
        self.find.grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(bar, text="Previous", command=lambda: self._move(-1)).grid(row=0, column=2)
        ttk.Button(bar, text="Next", command=lambda: self._move(1)).grid(row=0, column=3)
        self.count = ttk.Label(bar)
        self.count.grid(row=0, column=4, padx=8)
        self.match_case = CheckBox(bar, text="Match case", command=self._search)
        self.match_case.grid(row=0, column=5)
        self._matches: list[tuple[str, str]] = []
        self._sections: Sequence[tuple[int, str]] = ()
        on_write(self._query, self.find, self._search)
        for key in with_caps_lock("<Control-f>"):
            self.winfo_toplevel().bind(key, self._focus_find)
        for key in ("Return", "KP_Enter"):
            self.find.bind(f"<{key}>", lambda e: self._move(1))
            self.find.bind(f"<Shift-{key}>", lambda e: self._move(-1))

    def set_text(self, content: str, sections: Sequence[tuple[int, str]] = ()) -> None:
        """Show content. Jump to lists sections: (line number from 1, title) pairs."""
        self.text.set_text(content)
        self.text.xview_moveto(0)
        self.text.yview_moveto(0)

        self._sections = sections
        self.jump.set("")
        self.jump.configure(values=[label for _, label in self._sections])
        self.jump.state(["!disabled"] if self._sections else ["disabled"])
        self._search()

    def _jump(self, event: tk.Event) -> None:
        line, _ = self._sections[self.jump.current()]
        self.text.yview(f"{line}.0")
        self.text.xview_moveto(0)
        self.text.focus_set()

    def _focus_find(self, event: tk.Event) -> str:
        self.find.focus_set()
        self.find.selection_range(0, "end")
        self.find.icursor("end")
        return "break"

    def _search(self, *_args) -> None:
        text = self.text
        text.tag_remove("current", "1.0", "end")
        text.tag_remove("match", "1.0", "end")
        self._matches.clear()
        query = self._query.get()
        self.count.configure(text="0 of 0" if query else "")
        if not query:
            return

        # Tk's -all returns every position in one call, even for long reports.
        lengths = tk.Variable(self)
        options = () if self.match_case.checked else ("-nocase",)
        starts = text.tk.call(
            text, "search", "-all", *options, "-count", lengths, "--", query, "1.0", "end-1c"
        )
        if starts:
            self._matches = [
                (str(start), f"{start}+{size}c")
                for start, size in zip(starts, lengths.get(), strict=True)
            ]
            text.tag_add("match", *(index for pair in self._matches for index in pair))
            self._index = 0
            self._move(0)

    def _move(self, step: int) -> str:
        if self._matches:
            total = len(self._matches)
            self._index = (self._index + step) % total
            start, end = self._matches[self._index]
            self.text.tag_remove("current", "1.0", "end")
            self.text.tag_add("current", start, end)
            self.text.see(start)
            self.count.configure(text=f"{self._index + 1} of {total}")
        return "break"
