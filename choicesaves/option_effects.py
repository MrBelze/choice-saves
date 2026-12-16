"""What each option on a save's page changes, worked out with the save's values.

The rules are in docs/planning/option-effects.md. A walk runs scene lines with a
copy of the save's values as the game's Scene.prototype.printLoop runs them
(deploy/scene.js), but prints nothing. The page walk starts at the save's line and
stops at the first choice it reaches: the page's choice. Each option of that choice
then gets an option walk, which starts as the game does when the player picks the
option and stops at the next choice, input or end of the game. Options the game
hides or greys out are walked too.

A walk also stops at a line that needs a value the app cannot know to decide where
to go, at a line where the game would stop with an error, and at a command the app
does not follow. It passes over an *if whose branch changes nothing, such as a check
that only decides whether to award an achievement. Values follow
choicesaves/expression.py.

Whenever the game starts a scene or a page, it gives each stat that startup's
*create lines declare, and that is missing or null, its *create value
(SceneNavigator.repairStats in deploy/navigator.js). A walk does the same, so a
save that lacks such a stat still has it.

This module works on scene text and save data only; it never touches files.
"""

from __future__ import annotations

import copy
import math
import re
from collections import deque
from dataclasses import dataclass, field
from itertools import pairwise

from .choicescript import STARTUP, parse_lines, parse_scene_list
from .current_page import Page, read_page
from .expression import (
    ExpressionError,
    Scope,
    Token,
    Unknown,
    boolean,
    equals,
    evaluate,
    evaluate_tokens,
    evaluate_value,
    get_var,
    num,
    replace_variables,
    text,
    to_number,
    tokenize,
    truthy,
)

# Where a walk stops (Stop.kind)
CHOICE = "choice"  # a *choice or *fake_choice
INPUT_TEXT = "input_text"
INPUT_NUMBER = "input_number"
END = "end"  # the game ends
CANNOT = "cannot"  # an unknown value, an error the game would stop with, or a line it cannot follow

MAX_LINES = 100_000  # a walk stops after this many lines, as a guard against slow pages


class _Missing:
    def __repr__(self) -> str:
        return "MISSING"


MISSING = _Missing()  # Change.before or after for a variable that does not exist


@dataclass(frozen=True)
class Place:
    scene: str
    line: int  # 1-based, as in the scene file


@dataclass(frozen=True)
class Change:
    name: str  # lowercased
    temp: bool  # a temp of the scene the walk starts in, not a stat
    before: object  # MISSING, an expression.Unknown or a value from a save
    after: object
    place: Place | None  # the last command that set it; None when the game itself did


@dataclass(frozen=True)
class Stop:
    kind: str  # CHOICE, INPUT_TEXT, INPUT_NUMBER, END or CANNOT
    place: Place
    pages: int  # pages the walk turned before it stopped
    reason: str = ""  # why, for CANNOT

    @property
    def pages_on(self) -> str:
        if not self.pages:
            return "on this page"
        return f"{self.pages} page{'s' if self.pages != 1 else ''} on"


@dataclass(frozen=True)
class Walk:
    changes: tuple[Change, ...]  # in the order the walk last set them
    stop: Stop


@dataclass(frozen=True)
class Option:
    text: str  # as written after the #
    place: Place  # the option's own line
    shown: str  # "yes", "no: needs <condition>", "greyed: picked before" and so on
    walk: Walk


@dataclass(frozen=True)
class Effects:
    scene: str  # the page's scene (current_page.Page.scene); its lines show without a scene name
    page: Walk  # from the save's line to the page's choice, or to where it stopped instead
    options: tuple[Option, ...]  # the choice's options in scene order; empty without a choice

    @property
    def choice(self) -> Place | None:
        """The page's choice, or None when the page walk stopped elsewhere."""
        return self.page.stop.place if self.page.stop.kind == CHOICE else None

    def then_text(self, stop: Stop) -> str:
        """Where a walk stops, as the window's Then row says it."""
        at = where(stop.place, self.scene)
        on = f", {stop.pages_on}" if stop.pages else ""
        if stop.kind == CANNOT:
            return f"stops at {at}{on}: {stop.reason}"
        if stop.kind == CHOICE:
            said = "this choice again" if stop.place == self.choice else f"the choice at {at}"
        elif stop.kind == INPUT_TEXT:
            said = f"asks for text at {at}"
        elif stop.kind == INPUT_NUMBER:
            said = f"asks for a number at {at}"
        else:
            said = f"the game ends at {at}"
        return f"then {said}{on}"


def where(place: Place, home: str) -> str:
    """A line's place as the window gives it: "line N" in the scene `home`, else
    "scene line N"."""
    if place.scene == home:
        return f"line {place.line}"
    return f"{place.scene} line {place.line}"


def read_effects(scenes: dict[str, str], save: dict, *, current: Page | None = None) -> Effects:
    """What each option on a state save's page changes (savefile.read_data payload,
    gamefiles.load_scenes scenes). Pass the page for this save if already read.
    Raises current_page.PageError, as read_page does."""
    home = (current or read_page(scenes, save)).scene
    game = _Game(scenes)
    stats = copy.deepcopy(save["stats"])
    temps = save.get("temps")
    temps = copy.deepcopy(temps) if isinstance(temps, dict) else {}
    scene, index = stats["sceneName"], save["lineNum"]
    indent = save.get("indent")
    if isinstance(indent, bool) or not isinstance(indent, int):
        indent = len(_leading_space(game.scene(scene).lines[index]))
    state = _State(scene, index, indent, temps, stats)
    _Walker.execute(game, state)  # as the game does when it loads the save
    page = _Walker(game, state, home)
    stop = page.run()
    options: list[Option] = []
    if stop.kind == CHOICE:
        try:
            picks = page.read_choice()
        except _Halt as halt:
            stop = page.halted(halt)
        else:
            for pick in picks:
                walker = _Walker(game, copy.deepcopy(page.s), home)
                end = walker.run(pick)
                walk = Walk(walker.changes(), end)
                place = Place(stop.place.scene, pick.index + 1)
                options.append(Option(pick.text, place, pick.shown, walk))
    return Effects(home, Walk(page.changes(), stop), tuple(options))


# --- the game's scenes ----------------------------------------------------------

_COMMAND_RE = re.compile(r"\s*\*([A-Za-z0-9_]+)(.*)")  # Scene.prototype.runCommand
_COMMENT_RE = re.compile(r"\s*\*comment\b")
_OPTION_RE = re.compile(r"\s*#")
_OPTION_TEXT_RE = re.compile(r"\s*#\s*\S")
_OPTION_IF_RE = re.compile(r"\s*\((.*)\)\s+(#.*)")  # Scene.prototype.parseOptionIf
_NAME_RE = re.compile(r"([A-Za-z0-9_]*)(.*)", re.S)
_INITIAL = frozenset(
    {"create", "create_array", "scene_list", "title", "author", "comment", "achievement"}
    | {"product", "ifid"}
)
# Scene.validCommands
_VALID = _INITIAL | frozenset(
    "goto gotoref label looplimit finish abort choice temp temp_array delete delete_array set "
    "setref print if rand page_break line_break script else elseif elsif reset goto_scene "
    "fake_choice input_text ending share_this_game stat_chart subscribe show_password gosub "
    "return hide_reuse disable_reuse allow_reuse check_purchase restore_purchases purchase "
    "restore_game advertisement kindle_search kindle_product feedback save_game delay_break "
    "image kindle_image link input_number goto_random_scene restart more_games delay_ending "
    "end_trial login achieve bug link_button check_registration sound gosub_scene "
    "check_achievements redirect_scene print_discount purchase_discount track_event timer "
    "youtube text_image ai params config page_break_advertisement finish_advertisement "
    "save_checkpoint restore_checkpoint".split()
)
# Commands a walk passes over. *youtube shows nothing outside the web version.
_QUIET = _INITIAL | frozenset(
    "label line_break print image text_image sound youtube link link_button stat_chart "
    "share_this_game more_games show_password advertisement track_event achieve config "
    "restore_purchases purchase purchase_discount check_registration login".split()
)
_SHOWS = frozenset({"print", "image", "text_image", "link", "link_button", "stat_chart"})
_ROWS = frozenset({"stat_chart", "scene_list", "achievement"})  # followed by indented rows
_ENDS = frozenset({"ending", "restart", "abort", "end_trial", "delay_ending"})
_SET_OPERATORS = ("OPERATOR", "NAMED_OPERATOR", "FAIRMATH")  # /OPERATOR|FAIRMATH/ in set
_RESERVED_RE = re.compile(r"(?:and|or|true|false|scene|scenename)", re.I)
_STORE = "depends on the store"
_FALL_OUT = (
    "It is illegal to fall out of a *choice statement; you must *goto or *finish before "
    "the end of the indented block."
)


@dataclass
class _Scene:
    lines: list[str]  # split as Scene.prototype.loadLines splits
    labels: dict[str, int]  # lowercased label -> 0-based line


class _Game:
    def __init__(self, scenes: dict[str, str]):
        self.texts = scenes
        self._scenes: dict[str, _Scene] = {}
        startup = scenes.get(STARTUP, "")
        self.next_scene = dict(pairwise(parse_scene_list(parse_lines(startup))))
        self.starting: dict[str, object] = {}  # SceneNavigator.startingStats
        self.achievements: list[str] = []
        self._read_startup(startup)

    def scene(self, name: str) -> _Scene:
        if name not in self._scenes:
            lines = re.split(r"\r?\n", self.texts[name].removeprefix("﻿"))
            labels: dict[str, int] = {}
            for i, line in enumerate(lines):
                m = _COMMAND_RE.match(line)
                if m and m[1].lower() == "label":
                    labels.setdefault(m[2].strip().lower(), i)
            self._scenes[name] = _Scene(lines, labels)
        return self._scenes[name]

    def _read_startup(self, startup: str) -> None:
        """The values and achievements of the commands at the top of startup, which
        the game runs before it loads a save."""
        for line in re.split(r"\r?\n", startup.removeprefix("﻿")):
            if not line.strip() or _leading_space(line):
                continue  # rows of *scene_list and *achievement
            m = _COMMAND_RE.match(line)
            if not m or m[1].lower() not in _INITIAL:
                return
            command, data = m[1].lower(), m[2].strip()
            try:
                if command == "create":
                    self._create(data)
                elif command == "create_array":
                    self._create_array(data)
                elif command == "achievement" and (word := data.split(None, 1)):
                    self.achievements.append(word[0])
            except ExpressionError:
                pass  # the game stops at startup; the walk only lacks the value

    def _create(self, data: str) -> None:
        m = _NAME_RE.match(data)
        tokens = tokenize(m[2])
        if m[1] and len(tokens) == 1 and (value := _literal(tokens[0])) is not None:
            self.starting.setdefault(m[1].lower(), value)

    def _create_array(self, data: str) -> None:
        m = _NAME_RE.match(data)
        tokens = tokenize(m[2].strip())
        if not m[1] or not tokens:
            return
        length = to_number(tokens[0].value)
        values = [_literal(token) for token in tokens[1:]]
        if not length.is_integer() or length < 1 or None in values:
            return
        values = values * int(length) if len(values) == 1 else values
        if len(values) == length:
            name = m[1].lower()
            for i, value in enumerate(values, 1):
                self.starting.setdefault(f"{name}_{i}", value)
            self.starting.setdefault(f"{name}_count", int(length))


def _literal(token: Token) -> object:
    """The value *create gives a number, a simple string, true or false; None for others."""
    if token.name == "VAR" and token.value.lower() not in ("true", "false"):
        return None
    if token.name == "STRING" and re.search(r"[$@]!?!?\{", token.value):
        return None
    if token.name not in ("NUMBER", "STRING", "VAR"):
        return None
    return evaluate_tokens([token], Scope())


def _leading_space(line: str) -> str:
    return line[: len(line) - len(line.lstrip())]


# --- walks --------------------------------------------------------------------


@dataclass
class _State:
    """Everything a walk changes, so an option walk can start from a copy of it."""

    scene: str
    index: int  # 0-based line the walk runs next
    indent: int  # Scene.indent
    temps: dict
    stats: dict
    screen_empty: bool = True  # nothing shown yet on this page
    pages: int = 0  # pages turned
    coverage: dict[int, int] = field(default_factory=dict)  # *goto visits per line


@dataclass(frozen=True)
class _Pick:
    """An option of the page's choice."""

    index: int  # 0-based line of the option
    text: str
    reuse: str  # "allow", "hide" or "disable"
    shown: str


class _Halt(Exception):
    def __init__(self, kind: str, reason: str = ""):
        super().__init__(reason)
        self.kind = kind
        self.reason = reason


class _Walker:
    def __init__(self, game: _Game, state: _State, home: str):
        self.game = game
        self.s = state
        self.home = home  # the page's scene, for "line N" in reasons
        self.home_temps = state.temps  # the temps of the scene the walk starts in
        self.before_stats = copy.deepcopy(state.stats)
        self.before_temps = copy.deepcopy(state.temps)
        # ("stats" or "temps", name) -> the last line that set it, in the order last set
        self.set_at: dict[tuple[str, str], Place] = {}
        self.steps = 0

    # results

    def run(self, pick: _Pick | None = None) -> Stop:
        """Walk until a stop; first pick `pick`, an option of the choice at the walk's line."""
        try:
            if pick is not None:
                self._pick(pick)
            self._loop()
        except _Halt as halt:
            return self.halted(halt)
        except ExpressionError as error:
            return self.halted(_Halt(CANNOT, str(error)))
        raise AssertionError("a walk ends only with a stop")

    def halted(self, halt: _Halt) -> Stop:
        return Stop(halt.kind, self._here(), self.s.pages, halt.reason)

    def changes(self) -> tuple[Change, ...]:
        """The stats and home temps whose values differ from where the walk started."""
        found: list[Change] = []
        compared = [("stats", self.before_stats, self.s.stats)]
        if self._home_alive():
            compared.append(("temps", self.before_temps, self.home_temps))
        for kind, before, after in compared:
            for name in dict.fromkeys([*before, *after]):
                if name in ("sceneName", "param") or name.startswith(("choice_", "_")):
                    continue
                old, new = before.get(name, MISSING), after.get(name, MISSING)
                if not _same(old, new):
                    place = self.set_at.get((kind, name))
                    found.append(Change(name, kind == "temps", old, new, place))
        rank = {(kind == "temps", name): i for i, (kind, name) in enumerate(self.set_at)}
        found.sort(key=lambda change: rank.get((change.temp, change.name), len(rank)))
        return tuple(found)

    def _home_alive(self) -> bool:
        """Whether the home temps still exist: the walk is in that scene, or will come
        back to it with *return from a *gosub_scene."""
        if self.s.temps is self.home_temps:
            return True
        frames = self.s.stats.get("choice_subscene_stack")
        frames = frames if isinstance(frames, list) else []
        return any(isinstance(f, dict) and f.get("temps") is self.home_temps for f in frames)

    # the main loop

    @property
    def _lines(self) -> list[str]:
        return self.game.scene(self.s.scene).lines

    def _here(self) -> Place:
        return Place(self.s.scene, self.s.index + 1)

    def _scope(self) -> Scope:
        return Scope(self.s.temps, self.s.stats, self.s.scene, self.s.index)

    def _loop(self) -> None:
        """Scene.prototype.printLoop, until a _Halt."""
        s = self.s
        while True:
            lines = self._lines
            if s.index >= len(lines):
                s.index = _last_line(lines)
                if self._finish():
                    s.index += 1
                continue
            line = lines[s.index]
            if not line.strip():
                s.index += 1
                continue
            self.steps += 1
            if self.steps > MAX_LINES:
                raise _Halt(CANNOT, f"the walk ran {MAX_LINES:,} lines without reaching a choice")
            indent = self._indent(line)
            if indent > s.indent:
                if _COMMENT_RE.match(line):
                    s.index += 1
                    continue
                raise _Halt(
                    CANNOT, f"increasing indent not allowed, expected {s.indent} was {indent}"
                )
            if self._choice_end():
                continue
            s.indent = indent
            if _OPTION_RE.match(line):
                raise _Halt(CANNOT, _FALL_OUT)
            m = _COMMAND_RE.match(line)
            if m is None:
                s.screen_empty = False
                s.index += 1
            elif self._command(m[1].lower(), m[2].strip()):
                s.index += 1

    def _choice_end(self) -> bool:
        """Skip to the end of a *choice when an option's lines end, as the game does in a
        *fake_choice, or in any *choice with implicit_control_flow.

        temps._choiceEnds maps the line after each such option to the choice's last
        line. Two versions of the game's scene.js write and read it; this follows both
        (docs/planning/option-effects.md, Two versions of the game's rules).
        """
        s = self.s
        ends = s.temps.get("_choiceEnds")
        end = ends.get(str(s.index)) if isinstance(ends, dict) else None
        if not isinstance(end, int) or isinstance(end, bool):
            return False
        if end == 0:
            raise _Halt(CANNOT, _FALL_OUT)
        s.index = end + 1
        return True

    def _implicit(self) -> bool:
        return truthy(self._known(get_var("implicit_control_flow", self._scope())))

    def _command(self, command: str, data: str) -> bool:
        """Run one command line; True when the walk goes on to the next line."""
        if command == "comment":
            return True
        if command in _QUIET:
            if command in _SHOWS:
                self.s.screen_empty = False
            if command in _ROWS:
                self._skip_rows()
            return True
        handler = _HANDLERS.get(command)
        if handler is not None:
            advance = handler(self, data)
            return advance is not False
        if command in ("choice", "fake_choice"):
            raise _Halt(CHOICE)
        if command == "input_text":
            raise _Halt(INPUT_TEXT)
        if command == "input_number":
            raise _Halt(INPUT_NUMBER)
        if command in _ENDS:
            raise _Halt(END)
        if command == "bug":
            raise _Halt(CANNOT, self._bug(data))
        if command in _VALID:
            raise _Halt(CANNOT, f"the app cannot follow *{command}")
        raise _Halt(CANNOT, f"Non-existent command '{command}'")

    def _skip_rows(self) -> None:
        """Pass over the indented rows after a *stat_chart, *scene_list or *achievement."""
        lines = self._lines
        i = last = self.s.index
        while (i := i + 1) < len(lines):
            if not lines[i].strip():
                continue
            if self._indent(lines[i]) <= self.s.indent:
                break
            last = i
        self.s.index = last

    def _bug(self, message: str) -> str:
        if not message:
            return "Bug"
        try:
            shown = replace_variables(message, self._scope())
        except ExpressionError:
            shown = message
        return f"Bug: {message if isinstance(shown, Unknown) else shown}"

    # helpers

    def _indent(self, line: str | None) -> int:
        """Scene.prototype.getIndent."""
        if line is None:
            return 0
        space = _leading_space(line)
        if space.strip(" \t"):
            raise _Halt(
                CANNOT,
                "The indentation on this line includes whitespace that is neither a space "
                "nor a tab. Delete the whitespace and replace it with spaces or tabs.",
            )
        return len(space)

    def _next_line(self, index: int) -> str | None:
        """The first non-blank line from `index` on, or None at the end of the scene."""
        lines = self._lines
        while index < len(lines):
            if lines[index].strip():
                return lines[index]
            index += 1
        return None

    def _previous_line(self, index: int) -> int:
        """Index of the last non-blank line before `index` (Scene.previousNonBlankLineNum)."""
        lines = self._lines
        index -= 1
        while index >= 0 and not lines[index].strip():
            index -= 1
        return index

    def _known(self, value: object) -> object:
        """`value`, or a stop when the walk needs it to decide where to go."""
        if isinstance(value, Unknown):
            raise _Halt(CANNOT, f"needs {value.name}, which {value.why}")
        return value

    def _where(self) -> str:
        return where(self._here(), self.home)

    def _record(self, target: dict, name: str) -> None:
        if target is self.s.stats:
            key = ("stats", name)
        elif target is self.home_temps:
            key = ("temps", name)
        else:
            return
        self.set_at.pop(key, None)
        self.set_at[key] = self._here()

    def _assign(self, target: dict, name: str, value: object) -> None:
        target[name] = value
        self._record(target, name)

    def _owner(self, variable: str) -> dict:
        """The temps or stats that hold `variable` (Scene.prototype.setVar). Raises
        ExpressionError when neither does."""
        for values in (self.s.temps, self.s.stats):
            if variable in values:
                return values
        raise ExpressionError(f"Non-existent variable '{variable}'")

    def _set_var(self, variable: str, value: object) -> None:
        self._assign(self._owner(variable), variable, value)

    def _validate(self, variable: str) -> None:
        """Scene.prototype.validateVariable."""
        if not variable or not re.match(r"[a-zA-Z]", variable):
            raise ExpressionError(f"Invalid variable name, must start with a letter: {variable}")
        if not re.fullmatch(r"[A-Za-z0-9_]+", variable):
            raise ExpressionError(f"Invalid variable name: '{variable}'")
        if _RESERVED_RE.fullmatch(variable):
            raise ExpressionError(f"Invalid variable name, '{variable}' is a reserved word")
        if variable.startswith("choice_"):
            raise ExpressionError(
                "Invalid variable name, variables may not start with 'choice_'; "
                "this is a reserved prefix"
            )

    def _value(self, tokens: deque[Token]) -> object:
        return evaluate_value(tokens.popleft(), tokens, self._scope())

    def _reference(self, tokens: deque[Token], lower: bool = True) -> object:
        """Scene.prototype.evaluateReference: a name, taking its tokens from `tokens`.
        An Unknown when the name needs an unknown value."""
        if not tokens:
            raise ExpressionError("Invalid expression, expected a name")
        first = tokens[0]
        if first.name == "OPEN_CURLY":
            tokens.popleft()
            close = _closing(tokens, "CURLY", 0)
            if close < 0:
                raise ExpressionError("Invalid expression, no closing curly bracket")
            name = evaluate_tokens([tokens.popleft() for _ in range(close + 1)][:-1], self._scope())
            if isinstance(name, Unknown) or not lower:
                return name
            return text(name).lower()
        if first.name == "NUMBER":
            return tokens.popleft().value
        if first.name != "VAR":
            raise ExpressionError(
                f"Invalid expression; expected name, found {first.name} at char {first.pos}"
            )
        name = tokens.popleft().value
        unknown = None
        while tokens and tokens[0].name == "OPEN_SQUARE":
            close = _closing(tokens, "SQUARE", 1)
            if close < 0:
                pos = tokens[1].pos if len(tokens) > 1 else ""
                raise ExpressionError(f"Invalid expression, no closing array bracket at char {pos}")
            inner = [tokens.popleft() for _ in range(close + 1)][1:-1]
            index = evaluate_tokens(inner, self._scope())
            if isinstance(index, Unknown):
                unknown = unknown or index
            else:
                name += "_" + text(index)
        if unknown:
            return unknown
        return name.lower() if lower else name

    # commands that set values

    def _set(self, data: str) -> None:
        tokens = deque(tokenize(data))
        variable = self._known(self._reference(tokens))
        self._owner(variable)
        if not tokens:
            raise ExpressionError(f"Invalid set instruction, no expression specified: {data}")
        self._set_expression(variable, tokens)

    def _set_expression(self, variable: str, tokens: deque[Token]) -> None:
        if tokens[0].name in _SET_OPERATORS:
            tokens.appendleft(Token("VAR", variable, "(implicit)"))
        self._set_var(variable, evaluate_tokens(list(tokens), self._scope()))

    def _setref(self, data: str) -> None:
        tokens = deque(tokenize(data))
        if not tokens:
            raise ExpressionError(f"Invalid setref instruction, no variable specified: {data}")
        variable = text(self._known(self._value(tokens))).lower()
        self._owner(variable)
        if not tokens:
            raise ExpressionError(f"Invalid setref instruction, no expression specified: {data}")
        self._set_expression(variable, tokens)

    def _temp(self, data: str) -> None:
        m = _NAME_RE.match(data)
        self._validate(m[1])
        tokens = tokenize(m[2])
        value = evaluate_tokens(tokens, self._scope()) if tokens else None
        self._assign(self.s.temps, m[1].lower(), value)

    def _temp_array(self, data: str) -> None:
        """Scene.prototype.defineArray for *temp_array."""
        m = re.match(r"([A-Za-z0-9_]+)(.*)", data, re.S)
        if not m:
            raise ExpressionError(
                f"Invalid temp_array instruction, no array name specified: {data}"
            )
        self._validate(m[1])
        variable = m[1].lower()
        tokens = deque(tokenize(m[2].strip()))
        if not tokens:
            raise ExpressionError(f"Invalid temp_array instruction, missing length: {data}")
        length = to_number(tokens.popleft().value)
        if math.isnan(length) or not length.is_integer() or length < 1:
            raise ExpressionError(
                "Invalid temp_array instruction, length should be a whole number greater "
                f"than 0: {data}"
            )
        length = int(length)
        values = [self._value(tokens)] if tokens else [None]
        if tokens:
            while len(values) < length:
                if not tokens:
                    raise ExpressionError(
                        f"Too few values. Expected 1 default value or {length} explicit "
                        f"values, not {len(values)}: {data}"
                    )
                values.append(self._value(tokens))
        if tokens:
            raise ExpressionError(
                f"Too many values. Expected 1 default value or {length} explicit values: {data}"
            )
        for i in range(length):
            self._assign(self.s.temps, f"{variable}_{i + 1}", values[min(i, len(values) - 1)])
        self._assign(self.s.temps, f"{variable}_count", length)

    def _delete(self, data: str) -> None:
        variable = data.lower()
        target = self._owner(variable)
        del target[variable]
        self._record(target, variable)

    def _delete_array(self, data: str) -> None:
        name = data.lower()
        count = f"{name}_count"
        if count in self.s.temps:
            target = self.s.temps
        elif count in self.s.stats:
            target = self.s.stats
        else:
            raise ExpressionError(f"Non-existent array '{name}'")
        length = to_number(target.pop(count))
        self._record(target, count)
        i = 1
        while i <= length:
            if target.pop(f"{name}_{i}", MISSING) is not MISSING:
                self._record(target, f"{name}_{i}")
            i += 1

    def _params(self, data: str) -> None:
        """Scene.prototype.params."""
        temps = self.s.temps
        params = temps.get("param")
        if not isinstance(params, list):
            raise ExpressionError("*params found no parameters from *gosub")
        self._assign(temps, "param_count", len(params))
        number = 1
        while words := re.search(r"[A-Za-z0-9_]+", data):
            variable = words[0].lower()
            self._validate(variable)
            if not params:
                raise ExpressionError(f"No parameter passed for {variable}")
            value = params.pop(0)
            self._assign(temps, variable, value)
            self._assign(temps, f"param_{number}", value)
            number += 1
            data = data[len(variable) + 1 :]
        while params:
            self._assign(temps, f"param_{number}", params.pop(0))
            number += 1

    def _rand(self, data: str) -> None:
        tokens = deque(tokenize(data))
        usage = "Invalid rand statement, expected three args: varname min max"
        if not tokens:
            raise ExpressionError(usage)
        variable = self._known(self._reference(tokens))
        self._owner(variable)
        bounds = []
        for _ in range(2):
            if not tokens:
                raise ExpressionError(usage)
            bounds.append(self._value(tokens))
        if tokens:
            raise ExpressionError(usage)
        low, high = bounds
        value = Unknown(variable, f"is random ({self._where()})")
        if not isinstance(low, Unknown) and not isinstance(high, Unknown):
            diff = to_number(high) - to_number(low)
            if math.isnan(diff):
                raise ExpressionError("Invalid rand statement, min and max must be numbers")
            if diff < 0:
                raise ExpressionError(
                    f"Invalid rand statement, min must be less than max: {text(low)} > {text(high)}"
                )
            if diff == 0:
                value = low
        self._set_var(variable, value)

    def _looplimit(self, data: str) -> None:
        self.s.temps["_looplimit"] = num(data)

    def _reuse(self, mode: str) -> None:
        self.s.temps["choice_reuse"] = mode

    def _save_checkpoint(self, slot: str) -> None:
        if slot and not re.fullmatch(r"[a-zA-Z0-9_]+", slot):
            raise ExpressionError(
                "Invalid *save_checkpoint slot, must be only letters, numbers, and _ "
                f"underscores: {slot}"
            )
        stat = f"choice_saved_checkpoint_{slot.lower()}" if slot else "choice_saved_checkpoint"
        self._assign(self.s.stats, stat, True)
        self._assign(self.s.temps, "choice_just_restored_checkpoint", False)

    def _check_purchase(self, data: str) -> None:
        names = [f"choice_purchased_{product}" for product in data.split(" ")]
        names += ["choice_purchased_everything", "choice_purchase_supported"]
        names += ["choice_purchase_error"]
        for name in names:
            self._assign(self.s.temps, name, Unknown(name, _STORE))

    def _check_achievements(self, data: str) -> None:
        for achievement in self.game.achievements:
            name = f"choice_achieved_{achievement}"
            self._assign(self.s.temps, name, Unknown(name, "depends on the player's achievements"))

    # commands that choose the next line

    def _if(self, data: str) -> None:
        """Scene.prototype.if. A condition the app cannot know stops the walk, unless
        the branch changes nothing (_idle_branch): then the walk passes over it."""
        value = evaluate(data, self._scope())
        if isinstance(value, Unknown) and self._idle_branch():
            value = False
        if boolean(self._known(value)):
            self.s.indent = self._indent(self._next_line(self.s.index + 1))
        else:
            self._skip_branch(False)

    def _idle_branch(self) -> bool:
        """Whether the game goes on at the same line with the same values whether or
        not it runs the branch of the *if or *elseif at the walk's line.

        That holds when the branch has only *comment lines and *achieve lines for
        achievements startup declares, all at the branch's indent (a *comment may sit
        deeper), and no *elseif or *else follows it. The game would fall into a
        following *elseif or *else after the branch, and any other line could change a
        value or the page, or stop the game with an error on one way only.
        """
        lines, start = self._lines, self.s.indent
        index, first = self.s.index + 1, None  # first: the branch's indent
        while index < len(lines):
            line = lines[index]
            if line.strip():
                indent = self._indent(line)
                if indent <= start:
                    break
                first = indent if first is None else first
                if _COMMENT_RE.match(line):
                    if indent < first:
                        return False
                else:
                    m = _COMMAND_RE.match(line)
                    named = m[2].strip().lower() if m and m[1].lower() == "achieve" else None
                    if indent != first or named not in self.game.achievements:
                        return False
            index += 1
        if first is None:
            return False  # the game stops: no line in the branch
        while index < len(lines):  # past the *comment lines skipTrueBranch reads past
            line = lines[index]
            if line.strip():
                indent = self._indent(line)
                m = _COMMAND_RE.match(line) if indent == start else None
                command = m[1].lower() if m else ""
                if command != "comment":
                    return indent <= start and command not in ("else", "elseif", "elsif")
            index += 1
        return True

    def _skip_branch(self, in_else: bool) -> None:
        """Scene.prototype.skipTrueBranch."""
        s, lines = self.s, self._lines
        start = s.indent
        first = None
        while s.index + 1 < len(lines):
            s.index += 1
            line = lines[s.index]
            if not line.strip():
                continue
            indent = self._indent(line)
            if first is None:
                if indent <= start:
                    raise ExpressionError(
                        "invalid indent, expected at least one line in 'if' true block"
                    )
                first = indent
            if indent <= start:
                m = _COMMAND_RE.match(line) if indent == start else None
                if not m or in_else:
                    s.index = self._previous_line(s.index)
                    s.indent = indent
                    return
                command, data = m[1].lower(), m[2].strip()
                if command == "else":
                    if data:
                        if re.match(r"if\b", data):
                            raise ExpressionError("'else if' is invalid, use 'elseif'")
                        raise ExpressionError(
                            f"nothing should appear on a line after 'else': {data}"
                        )
                    s.indent = self._indent(self._next_line(s.index + 1))
                elif command in ("elseif", "elsif"):
                    self._if(data)
                elif command == "comment":
                    continue
                else:
                    s.index = self._previous_line(s.index)
                    s.indent = indent
                return
            if indent < first:
                raise ExpressionError(f"invalid indent, expected {first}, was {indent}")
        s.index = len(lines)  # the scene runs out

    def _else(self, data: str) -> None:
        if not self._implicit():
            raise ExpressionError(
                "It is illegal to fall in to an *else statement; you must *goto or *finish "
                "before the end of the indented block."
            )
        self._skip_branch(True)

    def _goto(self, data: str) -> None:
        s = self.s
        if re.search(r"[\[{]", data):
            label = text(self._known(self._reference(deque(tokenize(data)))))
        else:
            label = data.lower()
        scene = self.game.scene(s.scene)
        if label not in scene.labels:
            raise ExpressionError(f"bad label {label}")
        s.index = scene.labels[label]
        s.indent = self._indent(scene.lines[s.index])
        visits = s.coverage[s.index] = s.coverage.get(s.index, 0) + 1
        limit = s.temps.get("_looplimit")
        if visits > 1 and truthy(limit) and visits > to_number(limit):
            raise ExpressionError(f"visited this line too many times ({text(limit)})")

    def _gotoref(self, data: str) -> None:
        self._goto(text(self._known(evaluate(data, self._scope()))))

    def _gosub(self, data: str) -> None:
        label = data.split(None, 1)[0] if data.strip() else ""
        if not label:
            raise ExpressionError("*gosub needs a label")
        tokens = deque(tokenize(data[len(label) + 1 :]))
        args = []
        while tokens:
            args.append(self._value(tokens))
        stack = self.s.temps.get("choice_substack")
        if stack is None:
            stack = self.s.temps["choice_substack"] = []
        stack.append({"lineNum": self.s.index, "indent": self.s.indent})
        self.s.temps["param"] = args
        self._goto(label)

    def _return(self, data: str) -> bool:
        """Scene.prototype.return."""
        s = self.s
        local = s.temps.get("choice_substack")
        scenes = s.stats.get("choice_subscene_stack")
        if isinstance(local, list) and local:
            frame = local.pop()
            s.index, s.indent = _frame(frame, "lineNum", int), _frame(frame, "indent", int)
            return True
        if isinstance(scenes, list) and scenes:
            frame = scenes.pop()
            name, temps = _frame(frame, "name", str), _frame(frame, "temps", dict)
            index, indent = _frame(frame, "lineNum", int), _frame(frame, "indent", int)
            if name == s.scene:
                s.temps, s.index, s.indent = temps, index - 1, indent
                return True
            self._enter(name, None, temps)
            s.index, s.indent = index, indent
            return False
        if local is None and scenes is None:
            raise ExpressionError("invalid return; gosub has not yet been called")
        raise ExpressionError("invalid return; we've already returned from the last gosub")

    def _goto_scene(self, data: str, gosub: bool = False) -> bool:
        """Scene.prototype.goto_scene."""
        s = self.s
        stack = s.stats.get("choice_subscene_stack")
        if not gosub and isinstance(stack, list) and stack:
            del s.stats["choice_subscene_stack"]
        target, label, params = self._parse_goto_scene(data)
        if target == s.scene:
            if label is None:
                s.index = -1
            else:
                self._goto(label)
            s.temps = _fresh_temps(params, looplimit=False)
            return True
        self._enter(target, label, _fresh_temps(params))
        return False

    def _parse_goto_scene(self, data: str) -> tuple[str, str | None, list]:
        """Scene.prototype.parseGotoScene: scene, label and parameters."""
        if re.search(r"[\[{]", data):
            tokens = deque(tokenize(data))
            target = text(self._known(self._reference(tokens, lower=False)))
            label = text(self._known(self._reference(tokens))) if tokens else None
        elif m := re.search(r"(\S+)\s+(\S+)\s*(.*)", data):
            target, label = m[1], m[2]
            tokens = deque(tokenize(m[3]))
        elif not data:
            raise ExpressionError("missing scene name")
        else:
            target, label, tokens = data, None, deque()
        params = []
        while tokens:
            params.append(self._value(tokens))
        return target, label, params

    def _gosub_scene(self, data: str) -> bool:
        s = self.s
        stack = s.stats.get("choice_subscene_stack")
        if stack is None:
            stack = s.stats["choice_subscene_stack"] = []
        frame = {"name": s.scene, "lineNum": s.index + 1, "indent": s.indent, "temps": s.temps}
        stack.append(frame)
        return self._goto_scene(data, gosub=True)

    def _finish(self, data: str = "") -> bool:
        """Scene.prototype.finish: the next scene in startup's *scene_list."""
        target = self.game.next_scene.get(self.s.scene)
        if target is None:
            raise _Halt(END)
        if self.s.screen_empty:
            return self._goto_scene(target)
        self._enter(target, None, _fresh_temps())
        self._turn_page()
        return False

    def _enter(self, target: str, label: str | None, temps: dict) -> None:
        """Start the scene `target` with `temps`, as a new Scene's execute does."""
        if target not in self.game.texts:
            raise _Halt(CANNOT, f"scene {target} is not in the game's files")
        scene = self.game.scene(target)
        index = 0
        if label is not None:
            label = label.lower()
            if label not in scene.labels:
                raise ExpressionError(f"{target} doesn't contain label {label}")
            index = scene.labels[label]
        s = self.s
        s.scene, s.temps, s.coverage = target, temps, {}
        s.stats["sceneName"] = target
        self.execute(self.game, s)
        s.index, s.indent = index, self._indent(scene.lines[index]) if label is not None else 0

    def _page_break(self, data: str) -> None:
        if not self.s.screen_empty:
            self._turn_page()

    def _feedback(self, data: str) -> None:
        """The game asks for a rating, then starts a new page."""
        self._assign(self.s.stats, "choice_feedback_requested", True)
        self._turn_page()

    def _subscribe(self, data: str) -> None:
        """The game asks for an email address, then starts a new page."""
        self._turn_page()

    def _turn_page(self) -> None:
        """What resetPage does when the player clicks a page's button."""
        self.s.pages += 1
        self.s.screen_empty = True
        _reset_purchases(self.s.temps)
        self.execute(self.game, self.s)

    @staticmethod
    def execute(game: _Game, state: _State) -> None:
        """What Scene.prototype.execute does to values before it runs a scene's lines."""
        for name, value in game.starting.items():
            if value is not None and state.stats.get(name) is None:
                state.stats[name] = value
        if not truthy(state.temps.get("_choiceEnds")):
            state.temps["_choiceEnds"] = {}

    # the page's choice

    def read_choice(self) -> list[_Pick]:
        """The options of the choice the walk stopped at, as Scene.prototype.choice and
        parseOptions read them, with the values the game keeps for the choice. Raises
        _Halt where the game would stop with an error."""
        m = _COMMAND_RE.match(self._lines[self.s.index])
        try:
            return self._read_choice(m[1].lower() == "fake_choice", m[2].strip())
        except ExpressionError as error:
            raise _Halt(CANNOT, str(error)) from None

    def _read_choice(self, fake: bool, data: str) -> list[_Pick]:
        s = self.s
        choice_index = s.index
        groups = data.split(" ")
        for group in groups:
            if not re.fullmatch(r"[A-Za-z0-9_]*", group):
                raise ExpressionError(f"invalid choice group name: {group}")
        if len(groups) > 1:
            raise _Halt(CANNOT, "the app does not read a choice with groups")
        block = self._choice_block()
        picks: list[_Pick] = []
        if_lines: list[int] = []
        self._scan_options(_tree(block), None, picks, if_lines, {})
        s.index = choice_index
        if not any(pick.shown == "yes" or pick.shown.startswith("unknown") for pick in picks):
            raise ExpressionError("No selectable options")
        try:
            fall_through = fake or self._implicit()
        except _Halt:
            fall_through = False
        ends = s.temps["_choiceEnds"]
        if fall_through and isinstance(ends, dict):
            shown = [pick.index for pick in picks if not pick.shown.startswith("no:")]
            for index in if_lines + shown:
                ends[str(index)] = block[-1][0]
        return picks

    def _choice_block(self) -> list[tuple[int, int]]:
        """(index, indent) of the non-blank lines of the choice at the walk's line."""
        lines, start = self._lines, self.s.indent
        block: list[tuple[int, int]] = []
        for i in range(self.s.index + 1, len(lines)):
            if not lines[i].strip():
                continue
            indent = self._indent(lines[i])
            if indent <= start:
                break
            block.append((i, indent))
        if not block:
            self.s.index += 1
            raise ExpressionError("invalid indent, expected at least one 'choice'")
        return block

    def _scan_options(
        self,
        nodes: list[_Node],
        context: str | None,
        picks: list[_Pick],
        if_lines: list[int],
        names: dict[str, int],
    ) -> None:
        """Read the options among `nodes`, lines at one level of a *choice block, and
        in the *if blocks among them. `context` is None where the game reads the lines,
        else the status every option there gets, such as "no: needs x > 1"."""
        lines = self._lines
        chain: _Chain | None = None
        for node in nodes:
            self.s.index = node.index
            try:
                command, data, reuse, rest = self._modifiers(lines[node.index])
            except ExpressionError:
                if context is None:
                    raise
                continue
            if command == "comment":
                continue
            if command == "if" and not _OPTION_IF_RE.match(data):
                chain = _Chain()
                if context is None:
                    if_lines.append(node.index)
                inner = self._branch(chain, data, context)
            elif command in ("elseif", "elsif", "else") and chain is not None:
                if context is None:
                    if command != "else" and _OPTION_IF_RE.match(data):
                        raise ExpressionError(
                            f"Invalid content after *{command}; move the #option to the next "
                            f"line, indented: {_OPTION_IF_RE.match(data)[2]}"
                        )
                    if command == "else" and data:
                        raise ExpressionError(
                            "Invalid content after *else; move the #option to the next line, "
                            f"indented: {data}"
                        )
                inner = self._branch(chain, None if command == "else" else data, context)
            else:
                chain = None
                if command in ("elseif", "elsif", "else"):
                    continue  # a branch with no *if: the game skips it
                pick = self._option(node.index, command, data, reuse, rest, context, if_lines)
                if pick is not None:
                    self._check_name(pick, names, context)
                    picks.append(pick)
                continue
            self._scan_options(node.children, inner, picks, if_lines, names)

    def _branch(self, chain: _Chain, condition: str | None, context: str | None) -> str | None:
        """The status of the options in the next branch of an *if chain: None when the
        game runs it. `condition` is None for an *else."""
        if context is not None:
            return context
        if chain.runs is not None:
            return f"no: line {chain.runs + 1} runs instead"
        if chain.unknown is not None:
            return f"unknown: needs {chain.unknown}"
        if condition is None:
            chain.runs = self.s.index
            return None
        value = evaluate(condition, self._scope())
        if isinstance(value, Unknown):
            chain.unknown = condition
            return f"unknown: needs {condition}"
        if boolean(value):
            chain.runs = self.s.index
            return None
        return f"no: needs {condition}"

    def _option(
        self,
        index: int,
        command: str | None,
        data: str,
        reuse: str,
        line: str,
        context: str | None,
        if_lines: list[int],
    ) -> _Pick | None:
        """One option line, after its reuse modifiers; None for a line the game never
        reads that is not an option."""
        own_if = selectable = None
        try:
            if command == "if":
                if context is None:
                    if_lines.append(index)
                own_if, line = _OPTION_IF_RE.match(data).groups()
            elif command == "selectable_if":
                m = _OPTION_IF_RE.match(data)
                if m is None:
                    raise ExpressionError(f"Couldn't parse the line after *selectable_if: {data}")
                selectable, line = m.groups()
            elif command == "print":
                raise _Halt(CANNOT, "the app cannot follow *print in a *choice")
            elif command:
                if command in _VALID:
                    raise ExpressionError(
                        f"Invalid indent? Expected an #option here, not *{command}"
                    )
                raise ExpressionError(f"Non-existent command '{command}'")
            if not _OPTION_TEXT_RE.match(line):
                raise ExpressionError("Expected option starting with #")
        except (ExpressionError, _Halt):
            if context is None:
                raise
            return None
        name = line.strip()[1:].strip()
        if context is not None:
            return _Pick(index, name, reuse, context)
        shown, listed = self._shown(index, own_if, selectable, reuse)
        if listed:
            replace_variables(line, self._scope())  # as parseOptions does, for its errors
        return _Pick(index, name, reuse, shown)

    def _shown(
        self, index: int, own_if: str | None, selectable: str | None, reuse: str
    ) -> tuple[str, bool]:
        """The status of an option the game reads, in the order parseOptions checks,
        and whether the game surely lists it, shown or greyed out."""
        scope = self._scope()
        if own_if is not None:
            value = evaluate(own_if, scope)
            if isinstance(value, Unknown):
                return f"unknown: needs {own_if}", False
            if not boolean(value):
                return f"no: needs {own_if}", False
        selectable_value = None
        if selectable is not None:
            selectable_value = evaluate(selectable, scope)
            if not isinstance(selectable_value, Unknown):
                selectable_value = boolean(selectable_value)
        if reuse != "allow":
            used = self.s.temps.get("choice_used")
            if not truthy(used):
                used = self.s.temps["choice_used"] = {}
            if isinstance(used, dict) and truthy(used.get(str(index))):
                if reuse == "hide":
                    return "no: picked before", False
                return "greyed: picked before", True
        if selectable_value is False:
            return f"greyed: needs {selectable}", True
        if isinstance(selectable_value, Unknown):
            return f"unknown: needs {selectable}", True
        return "yes", True

    def _check_name(self, pick: _Pick, names: dict[str, int], context: str | None) -> None:
        """The game stops when two options it shows have the same text."""
        if context is not None or pick.shown.startswith(("no:", "unknown:")):
            return
        if pick.text in names:
            raise ExpressionError(
                f"Invalid option; conflicts with option '{pick.text}' on line {names[pick.text]}"
            )
        names[pick.text] = pick.index + 1

    def _modifiers(self, line: str) -> tuple[str | None, str, str, str]:
        """(command, data, reuse, line) of a line in a *choice once parseOptions has
        removed its *hide_reuse, *disable_reuse, *allow_reuse and *random_weight."""
        reuse = self.s.temps.get("choice_reuse")
        m = _COMMAND_RE.match(line)
        if m is None:
            return None, "", reuse, line
        command, data = m[1].lower(), m[2].strip()

        def remove(parenthetical: bool) -> None:
            nonlocal line, command, data
            if parenthetical:
                start = line.find("(") + 1
                close = _match_bracket(line, start)
                if close < 0:
                    raise ExpressionError("missing closing parenthesis")
                line = line[close + 1 :].strip()
            else:
                line = _COMMAND_RE.sub(r"\2", line, count=1).strip()
            rest = _COMMAND_RE.match(line)
            command = rest[1].lower() if rest else ""
            data = rest[2].strip() if rest else data

        for name, mode in (("hide_reuse", "hide"), ("disable_reuse", "disable")):
            if command == name:
                reuse = mode
                remove(False)
        if command == "allow_reuse":
            reuse = "allow"
            remove(False)
        if command == "random_weight":
            remove(True)
        return command, data, reuse, line

    # an option walk

    def _pick(self, pick: _Pick) -> None:
        """Start where the game goes when the player picks `pick`
        (Scene.prototype.standardResolution and resetPage)."""
        s = self.s
        s.index = pick.index + 1
        s.indent = self._indent(self._next_line(s.index))
        if pick.reuse not in ("allow", None):
            used = s.temps.get("choice_used")
            if not isinstance(used, dict):
                used = s.temps["choice_used"] = {}
            used[str(pick.index)] = 1
        _reset_purchases(s.temps)
        s.screen_empty, s.pages = True, 0
        self.execute(self.game, s)


@dataclass
class _Node:
    index: int
    indent: int
    children: list[_Node] = field(default_factory=list)


@dataclass
class _Chain:
    """An *if chain in a *choice, as far as the scan has read it."""

    runs: int | None = None  # index of the branch the game runs
    unknown: str | None = None  # the condition the app cannot decide


def _tree(block: list[tuple[int, int]]) -> list[_Node]:
    """The lines of a choice block nested by indent; the top level first."""
    root = _Node(-1, -1)
    stack = [root]
    for index, indent in block:
        while len(stack) > 1 and stack[-1].indent >= indent:
            stack.pop()
        node = _Node(index, indent)
        stack[-1].children.append(node)
        stack.append(node)
    return root.children


def _closing(tokens: deque[Token], kind: str, offset: int) -> int:
    """evaluateReference's findClosingBracket: the index of the CLOSE_<kind> token that
    closes the bracket before tokens[offset], or -1."""
    opens = 0
    for i in range(offset, len(tokens)):
        if tokens[i].name == f"OPEN_{kind}":
            opens += 1
        elif tokens[i].name == f"CLOSE_{kind}":
            if not opens:
                return i
            opens -= 1
    return -1


def _match_bracket(line: str, start: int) -> int:
    """The game's matchBracket(line, "()", start)."""
    depth = 0
    for i in range(start, len(line)):
        if line[i] == "(":
            depth += 1
        elif line[i] == ")":
            if not depth:
                return i
            depth -= 1
    return -1


def _frame(frame: object, key: str, kind: type) -> object:
    """A value of a *gosub or *gosub_scene return point, from the save or the walk."""
    value = frame.get(key) if isinstance(frame, dict) else None
    if not isinstance(value, kind) or isinstance(value, bool):
        raise _Halt(CANNOT, "the save's *gosub return points cannot be read")
    return value


def _fresh_temps(params: list | None = None, looplimit: bool = True) -> dict:
    """The temps a new Scene starts with, or (without `looplimit`) those *goto_scene
    gives the scene it is in, with the jump's parameters."""
    temps: dict = {"choice_reuse": "allow", "choice_user_restored": False, "_choiceEnds": {}}
    if looplimit:
        temps["_looplimit"] = 1000
    if params is not None:
        temps["param"] = params
    return temps


def _reset_purchases(temps: dict) -> None:
    """Scene.prototype.resetCheckedPurchases."""
    for name in [name for name in temps if name.startswith("choice_purchased")]:
        del temps[name]


def _last_line(lines: list[str]) -> int:
    """Index of the last non-blank line, where a scene that runs out ends."""
    index = len(lines) - 1
    while index > 0 and not lines[index].strip():
        index -= 1
    return index


def _same(before: object, after: object) -> bool:
    """Whether a value is unchanged, by the game's `=`."""
    if before is MISSING or after is MISSING:
        return before is after
    if isinstance(before, Unknown) or isinstance(after, Unknown):
        return before == after
    return equals(before, after)


_HANDLERS = {
    "set": _Walker._set,
    "setref": _Walker._setref,
    "temp": _Walker._temp,
    "temp_array": _Walker._temp_array,
    "delete": _Walker._delete,
    "delete_array": _Walker._delete_array,
    "params": _Walker._params,
    "rand": _Walker._rand,
    "looplimit": _Walker._looplimit,
    "hide_reuse": lambda walker, data: walker._reuse("hide"),
    "disable_reuse": lambda walker, data: walker._reuse("disable"),
    "allow_reuse": lambda walker, data: walker._reuse("allow"),
    "save_checkpoint": _Walker._save_checkpoint,
    "check_purchase": _Walker._check_purchase,
    "check_achievements": _Walker._check_achievements,
    "if": _Walker._if,
    "elseif": _Walker._else,
    "elsif": _Walker._else,
    "else": _Walker._else,
    "goto": _Walker._goto,
    "gotoref": _Walker._gotoref,
    "gosub": _Walker._gosub,
    "return": _Walker._return,
    "goto_scene": _Walker._goto_scene,
    "gosub_scene": _Walker._gosub_scene,
    "finish": _Walker._finish,
    "finish_advertisement": _Walker._finish,
    "page_break": _Walker._page_break,
    "page_break_advertisement": _Walker._page_break,
    "delay_break": _Walker._page_break,
    "feedback": _Walker._feedback,
    "subscribe": _Walker._subscribe,
}
