"""A save's current page: the scene code the game runs when it loads the save.

A state save names its scene in stats.sceneName and holds lineNum at the top
level: the 0-based index of the first scene line the game runs when it loads
the save (restoreGame in the game's deploy/util.js, Scene.prototype.resetPage in
deploy/scene.js). The page runs from that line to the end of the scene, and its
lines are numbered from 1, as in the scene file.

The game can leave the scene before it shows anything. When the lines it runs
first only set values or name labels and lead to a *goto_scene, or to a *finish
with a next scene in startup's *scene_list, the page is the target scene's, from
its first line or the jump's label (Scene.prototype.goto_scene and finish). The
game starts that scene with new temps, so only the save's stats apply there. The
reader does not follow a jump whose scene or label is computed, nor a
*redirect_scene, which the game runs only from the stats screen.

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
from itertools import pairwise

from .choicescript import STARTUP, Line, matching_paren, parse_lines, parse_scene_list, unwrap

# Commands the game runs without showing anything or choosing the next line
# (*comment lines are not in parse_lines at all).
_QUIET = frozenset({"label", "set", "temp", "setref", "delete", "rand", "save_checkpoint"})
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
class Jump:
    scene: str  # a scene the game left before it showed the page
    lines: tuple[PageLine, ...]  # the lines it ran there, the *goto_scene or *finish last


@dataclass(frozen=True)
class Page:
    scene: str
    line: int  # 1-based number of the line the game runs first in `scene`
    lines: tuple[PageLine, ...]  # from `line` to the end of the scene
    variables: tuple[Variable, ...]  # used by `lines`, in order of first use
    jumps: tuple[Jump, ...] = ()  # from the save's line to `scene`; empty when it is the save's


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
    raw, parsed = _scene_lines(scenes[scene], index)
    if index >= len(raw):
        shown = len(raw) - 1 if len(raw) > 1 and raw[-1] == "" else len(raw)
        raise PageError(
            f"line {index + 1} is past the end of scene {scene}, which has {shown} lines"
        )
    temps = save.get("temps")
    temps = temps if isinstance(temps, dict) else {}
    jumps: list[Jump] = []
    starts = {(scene, index)}
    while (jump := _jump(parsed, index + 1, scene, scenes)) is not None:
        end, target, label = jump
        jumps.append(Jump(scene, _page_lines(raw, parsed, index + 1, end)))
        raw, parsed, index = _enter(scenes, target, label, f"{scene} line {end}")
        scene, temps = target, {}  # the game starts the scene with new temps
        if (scene, index) in starts:
            first = f"{jumps[0].scene} line {jumps[0].lines[0].number}"
            raise PageError(f"the scene jumps from {first} go round in a loop")
        starts.add((scene, index))
    lines = _page_lines(raw, parsed, index + 1, len(raw))
    uses: dict[str, list[int]] = {}
    for line in lines:
        for name in line.names:
            uses.setdefault(name, []).append(line.number)
    variables = tuple(
        Variable(name, *_value(name, temps, stats), tuple(numbers))
        for name, numbers in uses.items()
    )
    return Page(scene=scene, line=index + 1, lines=lines, variables=variables, jumps=tuple(jumps))


def _scene_lines(text: str, index: int) -> tuple[list[str], list[Line]]:
    """A scene's lines as written, for a page from 0-based line `index`, and parsed."""
    text = text.removeprefix("﻿")
    raw = re.split(r"\r?\n", text)  # as the game's Scene.prototype.loadLines splits
    if len(raw) > 1 and raw[-1] == "" and index < len(raw) - 1:
        raw.pop()  # the end of the last line, not a line of its own
    return raw, parse_lines(text)


def _enter(
    scenes: dict[str, str], target: str, label: str | None, where: str
) -> tuple[list[str], list[Line], int]:
    """A jump's target scene as _scene_lines gives it, and the 0-based index of the
    line the game runs first there: 0, or the label's line (Scene.prototype.execute)."""
    if target not in scenes:
        raise PageError(f"scene {target}, which {where} goes to, is not in the game's files")
    raw, parsed = _scene_lines(scenes[target], 0)
    if label is None:
        return raw, parsed, 0
    for line in parsed:
        if line.command == "label" and line.args.lower() == label.lower():
            return raw, parsed, line.number - 1
    raise PageError(f"scene {target} has no label {label}, which {where} goes to")


def _page_lines(raw: list[str], parsed: list[Line], first: int, last: int) -> tuple[PageLine, ...]:
    """Lines `first` to `last`, numbered from 1, with the variables each uses."""
    by_number = {line.number: line for line in parsed if first <= line.number <= last}
    return tuple(
        PageLine(n, raw[n - 1], tuple(_line_names(by_number[n])) if n in by_number else ())
        for n in range(first, last + 1)
    )


def _jump(
    parsed: list[Line], first: int, scene: str, scenes: dict[str, str]
) -> tuple[int, str, str | None] | None:
    """(line number, scene, label or None) of the jump the game runs from line `first`
    before it shows anything, or None when it shows the page in this scene.

    Only _QUIET lines at one indent may come before the jump. A *finish goes to the
    next scene in startup's *scene_list; after the last one the game ends.
    """
    run = [line for line in parsed if line.number >= first]
    for line in run:
        if line.indent != run[0].indent:
            return None
        if line.command in _QUIET:
            continue
        if line.command == "goto_scene" and line.args and not re.search(r"[\[{]", line.args):
            target, label = (*line.args.split(None, 2), None)[:2]
            return line.number, target, label
        if line.command == "finish" and STARTUP in scenes:
            order = parse_scene_list(parse_lines(scenes[STARTUP]))
            target = dict(pairwise(order)).get(scene)
            return (line.number, target, None) if target is not None else None
        return None
    return None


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
