"""`choice-saves stats`: a ChoiceScript game's stats, save values and suggested limits.

Reads the game's scenes and a save; never writes a file. Works with a game
config (games/<id>.json) or with only an install folder and a save folder.
The rules behind the suggestions are in docs/planning/stat-tool.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import config as config_mod
from .choicescript import ADD, FAIRMATH, ChartRow, ChoiceScriptError, Game, parse_game
from .config import ConfigError, GameConfig, config_path, load_game
from .gamefiles import GameFilesError, GameSource, load_scenes
from .savefile import SaveFormatError, fmt, key_matches, numeric_value, read_stats
from .statlimits import (
    CONSTANT,
    IMPORTED,
    Finding,
    Suggestion,
    compare_config,
    outside_suggested,
    rounded,
    scene_plan,
    span,
    suggest,
)

MAIN_SLOT = "state"
OTHER_SLOT = "statetemp"
LABEL_WIDTH = 34
WIDTH = 100


class StatsError(Exception):
    """The report cannot be made from the given arguments."""


@dataclass(frozen=True)
class Inputs:
    title: str
    install: Path
    save_dir: Path | None
    prefix: str | None
    main_slot: str
    other_slot: str | None
    config: GameConfig | None
    config_path: Path | None
    import_from: str | None = None  # game id whose save this game can import
    games_dir: Path = config_mod.GAMES_DIR


@dataclass
class Report:
    inputs: Inputs
    source: GameSource
    game: Game
    suggestions: dict[str, Suggestion]
    saves: dict[str, dict] = field(default_factory=dict)  # slot -> stats object
    save_problems: list[str] = field(default_factory=list)

    @property
    def chart(self) -> dict[str, ChartRow]:
        return {row.stat: row for row in self.game.chart}

    def rows(self) -> list[str]:
        """Numeric stats for the table: stats screen order, then changed or configured A-Z."""
        configured = {s.name for s in self.inputs.config.stats} if self.inputs.config else set()
        shown = [n for n, s in self.suggestions.items() if s.kind != CONSTANT or n in configured]
        return self.screen_order(self.suggestions, shown)

    def screen_order(self, screen: Collection[str], rest: Iterable[str]) -> list[str]:
        """The stats in `screen` in stats screen order, then those in `rest` A-Z."""
        first = [r.stat for r in self.game.chart if r.stat in screen]
        return first + sorted(n for n in rest if n not in first)

    def save_cells(self, name: str) -> list[str]:
        """State and Temp cells for one stat; Temp is blank when it equals State."""
        state = value_text(self.saves.get(self.inputs.main_slot), name)
        temp = value_text(self.saves.get(self.inputs.other_slot), name)
        return [state, "" if temp == state else temp]

    def unchanged(self) -> list[str]:
        """Numeric stats no played scene changes that are not in the table."""
        shown = set(self.rows())
        return [n for n, s in self.suggestions.items() if s.kind == CONSTANT and n not in shown]


# --- inputs ------------------------------------------------------------------


def _path(value: Path | None) -> Path | None:
    return Path(os.path.expanduser(value)) if value is not None else None


def game_inputs(cfg: GameConfig, games_dir: Path) -> Inputs:
    """Default report inputs for the game selected in the window or on the command line."""
    return Inputs(
        title=f"{cfg.name} ({cfg.id})",
        install=cfg.executable.parent,
        save_dir=cfg.save_dir,
        prefix=cfg.file_prefix,
        main_slot=cfg.main_save,
        other_slot=cfg.other_saves[0] if cfg.other_saves else None,
        config=cfg,
        config_path=config_mod.config_file(cfg.id, games_dir),
        import_from=cfg.imports_from,
        games_dir=games_dir,
    )


def resolve(args: argparse.Namespace) -> Inputs:
    if args.game_id:
        cfg = load_game(config_path(args.game_id, args.games_dir))
        defaults = game_inputs(cfg, args.games_dir)
        return replace(
            defaults,
            install=_path(args.game_dir) or defaults.install,
            save_dir=_path(args.save_dir) or defaults.save_dir,
            prefix=args.prefix or defaults.prefix,
            import_from=args.import_from or defaults.import_from,
        )
    if args.game_dir is None:
        raise StatsError("give a game id, or --game-dir for a game without a config")
    install = _path(args.game_dir)
    save_dir = _path(args.save_dir)
    prefix = args.prefix
    if save_dir is not None and prefix is None:
        prefix = find_prefix(save_dir)
    return Inputs(
        title=install.name,
        install=install,
        save_dir=save_dir,
        prefix=prefix,
        main_slot=MAIN_SLOT,
        other_slot=OTHER_SLOT,
        config=None,
        config_path=None,
        import_from=args.import_from,
        games_dir=args.games_dir,
    )


def find_prefix(save_dir: Path) -> str:
    """File prefix of the one '<prefix>state' save whose key line matches its name."""
    if not save_dir.is_dir():
        raise StatsError(f"{save_dir}: save folder not found")
    found: list[str] = []
    for path in sorted(save_dir.iterdir()):
        if not path.name.endswith(MAIN_SLOT) or not path.is_file():
            continue
        with open(path, "rb") as f:
            key = f.readline().rstrip(b"\n")
        if key_matches(key, path.name):
            found.append(path.name[: -len(MAIN_SLOT)])
    if len(found) != 1:
        which = ", ".join(f"{p}{MAIN_SLOT}" for p in found) or "none"
        raise StatsError(
            f"{save_dir}: cannot tell which save to read (found: {which}); give --prefix"
        )
    return found[0]


def import_limits(
    games_dir: Path, game_id: str, seen: tuple[str, ...] = ()
) -> dict[str, tuple[int, int]]:
    """Whole-number limits of every numeric stat of a configured game, following its own
    imports_from first, so a third book carries the first two."""
    if game_id in seen:
        raise StatsError(f"imports form a loop: {' -> '.join((*seen, game_id))}")
    try:
        cfg = load_game(config_path(game_id, games_dir))
    except ConfigError as e:
        raise StatsError(f"--import-from: {e}") from e
    game = parse_game(load_scenes(cfg.executable.parent).scenes)
    imported = None
    if cfg.imports_from:
        imported = import_limits(games_dir, cfg.imports_from, (*seen, game_id))
    return {name: rounded(s) for name, s in suggest(game, imported, cfg.imports_from).items()}


def build_report(inputs: Inputs) -> Report:
    source = load_scenes(inputs.install)
    game = parse_game(source.scenes)
    imported = None
    if inputs.import_from:
        own = (inputs.config.id,) if inputs.config else ()
        imported = import_limits(inputs.games_dir, inputs.import_from, own)
    report = Report(inputs, source, game, suggest(game, imported, inputs.import_from or ""))
    if inputs.save_dir is None:
        return report
    if not inputs.save_dir.is_dir():
        report.save_problems.append(f"{inputs.save_dir}: save folder not found")
        return report
    for slot in (inputs.main_slot, inputs.other_slot):
        if slot is None:
            continue
        name = f"{inputs.prefix}{slot}"
        path = inputs.save_dir / name
        if not path.is_file():
            report.save_problems.append(f"{name}: not found")
            continue
        try:
            report.saves[slot] = read_stats(path.read_bytes(), name)
        except SaveFormatError as e:
            report.save_problems.append(str(e))  # names the file already
        except OSError as e:
            report.save_problems.append(f"{name}: {e}")
    return report


# --- formatting ----------------------------------------------------------------


def short(path: Path | str) -> str:
    home = str(Path.home())
    text = str(path)
    return "~" + text[len(home) :] if text == home or text.startswith(home + os.sep) else text


def _cut(text: str, width: int = LABEL_WIDTH) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def screen_text(row: ChartRow | None) -> str:
    if row is None:
        return "-"
    if row.is_mention:
        return f"({row.bar})"
    bar = "pair" if row.bar == "opposed_pair" else row.bar
    extra = ", conditional" if row.conditional else ""
    return f"{_cut(row.shown_label or row.stat)} ({bar}{extra})"


def value_text(stats: dict | None, name: str) -> str:
    if stats is None or name not in stats:
        return "-"
    value = stats[name]
    try:
        return fmt(numeric_value(value))
    except SaveFormatError:
        return json.dumps(value, ensure_ascii=False)


def table(headers: list[str], rows: list[list[str]], right: set[int]) -> list[str]:
    widths = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]

    def line(cells: list[str]) -> str:
        parts = [
            c.rjust(w) if i in right else c.ljust(w)
            for i, (c, w) in enumerate(zip(cells, widths, strict=True))
        ]
        return "  ".join(parts).rstrip()

    return [line(headers)] + [line(r) for r in rows]


def _wrapped(label: str, names: list[str]) -> list[str]:
    text = f"{label} {', '.join(names) if names else 'none'}"
    return textwrap.wrap(text, WIDTH, subsequent_indent="  ", break_on_hyphens=False)


def format_report(report: Report, stats: list[str] | None = None, show_all: bool = False) -> str:
    inputs, game = report.inputs, report.game
    declared = game.declared
    kinds = [d.kind for d in declared.values()]
    out: list[str] = [inputs.title]
    played = len(game.played)
    out.append(
        f"Game files: {short(report.source.description)} "
        f"({len(report.source.scenes)} scenes, {played} played)"
    )
    if inputs.save_dir is None:
        out.append("Save:       none given (--save-dir)")
    else:
        slots = ", ".join(s for s in (inputs.main_slot, inputs.other_slot) if s)
        out.append(f"Save:       {short(inputs.save_dir)} ({inputs.prefix}: {slots})")
    for problem in report.save_problems:
        out.append(f"            {problem}")
    if inputs.import_from:
        out.append(
            f"Imports:    a save from {inputs.import_from}; limits allow its values, "
            "carried through this game's scenes after startup"
        )
    counts = [
        f"{kinds.count('number')} numeric",
        f"{kinds.count('text')} text",
        f"{kinds.count('boolean')} true/false",
    ]
    if kinds.count("unknown"):
        counts.append(f"{kinds.count('unknown')} unknown")
    note = "" if show_all else " (--all shows text and true/false)"
    out.append(f"Declared:   {len(declared)} stats: {', '.join(counts)}{note}")
    out.append("")

    rows = report.rows()
    missing: list[str] = []
    not_numeric: list[str] = []
    if stats:
        stats = list(dict.fromkeys(stats))  # a stat named twice is shown once
        missing = [s for s in stats if s not in declared]
        not_numeric = [s for s in stats if s in declared and s not in report.suggestions]
        rows = [n for n in stats if n in report.suggestions]
    chart = report.chart
    configured = {s.name: s for s in inputs.config.stats} if inputs.config else {}
    body: list[list[str]] = []
    for name in rows:
        s = report.suggestions[name]
        spec = configured.get(name)
        body.append(
            [
                name,
                screen_text(chart.get(name)),
                fmt(s.start),
                *report.save_cells(name),
                span(s.min, s.max),
                span(spec.min, spec.max) if spec else "-",
                ",".join(s.codes),
            ]
        )
    headers = ["Stat", "Screen", "Start", "State", "Temp", "Suggested", "Config", "Marks"]
    if body:
        out.extend(table(headers, body, right={2, 3, 4}))
    else:
        out.append("No numeric stats to show.")
    for name in missing:
        out.append(f"Not declared by the game: {name}")
    for name in not_numeric:
        out.append(f"Not a numeric stat: {name} ({declared[name].kind}; --all shows it)")
    if not stats:
        unchanged = report.unchanged()
        if unchanged:
            out.extend(_wrapped("Not changed by played scenes:", unchanged))

    if show_all:
        out.extend(_other_stats(report))

    out.extend(_config_check(report, rows if stats else None))
    order = {name: i for i, name in enumerate(rows)}
    outside = sorted(
        (f for f in outside_suggested(report.suggestions, report.saves) if f.stat in order),
        key=lambda f: order[f.stat],
    )
    if outside:
        out += ["", "Save values outside the suggested limits"] + _findings(outside)

    uncertain = [(n, r) for n in rows for r in report.suggestions[n].reasons]
    if uncertain:
        width = max(len(n) for n, _ in uncertain)
        code_width = max(len(r.code) for _, r in uncertain)
        out += ["", "Uncertain suggestions"]
        out += [f"  {n:<{width}}  {r.code:<{code_width}}  {r.text}" for n, r in uncertain]

    if stats:
        out += ["", "How the limits were found"]
        out += [f"  {n}: {report.suggestions[n].kind}; {report.suggestions[n].basis}" for n in rows]

    if game.notes:
        out += ["", "Warnings"] + [f"  {note}" for note in game.notes]

    out.append("")
    best, summed, why = scene_plan(game)
    out.extend(_wrapped("Scenes used for limits, best path in order:", best))
    if summed:
        out.extend(_wrapped(f"Summed ({why}):", summed))
    out.extend(_wrapped("Not used:", list(game.unplayed)))
    out.extend(_wrapped("Stats screen:", list(game.stats_screen)))
    if report.source.compiled:
        out.extend(_wrapped("Read from .txt.json:", list(report.source.compiled)))
    return "\n".join(out)


def report_sections(text: str) -> list[tuple[int, str]]:
    """Where a formatted report's sections start: (line number from 1, title) for each
    line at column 0 after a blank line. The table's header line is titled Stat table,
    and a line that starts a list, such as `Scenes used for limits, …: a, b`, is titled
    by the text before its colon."""
    lines = text.split("\n")
    return [
        (i + 1, "Stat table" if line.startswith("Stat  ") else line.split(": ", 1)[0])
        for i, line in enumerate(lines)
        if i and not lines[i - 1] and line and not line[0].isspace()
    ]


def _findings(findings: list[Finding]) -> list[str]:
    stat_width = max(len(f.stat) for f in findings)
    kind_width = max(len(f.kind) for f in findings)
    return [f"  {f.stat:<{stat_width}}  {f.kind:<{kind_width}}  {f.text}" for f in findings]


def _config_check(report: Report, only: list[str] | None) -> list[str]:
    """The config check section; `only` limits it to the stats shown with --stat."""
    inputs = report.inputs
    if inputs.config is None:
        return []
    specs = [s for s in inputs.config.stats if only is None or s.name in only]
    findings = compare_config(specs, report.game.declared, report.suggestions, report.saves)
    out = ["", f"Config check ({short(inputs.config_path)})"]
    if findings:
        out += _findings(findings)
    elif report.saves:
        out.append("  Limits and save values match the config.")
    else:
        out.append("  Limits match the config.")
    if only is None:
        configured = {s.name for s in inputs.config.stats}
        unconfigured = [
            r.stat
            for r in report.game.chart
            if r.stat in report.suggestions and r.stat not in configured and not r.is_mention
        ]
        if unconfigured:
            out.extend(
                "  " + line
                for line in _wrapped("On the stats screen but not configured:", unconfigured)
            )
    return out


def _other_stats(report: Report) -> list[str]:
    game = report.game
    main = report.saves.get(report.inputs.main_slot)
    body = []
    for name, declared in game.declared.items():
        if declared.kind == "number":
            continue
        start = json.dumps(declared.value, ensure_ascii=False)
        body.append([name, declared.kind, start, *report.save_cells(name)])
    out = ["", "Text and true/false stats"]
    if body:
        out += table(["Stat", "Kind", "Start", "State", "Temp"], body, right=set())
    else:
        out.append("  none")
    if main is not None:
        extra = [k for k in main if k not in game.declared]
        out.extend(_wrapped("In the save but not declared:", extra))
    return out


# --- draft -------------------------------------------------------------------


def _draft_label(row: ChartRow | None, name: str) -> str | None:
    if row is None or row.is_mention or not row.label:
        return None
    label = row.shown_label
    return None if label == name.capitalize() else label


def draft_names(report: Report, stats: list[str] | None = None) -> list[str]:
    """Stats for the draft: the named ones, or numeric stats with fairmath, add or subtract
    changes, or values from an imported save, in stats screen order, then A-Z."""
    if stats:
        return [n for n in dict.fromkeys(stats) if n in report.suggestions]
    stepped = {op.stat for op in report.game.ops if op.kind in (FAIRMATH, ADD)}
    wanted = [n for n, s in report.suggestions.items() if n in stepped or s.kind == IMPORTED]
    return report.screen_order(wanted, wanted)


def draft(report: Report, stats: list[str] | None = None) -> tuple[str, list[str]]:
    """A config "stats" list as JSON, one stat per line, and the uncertain stats in it.

    Limits are rounded outward to whole numbers, as configs need."""
    chart = report.chart
    entries: list[str] = []
    uncertain: list[str] = []
    for name in draft_names(report, stats):
        s = report.suggestions[name]
        entry: dict = {"name": name}
        label = _draft_label(chart.get(name), name)
        if label is not None:
            entry["label"] = label
        entry["min"], entry["max"] = rounded(s)
        entries.append("  " + json.dumps(entry, ensure_ascii=False))
        if s.uncertain:
            uncertain.append(name)
    text = "[\n" + ",\n".join(entries) + "\n]" if entries else "[]"
    return text, uncertain


# --- command -------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="choice-saves stats",
        description=(
            "Show a ChoiceScript game's stats, save values and suggested limits. Reads files only."
        ),
    )
    p.add_argument("game_id", nargs="?", help="game id from games/<id>.json")
    p.add_argument("--game-dir", type=Path, help="install folder (default: the config's)")
    p.add_argument("--save-dir", type=Path, help="save folder (default: the config's)")
    p.add_argument("--prefix", help="save file prefix, e.g. storePSbloodmoneyPS")
    p.add_argument(
        "--games-dir", type=Path, default=config_mod.GAMES_DIR, help="folder with game configs"
    )
    p.add_argument(
        "--import-from",
        metavar="GAME_ID",
        help="game id whose save this game can import (default: the config's imports_from)",
    )
    p.add_argument(
        "--stat", action="append", default=[], type=str.lower, help="show only this stat (repeat)"
    )
    p.add_argument("--all", action="store_true", help="also show text and true/false stats")
    p.add_argument(
        "--draft",
        action="store_true",
        help='print only a "stats" list for games/<id>.json, for review (never written)',
    )
    return p


# Errors that come from the user's input or the game's files, not from a bug
REPORT_ERRORS = (StatsError, ConfigError, GameFilesError, ChoiceScriptError)


def report_text(inputs: Inputs, *, show_all: bool = False) -> str:
    """The same report as `choice-saves stats`, optionally with `--all`."""
    return format_report(build_report(inputs), show_all=show_all)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        report = build_report(resolve(args))
    except REPORT_ERRORS as e:
        print(f"choice-saves stats: {e}", file=sys.stderr)
        return 1
    if args.draft:
        text, uncertain = draft(report, args.stat)
        unknown = [s for s in dict.fromkeys(args.stat) if s not in report.suggestions]
        if unknown:
            print(f"Not numeric stats of the game, left out: {', '.join(unknown)}", file=sys.stderr)
        count = len(draft_names(report, args.stat))
        note = f"{count} stats in the draft"
        if uncertain:
            note += (
                f"; uncertain limits for {', '.join(uncertain)} (run without --draft to see why)"
            )
        print(note, file=sys.stderr)
    else:
        text = format_report(report, stats=args.stat, show_all=args.all)
    try:
        print(text)
        sys.stdout.flush()
    except BrokenPipeError:  # e.g. piped into `head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    return 0
