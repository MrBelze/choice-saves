"""A save's current page: the scene code the game runs when it loads the save.

A state save names its scene in stats.sceneName and holds lineNum at the top
level: the 0-based index of the first scene line the game runs when it loads
the save (restoreGame in the game's deploy/util.js, Scene.prototype.resetPage in
deploy/scene.js). The page runs from that line to the end of the scene, and its
lines are numbered from 1, as in the scene file.

A line uses a variable when the game reads or sets it there:

- in the expression of *set, *setref, *temp, *create, *rand, *input_number,
  *input_text, *params, *delete, *print and *gotoref;
- in the conditions of *if, *elseif and *selectable_if, but not in option text;
- in {...} references of *goto, *gosub, *goto_scene, *gosub_scene and
  *redirect_scene, and in the arguments after a *gosub or *gosub_scene label;
- in ${...} and @{...} anywhere in the line, including text and strings.

Names follow the game's tokens (Scene.tokens): numbers, strings, true, false,
and, or, modulo and the functions not, round, timestamp, log, length and auto
are not variables. An array item such as x[2] counts as x. The game looks a name
up in lowercase, first in the save's temps and then in its stats.

This module works on scene text and save data only; it never touches files.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .choicescript import Line, matching_paren, parse_lines, unwrap

_EXPRESSIONS = frozenset(
    ("set", "setref", "temp", "create", "rand", "input_number", "input_text")
    + ("params", "delete", "print", "gotoref")
)
_CONDITIONS = frozenset({"if", "elseif", "selectable_if"})
# jump command -> how many leading words name a label or scene, not a value
_JUMPS = {"goto": 1, "gosub": 1, "goto_scene": 2, "gosub_scene": 2, "redirect_scene": 2}
# One expression token, tried in the order of the game's Scene.tokens. Only
# "word" is a variable; an unclosed string runs to the end of the text.
_TOKEN_RE = re.compile(
    r'"(?:[^"\\]|\\.)*(?:"|$)'
    r"|(?:not|round|timestamp|log|length|auto)\s*\("
    r"|\d+(?:\.\d+)?\b"
    r"|(?:and|or|modulo)\b"
    r"|(?P<word>\w+)"
    r"|.",
    re.S | re.A,
)
_INTERPOLATION_RE = re.compile(r"([$@])!{0,2}\{")
# what may sit between an option's conditions and its #text
_OPTION_PREFIX_RE = re.compile(
    r"\*(?:if|selectable_if|hide_reuse|disable_reuse|allow_reuse)\b\s*", re.I
)
_WORD_RE = re.compile(r"\S*\s*")


class PageError(ValueError):
    """A save's page cannot be found in the game's scenes."""


@dataclass(frozen=True)
class PageLine:
    number: int  # 1-based line number in the scene file
    text: str  # the line as written, without its line ending
    names: tuple[str, ...]  # variables it uses, lowercased, in order of first use


@dataclass(frozen=True)
class Variable:
    name: str  # lowercased, as the game looks it up
    value: object  # the save's value; None when the save has none
    source: str | None  # "temps" or "stats", where the game finds it; None when in neither
    lines: tuple[int, ...]  # numbers of the page lines that use it


@dataclass(frozen=True)
class Page:
    scene: str
    line: int  # 1-based number of the line the game runs first
    lines: tuple[PageLine, ...]  # from `line` to the end of the scene
    variables: tuple[Variable, ...]  # in order of first use


def read_page(scenes: dict[str, str], save: dict) -> Page:
    """The page of a state save's payload (savefile.read_data) in the game's scenes
    (gamefiles.load_scenes). Raises PageError."""
    stats = save.get("stats")
    scene = stats.get("sceneName") if isinstance(stats, dict) else None
    if not isinstance(scene, str):
        raise PageError("the save names no scene (stats.sceneName)")
    index = save.get("lineNum")
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise PageError(f"the save has no line number in scene {scene} (lineNum is {index!r})")
    if scene not in scenes:
        raise PageError(f"scene {scene} is not in the game's files")
    text = scenes[scene].removeprefix("﻿")
    raw = re.split(r"\r?\n", text)  # as the game's Scene.prototype.loadLines splits
    if len(raw) > 1 and raw[-1] == "" and index < len(raw) - 1:
        raw.pop()  # the end of the last line, not a line of its own
    if index >= len(raw):
        shown = len(raw) - 1 if len(raw) > 1 and raw[-1] == "" else len(raw)
        raise PageError(
            f"line {index + 1} is past the end of scene {scene}, which has {shown} lines"
        )
    parsed = {line.number: line for line in parse_lines(text)}
    lines = tuple(
        PageLine(n, raw[n - 1], tuple(_line_names(parsed[n])) if n in parsed else ())
        for n in range(index + 1, len(raw) + 1)
    )
    uses: dict[str, list[int]] = {}
    for line in lines:
        for name in line.names:
            uses.setdefault(name, []).append(line.number)
    temps = save.get("temps")
    temps = temps if isinstance(temps, dict) else {}
    variables = tuple(
        Variable(name, *_value(name, temps, stats), tuple(numbers))
        for name, numbers in uses.items()
    )
    return Page(scene=scene, line=index + 1, lines=lines, variables=variables)


def _value(name: str, temps: dict, stats: dict) -> tuple[object, str | None]:
    for source, values in (("temps", temps), ("stats", stats)):
        if name in values:
            return values[name], source
    return None, None


def _line_names(line: Line) -> list[str]:
    """Variables a non-blank, non-comment line uses, lowercased, each once."""
    command, args = unwrap(line)
    if command in _CONDITIONS:
        names = [name for cond in _conditions(args) for name in _names(cond)]
    elif command in _EXPRESSIONS:
        names = _names(args)
    elif command in _JUMPS:
        names = _jump_names(args, _JUMPS[command])
    else:
        names = []
    return list(dict.fromkeys(names + _interpolated(line.text)))


def _names(expr: str) -> list[str]:
    """Variables an expression reads, lowercased, in order."""
    words = (m.group("word") for m in _TOKEN_RE.finditer(expr))
    return [w.lower() for w in words if w and w.lower() not in ("true", "false")]


def _conditions(args: str) -> list[str]:
    """Conditions of an *if, *elseif or *selectable_if line. An option line,
    "(c) #text" with perhaps more *if or *selectable_if before the #, gives only
    its conditions; any other line is one condition."""
    found: list[str] = []
    rest = args
    while not rest.startswith("#"):
        end = matching_paren(rest, 0) if rest.startswith("(") else None
        if end is None:
            return [args]
        found.append(rest[: end + 1])
        rest = rest[end + 1 :].lstrip()
        prefix = _OPTION_PREFIX_RE.match(rest)
        if prefix:
            rest = rest[prefix.end() :]
        elif not rest.startswith("#"):
            return [args]
    return found


def _jump_names(args: str, labels: int) -> list[str]:
    """Variables in a jump's {...} label or scene references and in its arguments."""
    names: list[str] = []
    rest = args
    for _ in range(labels):
        rest = rest.lstrip()
        if rest.startswith("{"):
            end = _closing_curly(rest, 1)
            if end is None:
                return names + _names(rest)
            names += _names(rest[1:end])
            rest = rest[end + 1 :]
        else:
            rest = rest[_WORD_RE.match(rest).end() :]
    return names + _names(rest)


def _interpolated(text: str) -> list[str]:
    """Variables read by ${...} and @{...} in text, including ones nested in @{...} options."""
    names: list[str] = []
    for m in _INTERPOLATION_RE.finditer(text):
        end = _closing_curly(text, m.end())
        if end is None:
            continue
        body = text[m.end() : end]
        names += _names(body if m.group(1) == "$" else _multireplace_test(body))
    return names


def _multireplace_test(body: str) -> str:
    """The value an @{...} picks its option by: a (expression) or the first word."""
    stripped = body.lstrip()
    if stripped.startswith("("):
        end = matching_paren(stripped, 0)
        return stripped[1:end] if end is not None else stripped
    return body.split(" ", 1)[0]


def _closing_curly(text: str, start: int) -> int | None:
    """Index of the "}" that closes a "{" just before text[start], counting nested pairs
    as the game's Scene.prototype.replaceVariables does."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            if not depth:
                return i
            depth -= 1
    return None
