"""Suggested min and max for each numeric stat, with the reasons a suggestion is uncertain.

Rules (details in docs/planning/stat-tool.md):

- fairmath: a stat with any %+ or %- change stays in 0-100.
- counter: max = the start (best path through startup.txt) or the highest
  literal set, plus every increase in the other played scenes; min = the
  start or the lowest literal set, and the guard floors of decreases. With any
  unguarded decrease, min = start minus all decreases.
- constant: no played scene changes it, so min = max = the *create value.
- unknown: only expressions or other operators change it; min = max = start.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from .choicescript import (
    ADD,
    EXPR,
    FAIRMATH,
    OTHER,
    RANGE,
    SET,
    STARTUP,
    TYPE,
    Declared,
    Game,
    SetOp,
    Shadow,
)
from .config import StatSpec
from .flow import EXPR as FLOW_EXPR
from .flow import PathRange, start_ranges
from .savefile import SaveFormatError, numeric_value

FAIRMATH_KIND = "fairmath"
COUNTER = "counter"
CONSTANT = "constant"
UNKNOWN = "unknown"


@dataclass(frozen=True)
class Reason:
    code: str  # expr, amount, other, type, mixed, unguarded, subroutine, loop, flow, shadow
    text: str


@dataclass(frozen=True)
class Suggestion:
    stat: str
    kind: str  # fairmath, counter, constant or unknown
    min: int | float
    max: int | float
    start: int | float  # the *create value
    basis: str  # where min and max come from
    reasons: tuple[Reason, ...] = ()

    @property
    def uncertain(self) -> bool:
        return bool(self.reasons)

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(r.code for r in self.reasons))


def suggest(game: Game, start: dict[str, PathRange] | None = None) -> dict[str, Suggestion]:
    """A suggestion for every numeric declared stat, in *create order."""
    if start is None:
        start = start_ranges(game)
    ops: dict[str, list[SetOp]] = defaultdict(list)
    for op in game.ops:
        ops[op.stat].append(op)
    shadows: dict[str, list[Shadow]] = defaultdict(list)
    for shadow in game.shadows:
        shadows[shadow.stat].append(shadow)
    return {
        name: _suggest(declared, ops[name], start.get(name), shadows[name])
        for name, declared in game.declared.items()
        if declared.kind == "number"
    }


def fmt(value: int | float) -> str:
    return str(int(value)) if float(value).is_integer() else str(value)


def span(low: int | float, high: int | float) -> str:
    return f"{fmt(low)} to {fmt(high)}"


def rounded(s: Suggestion) -> tuple[int, int]:
    """Limits as whole numbers, as configs need: min rounded down, max up."""
    return math.floor(s.min), math.ceil(s.max)


def _where(op: SetOp) -> str:
    return f"{op.scene}:{op.line}"


def _times(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _common_reasons(ops: list[SetOp], shadows: list[Shadow]) -> list[Reason]:
    reasons: list[Reason] = []
    by_kind: dict[str, list[SetOp]] = defaultdict(list)
    for op in ops:
        by_kind[op.kind].append(op)
    if by_kind[EXPR]:
        first = by_kind[EXPR][0]
        reasons.append(
            Reason(
                "expr",
                f"set from an expression {_times(len(by_kind[EXPR]), 'time')} "
                f'(first at {_where(first)}: "{first.text}")',
            )
        )
    computed = [op for op in ops if op.kind in (ADD, FAIRMATH) and op.amount is None]
    if computed:
        reasons.append(
            Reason(
                "amount",
                f"{_times(len(computed), 'step')} with a computed amount "
                f'(first at {_where(computed[0])}: "{computed[0].text}")',
            )
        )
    if by_kind[OTHER]:
        first = by_kind[OTHER][0]
        reasons.append(
            Reason(
                "other",
                f'changed with *, /, ^, & or modulo (first at {_where(first)}: "{first.text}")',
            )
        )
    if by_kind[TYPE]:
        first = by_kind[TYPE][0]
        reasons.append(
            Reason("type", f'set to text or true/false (first at {_where(first)}: "{first.text}")')
        )
    subs = [op for op in ops if op.subroutine]
    if subs:
        reasons.append(
            Reason(
                "subroutine",
                f"{_times(len(subs), 'change')} inside subroutines, counted once per call site "
                f"(first at {_where(subs[0])}, {_times(subs[0].calls, 'call')})",
            )
        )
    if shadows:
        scenes = ", ".join(dict.fromkeys(s.scene for s in shadows))
        reasons.append(Reason("shadow", f"a *temp of the same name hides it in {scenes}"))
    return reasons


def _suggest(
    declared: Declared, ops: list[SetOp], start: PathRange | None, shadows: list[Shadow]
) -> Suggestion:
    name, create = declared.name, declared.value
    reasons = _common_reasons(ops, shadows)

    if not ops:
        basis = "not changed by this game's scenes (may come from an imported save)"
        return Suggestion(name, CONSTANT, create, create, create, basis, tuple(reasons))

    if any(op.kind == FAIRMATH for op in ops):
        # call counts do not change a 0-100 limit
        reasons = [r for r in reasons if r.code != "subroutine"]
        plain = [
            op
            for op in ops
            if op.kind == ADD
            or (op.kind == SET and not 0 <= op.amount <= 100)
            or (op.kind == RANGE and not (0 <= op.low and op.high <= 100))
        ]
        if plain:
            reasons.append(
                Reason(
                    "mixed",
                    f"fairmath plus {_times(len(plain), 'plain step')} or set "
                    f'("{plain[0].text}" at {_where(plain[0])}); 0 to 100 assumed',
                )
            )
        if not 0 <= create <= 100:
            reasons.append(Reason("mixed", f"start value {fmt(create)} is outside 0 to 100"))
        return Suggestion(name, FAIRMATH_KIND, 0, 100, create, "fairmath", tuple(reasons))

    if not any(op.kind in (ADD, SET, RANGE) for op in ops):
        basis = "only changed by expressions, other operators or text values; start value kept"
        return Suggestion(name, UNKNOWN, create, create, create, basis, tuple(reasons))

    return _counter(name, create, ops, start, reasons)


def _counter(
    name: str,
    create: int | float,
    ops: list[SetOp],
    start: PathRange | None,
    reasons: list[Reason],
) -> Suggestion:
    startup_ops = [op for op in ops if op.scene == STARTUP]
    other_ops = [op for op in ops if op.scene != STARTUP]
    high_known = start is not None and start.high is not None
    low_known = start is not None and start.low is not None
    if startup_ops and not (high_known and low_known):
        if start is None or start.code != FLOW_EXPR:  # an expression is already a reason
            why = f"{start.code} at {start.detail}" if start is not None else "no path result"
            code = start.code if start is not None else "flow"
            reasons.append(Reason(code, f"startup ({why}): its changes are summed instead"))

    # max: start after startup (or the startup sum), the highest literal set, plus increases
    if startup_ops and high_known:
        base_high, high_ops, high_parts = start.high, other_ops, [_startup_part(create, start.high)]
    else:
        base_high, high_ops, high_parts = create, ops, [f"start {fmt(create)}"]
    sets_high = [op.amount for op in high_ops if op.kind == SET]
    sets_high += [op.high for op in high_ops if op.kind == RANGE]
    if sets_high and max(sets_high) > base_high:
        base_high, high_parts = max(sets_high), [f"set to {fmt(max(sets_high))}"]
    increase = sum(
        op.amount * op.calls for op in high_ops if op.kind == ADD and op.amount and op.amount > 0
    )
    high = base_high + increase
    if increase:
        high_parts.append(f"increases {fmt(increase)}")

    # min: start after startup (or the startup sum), the lowest literal set, guards
    if startup_ops and low_known:
        base_low, low_ops, low_parts = start.low, other_ops, [_startup_part(create, start.low)]
    else:
        base_low, low_ops, low_parts = create, ops, [f"start {fmt(create)}"]
    sets_low = [op.amount for op in low_ops if op.kind == SET]
    sets_low += [op.low for op in low_ops if op.kind == RANGE]
    if sets_low and min(sets_low) < base_low:
        base_low, low_parts = min(sets_low), [f"set to {fmt(min(sets_low))}"]
    decreases = [op for op in low_ops if op.kind == ADD and op.amount and op.amount < 0]
    unguarded = [op for op in decreases if op.guard is None]
    if unguarded:
        total = sum(-op.amount * op.calls for op in decreases)
        low = base_low - total
        low_parts.append(f"decreases {fmt(total)}")
        reasons.append(
            Reason(
                "unguarded",
                f'{_times(len(unguarded), "decrease")} with no "{name} > n" guard '
                f"(first at {_where(unguarded[0])}); min is the start minus all decreases",
            )
        )
    else:
        low = base_low
        floors = [op.guard for op in decreases]
        if floors and min(floors) < low:
            low = min(floors)
            low_parts = [f"guard floor {fmt(low)}"]

    basis = f"max {fmt(high)} = {' + '.join(high_parts)}; min {fmt(low)} = {' - '.join(low_parts)}"
    return Suggestion(name, COUNTER, _tidy(low), _tidy(high), create, basis, tuple(reasons))


def _startup_part(create: int | float, value: int | float) -> str:
    if value == create:
        return f"start {fmt(create)}"
    return f"{fmt(value)} after startup"


def _tidy(value: int | float) -> int | float:
    return int(value) if float(value).is_integer() else value


# --- config check ----------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    stat: str
    kind: str  # undeclared, not numeric, limits, save, not in save, suggested
    text: str


def _outside(
    name: str,
    low: int | float,
    high: int | float,
    saves: dict[str, dict],
    kind: str,
    what: str,
) -> list[Finding]:
    """Save values of one stat outside low..high, one finding for all slots."""
    findings: list[Finding] = []
    parts: list[str] = []
    for slot, stats in saves.items():
        if name not in stats:
            continue
        try:
            value = numeric_value(stats[name])
        except SaveFormatError:
            shown = json.dumps(stats[name], ensure_ascii=False)
            findings.append(Finding(name, "save", f"{slot} value {shown} is not a number"))
            continue
        if not low <= value <= high:
            parts.append(f"{slot} {fmt(value)}")
    if parts:
        verb = "is" if len(parts) == 1 else "are"
        text = f"{' and '.join(parts)} {verb} outside the {what} {span(low, high)}"
        findings.append(Finding(name, kind, text))
    return findings


def compare_config(
    specs: Iterable[StatSpec],
    declared: dict[str, Declared],
    suggestions: dict[str, Suggestion],
    saves: dict[str, dict],
) -> list[Finding]:
    """Differences between a config's stats and the game: stats the game does not declare
    as numbers, limits that differ from the suggestions, and save values the config's
    limits do not allow. A config that matches gives no findings."""
    findings: list[Finding] = []
    for spec in specs:
        name = spec.name
        if name not in declared:
            findings.append(Finding(name, "undeclared", "not declared by the game"))
            continue
        if name not in suggestions:
            kind = declared[name].kind
            findings.append(Finding(name, "not numeric", f"declared as {kind}, not a number"))
            continue
        s = suggestions[name]
        low, high = rounded(s)
        if (spec.min, spec.max) != (low, high):
            note = ""
            if s.kind == CONSTANT:
                note = "; not changed by this game's scenes"
            elif s.uncertain:
                note = f"; uncertain: {', '.join(s.codes)}"
            text = f"config {span(spec.min, spec.max)}, suggested {span(low, high)}{note}"
            findings.append(Finding(name, "limits", text))
        findings += _outside(name, spec.min, spec.max, saves, "save", "configured")
        missing = [slot for slot, stats in saves.items() if name not in stats]
        if missing:
            findings.append(Finding(name, "not in save", f"not in {' or '.join(missing)}"))
    return findings


def outside_suggested(suggestions: dict[str, Suggestion], saves: dict[str, dict]) -> list[Finding]:
    """Save values outside the suggested limits: the game reached them, or the save was edited."""
    findings: list[Finding] = []
    for name, s in suggestions.items():
        low, high = rounded(s)
        findings += [
            f
            for f in _outside(name, low, high, saves, "suggested", "suggested")
            if f.kind != "save"
        ]
    return findings
