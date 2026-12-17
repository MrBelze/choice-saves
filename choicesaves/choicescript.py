"""Parse ChoiceScript scenes: declared stats, played scenes, stat changes and the stats screen.

The rules follow the game's own interpreter (deploy/scene.js in the Electron
builds). Details and known gaps are in docs/planning/stat-tool.md. This
module works on scene text only; it never touches files.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise

STARTUP = "startup"
STATS_SCENE = "choicescript_stats"

# SetOp and SetSpec kinds
FAIRMATH = "fairmath"  # %+ / %-; amount is signed, None when computed
ADD = "add"  # + / -; amount is signed, None when computed
SET = "set"  # a literal number; amount is the value
RANGE = "range"  # *input_number / *rand with literal bounds; low and high
EXPR = "expr"  # an expression or another variable
OTHER = "other"  # *, /, ^, &, #, modulo
TYPE = "type"  # a literal string or true/false

_COMMAND_RE = re.compile(r"\*(\w+)\s*(.*)$", re.S)
_INDENT_RE = re.compile(r"[ \t]*")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")  # ChoiceScript has no negative number token
_SIGNED_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')
_WORD_RE = re.compile(r"[A-Za-z_]\w*")
_REUSE = ("hide_reuse", "disable_reuse", "allow_reuse")
CONDITIONAL = ("if", "elseif", "else")
_BRANCHES = ("elseif", "else")
CHOICES = ("choice", "fake_choice")
_ALIASES = {"elsif": "elseif"}  # other names the interpreter accepts for a command
_SCENE_JUMPS = ("goto_scene", "gosub_scene", "redirect_scene", "goto_random_scene")
_CHART_ROW_RE = re.compile(r"(text|percent|opposed_pair)\s+(.*)$", re.I | re.S)
_MARKUP_RE = re.compile(r"\[/?[bi]\]", re.I)


class ChoiceScriptError(ValueError):
    """The scenes cannot be analysed at all (for example, no startup scene)."""


@dataclass(frozen=True)
class Line:
    number: int  # 1-based line number in the file
    indent: int  # count of leading spaces or tabs
    text: str  # the line without surrounding whitespace
    command: str | None  # lowercased name for "*command" lines ("elseif" for *elsif), else None
    args: str  # text after the command, stripped


@dataclass(frozen=True)
class Declared:
    name: str
    value: int | float | str | bool | None
    kind: str  # "number", "text", "boolean" or "unknown"
    line: int


@dataclass(frozen=True)
class SetSpec:
    target: str | None  # lowercased stat name; None when the target is computed
    kind: str
    amount: int | float | None = None
    low: int | None = None
    high: int | None = None


@dataclass(frozen=True)
class SetOp:
    stat: str
    scene: str
    line: int
    kind: str
    amount: int | float | None = None
    low: int | None = None
    high: int | None = None
    guard: int | float | None = None  # lowest value after a guarded subtract
    calls: int = 1  # times the op counts: call sites of the subroutine it is in
    subroutine: str | None = None  # "scene" or "scene/label" when inside a subroutine
    text: str = ""  # the source line, for reports


@dataclass(frozen=True)
class Shadow:
    stat: str  # a declared stat hidden by a *temp of the same name
    scene: str
    line: int


@dataclass(frozen=True)
class ChartRow:
    stat: str
    bar: str  # "percent", "text", "opposed_pair", "condition" or "expression"
    label: str | None
    opposed_label: str | None
    conditional: bool  # the row sits inside an *if, *elseif or *else block
    scene: str
    line: int

    @property
    def is_mention(self) -> bool:
        """The stat is only named in a condition or expression, not shown as a row."""
        return self.bar in ("condition", "expression")

    @property
    def shown_label(self) -> str | None:
        """The row's label as shown; "Left / Right" for an opposed pair."""
        if self.opposed_label is None:
            return self.label
        return f"{self.label} / {self.opposed_label}"


@dataclass(frozen=True)
class Note:
    scene: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.scene}:{self.line}: {self.message}"


@dataclass(frozen=True)
class Game:
    declared: dict[str, Declared]  # in *create order
    scene_list: tuple[str, ...]
    played: tuple[str, ...]  # scene_list order, then scenes found by jumps
    unplayed: tuple[str, ...]  # sorted
    gosub_scenes: dict[str, int]  # scenes reached only by *gosub_scene -> call sites
    ops: tuple[SetOp, ...]  # stat changes in played scenes
    shadows: tuple[Shadow, ...]
    chart: tuple[ChartRow, ...]  # one per stat, in stats screen order
    stats_screen: tuple[str, ...]  # scenes read for the stats screen
    notes: tuple[Note, ...]  # game-level warnings
    lines: dict[str, list[Line]]  # every scene, parsed


# --- lines ------------------------------------------------------------------


def scene_lines(text: str) -> list[str]:
    """A scene's lines as the game's Scene.prototype.loadLines splits them, without a
    byte order mark: item N - 1 is line N."""
    return re.split(r"\r?\n", text.removeprefix("﻿"))


def parse_lines(text: str) -> list[Line]:
    """Non-blank lines of a scene, without *comment lines."""
    lines: list[Line] = []
    for number, raw in enumerate(scene_lines(text), 1):
        content = raw.strip()
        if not content:
            continue
        indent = len(_INDENT_RE.match(raw).group())
        m = _COMMAND_RE.match(content)
        command, args = (_command_name(m), m.group(2).strip()) if m else (None, "")
        if command == "comment":
            continue
        lines.append(Line(number, indent, content, command, args))
    return lines


def _command_name(m: re.Match) -> str:
    """Lowercased command name of a _COMMAND_RE match, with aliases such as *elsif resolved."""
    name = m.group(1).lower()
    return _ALIASES.get(name, name)


def unwrap(line: Line) -> tuple[str | None, str]:
    """Command and args with *hide_reuse, *disable_reuse and *allow_reuse prefixes removed."""
    command, args = line.command, line.args
    while command in _REUSE and args.startswith("*"):
        m = _COMMAND_RE.match(args)
        if not m:
            break
        command, args = _command_name(m), m.group(2).strip()
    return command, args


def first_word(args: str) -> str:
    parts = args.split(None, 1)
    return parts[0] if parts else ""


def scene_jumps(
    lines: list[Line], commands: tuple[str, ...] = _SCENE_JUMPS
) -> Iterator[tuple[Line, str, str]]:
    """(line, target scene, label) for each line whose command is in `commands`, by
    default every *goto_scene, *gosub_scene, *redirect_scene and *goto_random_scene.
    A *goto_random_scene gives one item per listed scene. Missing parts are ""."""
    for i, line in enumerate(lines):
        if line.command not in commands:
            continue
        if line.command == "goto_random_scene":
            for target in _random_scenes(lines, i):
                yield line, target, ""
            continue
        target, label = (*line.args.split(None, 2), "", "")[:2]
        yield line, target, label


def _random_scenes(lines: list[Line], i: int) -> list[str]:
    """Scenes listed on the indented lines below the *goto_random_scene at lines[i].

    Each line is a scene name, optionally after *allow_reuse or *if (condition)
    prefixes (Scene.prototype.parseGotoRandomScene).
    """
    head = lines[i]
    names: list[str] = []
    for line in lines[i + 1 :]:
        if line.indent <= head.indent:
            break
        text = line.text
        while True:
            m = re.match(r"\*allow_reuse\b\s*", text, re.I)
            if m:
                text = text[m.end() :]
                continue
            m = re.match(r"\*if\s*(?=\()", text, re.I)
            end = matching_paren(text, m.end()) if m else None
            if end is not None:
                text = text[end + 1 :].strip()
                continue
            break
        names.append(first_word(text))
    return names


def matching_paren(text: str, start: int) -> int | None:
    """Index of the ")" that closes the "(" at text[start], skipping strings."""
    depth = 0
    i = start
    while i < len(text):
        c = text[i]
        if c == '"':
            m = _STRING_RE.match(text, i)
            if not m:
                return None
            i = m.end()
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def condition(line: Line) -> str | None:
    """Condition of an *if, *elseif or *selectable_if line, block or option form."""
    command, args = unwrap(line)
    if command not in ("if", "elseif", "selectable_if"):
        return None
    return _option_condition(args) or args


def is_option(line: Line) -> bool:
    """A choice option: "#text", "*if (c) #text", "*selectable_if (c) #text", or a
    *hide_reuse/*disable_reuse/*allow_reuse prefix on one of those."""
    if line.text.startswith("#"):
        return True
    command, args = unwrap(line)
    if command in _REUSE:
        return args.startswith("#")
    return command in ("if", "selectable_if") and _option_condition(args) is not None


def _option_condition(args: str) -> str | None:
    """The "(condition)" of an option written "(condition) #text", else None."""
    if args.startswith("("):
        end = matching_paren(args, 0)
        if end is not None and args[end + 1 :].lstrip().startswith("#"):
            return args[: end + 1]
    return None


# --- values and *set --------------------------------------------------------


def literal(text: str) -> tuple[int | float | str | bool | None, str]:
    """Value and kind of a *create value: a number, "string" or true/false."""
    if _SIGNED_NUMBER_RE.fullmatch(text):
        return _number(text), "number"
    if _STRING_RE.fullmatch(text):
        return re.sub(r"\\(.)", r"\1", text[1:-1]), "text"
    if text.lower() in ("true", "false"):
        return text.lower() == "true", "boolean"
    return None, "unknown"


def _number(text: str) -> int | float:
    return float(text) if "." in text else int(text)


def _signed(sign: str, amount: str) -> int | float | None:
    if not _NUMBER_RE.fullmatch(amount):
        return None
    value = _number(amount)
    return -value if sign == "-" else value


def classify_set(args: str) -> SetSpec:
    """Target and kind of a *set line's arguments (Scene.prototype.set)."""
    m = re.match(r"(\w+)(.*)$", args, re.S)
    if not m or m.group(2).lstrip().startswith("["):
        return SetSpec(None, EXPR)
    target, rest = m.group(1).lower(), m.group(2).strip()
    fair = re.fullmatch(r"%\s*([+-])\s*(.*)", rest, re.S)
    if fair:
        return SetSpec(target, FAIRMATH, _signed(fair.group(1), fair.group(2).strip()))
    add = re.fullmatch(r"([+-])\s*(.*)", rest, re.S)
    if add:
        return SetSpec(target, ADD, _signed(add.group(1), add.group(2).strip()))
    if re.match(r"[*/^&#]|modulo\b", rest, re.I):
        return SetSpec(target, OTHER)
    if _NUMBER_RE.fullmatch(rest):
        return SetSpec(target, SET, _number(rest))
    if _STRING_RE.fullmatch(rest) or rest.lower() in ("true", "false"):
        return SetSpec(target, TYPE)
    return SetSpec(target, EXPR)


def classify_range(args: str) -> SetSpec:
    """Target and range of an *input_number or *rand line."""
    m = re.fullmatch(r"(\w+)\s+(\S+)\s+(\S+)", args)
    if not m:
        word = re.match(r"\w+", args)
        return SetSpec(word.group().lower() if word else None, EXPR)
    target, low, high = m.group(1).lower(), m.group(2), m.group(3)
    if _SIGNED_NUMBER_RE.fullmatch(low) and _SIGNED_NUMBER_RE.fullmatch(high):
        if "." not in low + high:
            return SetSpec(target, RANGE, low=int(low), high=int(high))
    return SetSpec(target, EXPR)


def _set_spec(line: Line) -> SetSpec | None:
    """What a *set, *input_number or *rand line does to its target; None for other lines."""
    if line.command == "set":
        return classify_set(line.args)
    if line.command in ("input_number", "rand"):
        return classify_range(line.args)
    return None


# --- conditions and guards --------------------------------------------------


def _strip_parens(text: str) -> str:
    text = text.strip()
    while text.startswith("(") and matching_paren(text, 0) == len(text) - 1:
        text = text[1:-1].strip()
    return text


def _split_top(text: str, word: str) -> list[str]:
    """Split on a keyword (and/or) outside parentheses and strings."""
    parts: list[str] = []
    depth = 0
    start = 0
    i = 0
    n = len(word)
    while i < len(text):
        c = text[i]
        if c == '"':
            m = _STRING_RE.match(text, i)
            i = m.end() if m else len(text)
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif (
            depth == 0
            and text[i : i + n].lower() == word
            and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_"))
            and (i + n == len(text) or not (text[i + n].isalnum() or text[i + n] == "_"))
        ):
            parts.append(text[start:i])
            start = i + n
            i += n
            continue
        i += 1
    parts.append(text[start:])
    return [p.strip() for p in parts]


def _parts(cond: str, split_on: str, blocked_by: str) -> list[str]:
    """Parts of a condition split on `split_on` outside parentheses and strings, at
    every level; [] when a `blocked_by` at the top level decides it."""
    cond = _strip_parens(cond)
    if len(_split_top(cond, blocked_by)) > 1:
        return []
    parts = _split_top(cond, split_on)
    if len(parts) == 1:
        return [cond]
    out: list[str] = []
    for part in parts:
        out.extend(_parts(part, split_on, blocked_by))
    return out


def conjuncts(cond: str) -> list[str]:
    """Parts of a condition that must all be true; [] when an "or" decides it."""
    return _parts(cond, "and", "or")


def disjuncts(cond: str) -> list[str]:
    """Parts of a condition that are all false when it is false; [] when an "and"
    decides it."""
    return _parts(cond, "or", "and")


_COMPARE = r"(>=|<=|!=|>|<|=)"
_MIRROR = {">": "<", ">=": "<=", "<": ">", "<=": ">=", "=": "=", "!=": "!="}
_NEGATE = {">": "<=", ">=": "<", "=": "!=", "<": ">=", "<=": ">", "!=": "="}
_FLOOR = {">": 1, ">=": 0, "=": 0}  # lowest value of the stat, minus k, when "stat <op> k"


def _comparison(conj: str, stat: str) -> tuple[str, int] | None:
    """(op, k) when `conj` compares `stat` with a literal integer, as "stat <op> k"."""
    conj = _strip_parens(conj)
    m = re.fullmatch(r"(\w+)\s*" + _COMPARE + r"\s*(-?\d+)", conj)
    if m and m.group(1).lower() == stat:
        return m.group(2), int(m.group(3))
    m = re.fullmatch(r"(-?\d+)\s*" + _COMPARE + r"\s*(\w+)", conj)
    if m and m.group(3).lower() == stat:
        return _MIRROR[m.group(2)], int(m.group(1))
    return None


def lower_bound(conj: str, stat: str, holds: bool = True) -> int | None:
    """Lowest value of `stat` when the comparison `conj` is true (or, with
    holds=False, false), if it bounds it."""
    found = _comparison(conj, stat)
    if found is None:
        return None
    op = found[0] if holds else _NEGATE[found[0]]
    return found[1] + _FLOOR[op] if op in _FLOOR else None


# --- block structure ----------------------------------------------------------


def block_tree(lines: list[Line]) -> tuple[list[int], list[list[int]]]:
    """Each line's parent and children by indentation, as indexes into `lines`.
    Top-level lines have the parent len(lines), and children[len(lines)] lists them."""
    root = len(lines)
    parents: list[int] = []
    children: list[list[int]] = [[] for _ in range(root + 1)]
    stack: list[int] = []
    for i, line in enumerate(lines):
        while stack and lines[stack[-1]].indent >= line.indent:
            stack.pop()
        parent = stack[-1] if stack else root
        parents.append(parent)
        children[parent].append(i)
        stack.append(i)
    return parents, children


def is_chain(line: Line, command: str) -> bool:
    """Whether the line is the *if, *elseif or *else `command` of an *if chain, not
    an option written "*if (c) #text"."""
    return unwrap(line)[0] == command and not is_option(line)


def statements(nodes: list[int], lines: list[Line]) -> list[list[int]]:
    """Sibling lines grouped into statements: an *if, its *elseif lines and its
    *else form one statement; any other line is a statement on its own."""
    out: list[list[int]] = []
    for node in nodes:
        line = lines[node]
        if out and line.command in _BRANCHES and is_chain(line, line.command):
            head = lines[out[-1][0]]
            if is_chain(head, "if") and lines[out[-1][-1]].command != "else":
                out[-1].append(node)
                continue
        out.append([node])
    return out


def choice_options(nodes: list[int], lines: list[Line], children: list[list[int]]) -> list[int]:
    """Options among the lines of a *choice block, including options inside
    *if/*elseif/*else blocks."""
    found: list[int] = []
    for node in nodes:
        line = lines[node]
        if is_option(line):
            found.append(node)
        elif unwrap(line)[0] in CONDITIONAL:
            found.extend(choice_options(children[node], lines, children))
    return found


# --- guard floors -------------------------------------------------------------


class _Guards:
    """Guard floors for the subtracts of one scene.

    A guard is a condition of an enclosing line that bounds the stat from below
    (docs/planning/stat-tool.md, `*set` rule 5). The game checks it once, so every
    subtract of the stat that can run between it and a subtract lowers that
    subtract's floor (T52). Increases are left out, which can only lower the floor.
    A *goto back to an earlier line of the block and a *gosub are not followed (D03).
    """

    def __init__(self, lines: list[Line]):
        self.lines = lines
        self.root = len(lines)
        self.parents, self.children = block_tree(lines)
        self._statements: dict[int, list[list[int]]] = {}  # parent -> its statements
        self._position: dict[int, int] = {}  # line -> index of its statement
        self._drops: dict[tuple[str, int], int | float | None] = {}  # (stat, head) -> drop

    def floor(self, stat: str, idx: int, decrease: int | float) -> int | float | None:
        """Lowest value after subtracting `decrease` on line `idx`."""
        best: int | float | None = None
        drop = decrease  # most the stat can fall between `parent` and the subtract's end
        node = idx
        while (parent := self.parents[node]) != self.root:
            if unwrap(self.lines[parent])[0] not in CHOICES and not is_option(self.lines[node]):
                # earlier statements of the block can run first; earlier branches
                # of node's own *if chain and other options of a *choice cannot
                for statement in self._statements_of(parent)[: self._position[node]]:
                    step = self._statement_drop(stat, statement)
                    if step is None:
                        return best  # no floor from this guard or any above it
                    drop += step
            bounds = self._bounds(stat, parent)
            if bounds:
                floor = max(bounds) - drop
                best = floor if best is None else max(best, floor)
            node = parent
        return best

    def _statements_of(self, parent: int) -> list[list[int]]:
        found = self._statements.get(parent)
        if found is None:
            found = self._statements[parent] = statements(self.children[parent], self.lines)
            for k, statement in enumerate(found):
                for node in statement:
                    self._position[node] = k
        return found

    def _bounds(self, stat: str, node: int) -> list[int]:
        """Lowest values of `stat` inside the block of line `node`: from its own
        condition, and in an *elseif or *else from the earlier conditions of its
        chain, which are false there (T53)."""
        line = self.lines[node]
        cond = condition(line)
        found = [lower_bound(part, stat) for part in conjuncts(cond)] if cond else []
        if is_chain(line, "elseif") or is_chain(line, "else"):
            statement = self._statements_of(self.parents[node])[self._position[node]]
            for earlier in statement[: statement.index(node)]:
                cond = condition(self.lines[earlier]) or ""
                found += [lower_bound(part, stat, holds=False) for part in disjuncts(cond)]
        return [bound for bound in found if bound is not None]

    def _statement_drop(self, stat: str, statement: list[int]) -> int | float | None:
        """Most that `stat` can fall over one statement: an *if chain counts as its
        largest branch. None when a line changes the stat other than by a literal add."""
        key = (stat, statement[0])
        if key not in self._drops:
            if is_chain(self.lines[statement[0]], "if"):
                drops = [self._block_drop(stat, branch) for branch in statement]
            else:
                drops = [self._line_drop(stat, statement[0])]
            self._drops[key] = None if None in drops else max(drops)
        return self._drops[key]

    def _block_drop(self, stat: str, parent: int) -> int | float | None:
        """Most that `stat` can fall over the lines under `parent`, run in order."""
        total: int | float = 0
        for statement in self._statements_of(parent):
            step = self._statement_drop(stat, statement)
            if step is None:
                return None
            total += step
        return total

    def _line_drop(self, stat: str, node: int) -> int | float | None:
        """Most that `stat` can fall over one line and the block under it; a *choice
        counts as its largest option."""
        line = self.lines[node]
        spec = _set_spec(line)
        own: int | float = 0
        if spec is not None and spec.target == stat:
            if spec.kind != ADD or spec.amount is None:
                return None
            own = max(0, -spec.amount)
        if unwrap(line)[0] in CHOICES:
            options = choice_options(self.children[node], self.lines, self.children)
            drops = [self._block_drop(stat, option) for option in options]
            inner = None if None in drops else max(drops, default=0)
        else:
            inner = self._block_drop(stat, node)
        return None if inner is None else own + inner


def names_in(expr: str) -> list[str]:
    """Lowercased variable-like words in an expression, outside string literals."""
    return [w.lower() for w in _WORD_RE.findall(_STRING_RE.sub('""', expr))]


# --- the game ---------------------------------------------------------------


def parse_game(scenes: dict[str, str]) -> Game:
    if STARTUP not in scenes:
        raise ChoiceScriptError("the game has no startup scene")
    lines = {name: parse_lines(text) for name, text in scenes.items()}
    notes: list[Note] = []
    declared = _declared(lines, notes)
    scene_list = parse_scene_list(lines[STARTUP])
    played, gosub_scenes = _played(lines, scene_list, notes)
    ops: list[SetOp] = []
    shadows: list[Shadow] = []
    for scene in played:
        _scene_ops(scene, lines[scene], declared, gosub_scenes, ops, shadows, notes)
    screens = _stats_screen_scenes(lines, set(played))
    chart = _chart(lines, screens, declared, notes)
    return Game(
        declared=declared,
        scene_list=scene_list,
        played=tuple(played),
        unplayed=tuple(sorted(set(lines) - set(played))),
        gosub_scenes=gosub_scenes,
        ops=tuple(ops),
        shadows=tuple(shadows),
        chart=chart,
        stats_screen=screens,
        notes=tuple(notes),
        lines=lines,
    )


def _declared(lines: dict[str, list[Line]], notes: list[Note]) -> dict[str, Declared]:
    declared: dict[str, Declared] = {}
    for line in lines[STARTUP]:
        if line.command != "create":
            continue
        m = re.match(r"(\w+)\s*(.*)$", line.args, re.S)
        if not m:
            notes.append(Note(STARTUP, line.number, "*create without a name"))
            continue
        name, raw = m.group(1).lower(), m.group(2).strip()
        value, kind = literal(raw)
        if kind == "unknown":
            notes.append(
                Note(STARTUP, line.number, f"*create {name}: value {raw!r} is not understood")
            )
        if name in declared:
            notes.append(Note(STARTUP, line.number, f"{name} is declared twice; the first counts"))
            continue
        declared[name] = Declared(name, value, kind, line.number)
    for scene, scene_lines in lines.items():
        if scene == STARTUP:
            continue
        for line in scene_lines:
            if line.command == "create":
                notes.append(Note(scene, line.number, "*create outside startup is ignored"))
    return declared


def finish_targets(scenes: dict[str, str]) -> dict[str, str]:
    """The scene a *finish goes to from each scene in startup's *scene_list: the next
    one. The last one, and a scene outside the list, have none."""
    return dict(pairwise(parse_scene_list(parse_lines(scenes.get(STARTUP, "")))))


def parse_scene_list(startup: list[Line]) -> tuple[str, ...]:
    """Scene names under startup's *scene_list, in order, each once."""
    for i, line in enumerate(startup):
        if line.command != "scene_list":
            continue
        names: list[str] = []
        for child in startup[i + 1 :]:
            if child.indent <= line.indent:
                break
            name = child.text.lstrip("$").strip()
            if name and name not in names:
                names.append(name)
        return tuple(names)
    return ()


def _played(
    lines: dict[str, list[Line]], scene_list: tuple[str, ...], notes: list[Note]
) -> tuple[list[str], dict[str, int]]:
    """Played scenes, and the scenes reached only by *gosub_scene with their call sites."""
    played: list[str] = [STARTUP]
    for name in scene_list:
        if name == STARTUP:
            continue
        if name not in lines:
            notes.append(Note(STARTUP, 0, f"scene '{name}' in *scene_list not found"))
        elif name not in played:
            played.append(name)
    entered = set(played)  # scenes entered other than by *gosub_scene
    gosub_sites: Counter[str] = Counter()
    i = 0
    while i < len(played):
        scene = played[i]
        i += 1
        for line, target, _ in scene_jumps(lines[scene]):
            if not target or target.startswith("{"):
                notes.append(Note(scene, line.number, f"*{line.command} with a computed target"))
                continue
            if line.command == "gosub_scene":
                gosub_sites[target] += 1
            else:
                entered.add(target)
            if target not in lines:
                notes.append(Note(scene, line.number, f"scene '{target}' not found"))
            elif target not in played:
                played.append(target)
    gosub_only = {s: n for s, n in gosub_sites.items() if s in played and s not in entered}
    return played, gosub_only


def _subroutine_sections(lines: list[Line]) -> list[tuple[int, int, str, int]]:
    """(start, end, label, call sites) for each *gosub target whose section has a *return."""
    sites = Counter(first_word(line.args).lower() for line in lines if line.command == "gosub")
    labels = [(i, line) for i, line in enumerate(lines) if line.command == "label"]
    sections: list[tuple[int, int, str, int]] = []
    for k, (i, line) in enumerate(labels):
        name = first_word(line.args).lower()
        if not sites.get(name):
            continue
        end = next((j for j, other in labels[k + 1 :] if other.indent <= line.indent), len(lines))
        if any(other.command == "return" for other in lines[i + 1 : end]):
            sections.append((i, end, name, sites[name]))
    return sections


def _scene_ops(
    scene: str,
    lines: list[Line],
    declared: dict[str, Declared],
    gosub_scenes: dict[str, int],
    ops: list[SetOp],
    shadows: list[Shadow],
    notes: list[Note],
) -> None:
    temps: set[str] = set()
    for line in lines:
        name = first_word(line.args).lower()
        if line.command == "temp" and name in declared and name not in temps:
            temps.add(name)
            shadows.append(Shadow(name, scene, line.number))
    sections = _subroutine_sections(lines)
    guards = _Guards(lines)
    for idx, line in enumerate(lines):
        if line.command == "setref":
            notes.append(Note(scene, line.number, "*setref: any stat may change here"))
            continue
        spec = _set_spec(line)
        if spec is None:
            continue
        if spec.target is None:
            notes.append(
                Note(scene, line.number, "*set with a computed target: any stat may change")
            )
            continue
        if spec.target not in declared or spec.target in temps:
            continue
        guard = None
        if spec.kind == ADD and spec.amount is not None and spec.amount < 0:
            guard = guards.floor(spec.target, idx, -spec.amount)
        calls, subroutine = 1, None
        if scene in gosub_scenes:
            calls, subroutine = gosub_scenes[scene], scene
        inner = [s for s in sections if s[0] < idx < s[1]]
        if inner:
            _, _, label, sites = max(inner)
            calls, subroutine = calls * sites, f"{scene}/{label}"
        ops.append(
            SetOp(
                stat=spec.target,
                scene=scene,
                line=line.number,
                kind=spec.kind,
                amount=spec.amount,
                low=spec.low,
                high=spec.high,
                guard=guard,
                calls=calls,
                subroutine=subroutine,
                text=line.text,
            )
        )


# --- stats screen -----------------------------------------------------------


def _stats_screen_scenes(lines: dict[str, list[Line]], played: set[str]) -> tuple[str, ...]:
    """choicescript_stats and the unplayed scenes it reaches by *goto_scene or *gosub_scene."""
    if STATS_SCENE not in lines:
        return ()
    order = [STATS_SCENE]
    i = 0
    while i < len(order):
        for _, target, _ in scene_jumps(lines[order[i]], ("goto_scene", "gosub_scene")):
            if target in lines and target not in played and target not in order:
                order.append(target)
        i += 1
    return tuple(order)


def _clean_label(label: str) -> str:
    return _MARKUP_RE.sub("", label).strip()


def _chart_variable(data: str) -> tuple[str, str]:
    """Variable and label of a percent or text row (parseStatChart)."""
    if not re.search(r"\s", data):
        return data, data
    if data.startswith("("):
        end = matching_paren(data, 0)
        if end is not None:
            variable = data[1:end].strip()
            return variable, data[end + 1 :].strip() or variable
    m = re.match(r"(\S+)\s+(.*)$", data, re.S)
    return m.group(1), m.group(2).strip()


def _parse_chart(
    lines: list[Line], i: int, scene: str, conditional: bool, notes: list[Note]
) -> tuple[list[tuple[str, ChartRow]], int]:
    """Rows of the *stat_chart at lines[i] as (variable, row), and the index after it."""
    head = lines[i]
    j = i + 1
    if j >= len(lines) or lines[j].indent <= head.indent:
        notes.append(Note(scene, head.number, "*stat_chart has no rows"))
        return [], j
    row_indent = lines[j].indent

    def child(k: int, deeper_than: int) -> Line | None:
        return lines[k] if k < len(lines) and lines[k].indent > deeper_than else None

    rows: list[tuple[str, ChartRow]] = []
    while j < len(lines) and lines[j].indent > head.indent:
        line = lines[j]
        if line.indent != row_indent:
            notes.append(Note(scene, line.number, "*stat_chart line at an unexpected indent"))
            j += 1
            continue
        m = _CHART_ROW_RE.match(line.text)
        if not m:
            notes.append(Note(scene, line.number, "*stat_chart row is not percent, text or pair"))
            j += 1
            continue
        bar, data = m.group(1).lower(), m.group(2).strip()
        right: str | None = None
        if bar == "opposed_pair":
            variable = data
            l1 = child(j + 1, row_indent)
            l2 = child(j + 2, row_indent)
            if l1 is None:
                notes.append(Note(scene, line.number, "opposed_pair has no labels"))
                label, j = data, j + 1
            elif l2 is None or l2.indent < l1.indent:
                label, right, j = data, l1.text, j + 2
            elif l2.indent == l1.indent:
                label, right, j = l1.text, l2.text, j + 3
            else:
                l3 = child(j + 3, row_indent)
                l4 = child(j + 4, row_indent)
                label = l1.text
                right = l3.text if l3 is not None and l3.indent == l1.indent else None
                j += 3 + (l3 is not None) + (l4 is not None and l4.indent > l1.indent)
        else:
            variable, label = _chart_variable(data)
            j += 1
            if child(j, row_indent) is not None:
                j += 1  # a definition line, not the label
        rows.append(
            (
                variable,
                ChartRow(
                    stat=variable.lower(),
                    bar=bar,
                    label=_clean_label(label),
                    opposed_label=_clean_label(right) if right is not None else None,
                    conditional=conditional,
                    scene=scene,
                    line=line.number,
                ),
            )
        )
    return rows, j


def _chart(
    lines: dict[str, list[Line]],
    screens: tuple[str, ...],
    declared: dict[str, Declared],
    notes: list[Note],
) -> tuple[ChartRow, ...]:
    rows: dict[str, tuple[tuple[int, int], ChartRow]] = {}
    mentions: dict[str, tuple[tuple[int, int], ChartRow]] = {}

    def mention(names: list[str], bar: str, scene: str, number: int, conditional: bool) -> None:
        for name in names:
            if name in declared and name not in mentions:
                row = ChartRow(name, bar, None, None, conditional, scene, number)
                mentions[name] = ((s, number), row)

    for s, scene in enumerate(screens):
        scene_lines = lines[scene]
        stack: list[Line] = []
        i = 0
        while i < len(scene_lines):
            line = scene_lines[i]
            while stack and stack[-1].indent >= line.indent:
                stack.pop()
            if line.command == "stat_chart":
                conditional = any(unwrap(a)[0] in CONDITIONAL for a in stack)
                found, i = _parse_chart(scene_lines, i, scene, conditional, notes)
                for variable, row in found:
                    position = (s, row.line)
                    if re.fullmatch(r"\w+", variable):
                        if row.stat in declared and row.stat not in rows:
                            rows[row.stat] = (position, row)
                    else:
                        mention(names_in(variable), "expression", scene, row.line, conditional)
                continue
            if unwrap(line)[0] in ("if", "elseif"):
                mention(names_in(condition(line) or ""), "condition", scene, line.number, True)
            stack.append(line)
            i += 1

    merged = dict(rows)
    for name, item in mentions.items():
        merged.setdefault(name, item)
    return tuple(row for _, row in sorted(merged.values(), key=lambda item: item[0]))
