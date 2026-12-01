"""Entry point: `choice-saves` opens the window, `choice-saves stats ...` prints a stats report."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["stats"]:
        from .statcli import main as stats_main

        return stats_main(argv[1:])
    from .gui import main as gui_main  # imports Tkinter, so only when the window is wanted

    return gui_main(argv)
