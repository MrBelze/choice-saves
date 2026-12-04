"""Suggested min and max for each numeric stat, with the reasons a suggestion is uncertain.

Rules (details in docs/planning/stat-tool.md):

- fairmath: a stat with any %+ or %- change stays in 0-100.
- counter: the highest and lowest value along the best single path through
  each played scene, starting from the *create value. Each scene starts from
  the scenes that can lead into it, so a scene picked instead of another does
  not start from that one's changes. A scene whose path cannot be bounded (a
  loop, unclear flow, an expression) and a scene reached only by *gosub_scene
  are summed instead: max adds every increase, min follows the guard floors,
  and an unguarded decrease subtracts all of that scene's decreases.
- constant: no played scene changes it, so min = max = the *create value.
- unknown: only expressions or other operators change it; min = max = start.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from itertools import pairwise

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
    scene_jumps,
)
from .config import StatSpec
from .flow import EXPR as FLOW_EXPR
from .flow import LOOP, PathRange, can_finish, label_lines, start_ranges
from .savefile import SaveFormatError, fmt, numeric_value, tidy

FAIRMATH_KIND = "fairmath"
COUNTER = "counter"
CONSTANT = "constant"
UNKNOWN = "unknown"
IMPORTED = "imported"  # not changed by this game, but its value comes from an imported save


@dataclass(frozen=True)
class Reason:
    code: str  # expr, amount, other, type, mixed, unguarded, subroutine, loop, flow, shadow
    text: str


@dataclass(frozen=True)
class Suggestion:
    stat: str
    kind: str  # fairmath, counter, constant, unknown or imported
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


def suggest(
    game: Game,
    imported: dict[str, tuple[int | float, int | float]] | None = None,
    source: str = "",
) -> dict[str, Suggestion]:
    """A suggestion for every numeric declared stat, in *create order.

    `imported` gives the (min, max) of each stat in a save this game can import, from
    the game `source`. An import replaces startup.txt, so those values are walked
    through the other scenes, and the suggestion covers both a new and an imported start.
    """
    ops: dict[str, list[SetOp]] = defaultdict(list)
    for op in game.ops:
        ops[op.stat].append(op)
    shadows: dict[str, list[Shadow]] = defaultdict(list)
    for shadow in game.shadows:
        shadows[shadow.stat].append(shadow)
    walks = _walk(game, ops)
    result = {
        name: _suggest(declared, ops[name], walks.get(name), shadows[name])
        for name, declared in game.declared.items()
        if declared.kind == "number"
    }
    if imported:
        starts = {name: imported[name] for name in result if name in imported}
        after = _walk(game, ops, starts, skip_startup=True)
        for name, (low, high) in starts.items():
            result[name] = _with_import(result[name], low, high, after.get(name), source)
    return result


def _with_import(
    s: Suggestion,
    low: int | float,
    high: int | float,
    walk: _Walk | None,
    source: str,
) -> Suggestion:
    """Widen a suggestion to cover a save imported with values low..high."""
    if s.kind == FAIRMATH_KIND:
        return s  # fairmath keeps any start in 0-100
    walk = walk or _Walk(high, low, high, low)  # no later scene changes it
    top, bottom = walk.top, walk.bottom
    high_parts = [f"imported {fmt(high)}", *walk.high_parts]
    low_parts = [f"imported {fmt(low)}", *walk.low_parts]
    basis = (
        f"{s.basis}; with an import from {source}: max {fmt(top)} = {', '.join(high_parts)}; "
        f"min {fmt(bottom)} = {', '.join(low_parts)}"
    )
    reasons = (*s.reasons, *(r for r in dict.fromkeys(walk.reasons) if r not in s.reasons))
    kind = s.kind
    if kind == CONSTANT and (bottom, top) != (s.min, s.max):
        kind = IMPORTED
        basis = f"not changed by this game's scenes; imported from {source}: {span(low, high)}"
    return replace(
        s,
        kind=kind,
        min=tidy(min(s.min, bottom)),
        max=tidy(max(s.max, top)),
        basis=basis,
        reasons=reasons,
    )


def chain_scenes(game: Game) -> list[str]:
    """Played scenes walked one after another: all but those reached only by *gosub_scene."""
    return [s for s in game.played if s not in game.gosub_scenes]


_ENTERS = ("goto_scene", "redirect_scene", "goto_random_scene")  # jumps that do not come back


def back_jump(game: Game) -> str:
    """The first *goto_scene, *redirect_scene or *goto_random_scene to the same or an
    earlier scene, or ""."""
    chain = chain_scenes(game)
    position = {scene: i for i, scene in enumerate(chain)}
    for i, scene in enumerate(chain):
        for line, target, _ in scene_jumps(game.lines[scene], _ENTERS):
            if target in position and position[target] <= i:
                return f"{scene}:{line.number} goes back to {target}"
    return ""


def next_scenes(game: Game) -> dict[str, tuple[str, ...]]:
    """The walked scenes the game can go to from each walked scene.

    *finish, and running past the last line, go to the next *scene_list entry. The
    last entry and a scene outside the list have none, so the game ends there.
    *goto_scene, *redirect_scene and *goto_random_scene go to their targets; *ending,
    *restart and the other ends go nowhere. A walked scene that no path from startup
    reaches, such as one entered only by a computed jump, follows the scene before it
    in order, as every scene did before T45. Order: the next list entry, the jump
    targets by line, then such scenes.
    """
    chain = chain_scenes(game)
    walked = set(chain)
    following = dict(pairwise(game.scene_list))
    nexts: dict[str, list[str]] = {}
    for scene in chain:
        lines = game.lines[scene]
        out = [following[scene]] if following.get(scene) in walked and can_finish(lines) else []
        for _, target, _ in scene_jumps(lines, _ENTERS):
            if target in walked and target not in out:
                out.append(target)
        nexts[scene] = out
    while True:
        reached, stack = {STARTUP}, [STARTUP]
        while stack:
            for target in nexts.get(stack.pop(), []):
                if target not in reached:
                    reached.add(target)
                    stack.append(target)
        missed = [i for i, scene in enumerate(chain) if scene not in reached]
        if not missed:
            return {scene: tuple(out) for scene, out in nexts.items()}
        # every scene before the first missed one is reached, so this links it in
        nexts[chain[missed[0] - 1]].append(chain[missed[0]])


def scene_plan(game: Game) -> tuple[list[str], list[str], str]:
    """How the walk uses the played scenes: (best, summed, why summed).

    `best` are the chain scenes whose best path is followed, in order. After a back
    jump only startup is; the rest of the chain is summed, as are the scenes only
    reached by *gosub_scene.
    """
    chain, jump = chain_scenes(game), back_jump(game)
    best = [STARTUP] if jump else chain
    summed = [s for s in chain if s not in best] + list(game.gosub_scenes)
    return best, summed, jump or "only reached by *gosub_scene"


@dataclass
class _Walk:
    """One stat's walk: the best end values so far (high, low), the extremes at any
    point so far (top, bottom), and how the extremes were reached."""

    high: int | float
    low: int | float
    top: int | float
    bottom: int | float
    high_parts: list[str] = field(default_factory=list)
    low_parts: list[str] = field(default_factory=list)
    summed: set[tuple[str, int]] = field(default_factory=set)  # (scene, line) of summed ops
    reasons: list[Reason] = field(default_factory=list)


@dataclass(frozen=True)
class _Visit:
    """One stat in one walked scene: the best values on leaving (high, low), the
    extremes in the scene, entering values included (top, bottom), the scenes the
    entering high and low came from (None for startup), and which sides were summed."""

    high: int | float
    low: int | float
    top: int | float
    bottom: int | float
    high_from: str | None = None
    low_from: str | None = None
    high_summed: bool = False
    low_summed: bool = False


def scenes_before(game: Game) -> dict[str, list[str]]:
    """For each walked scene, the walked scenes the walk starts it from, in order.

    These are the scenes that lead into it (next_scenes). After a back jump every
    scene follows the one before it in order, because the scenes after startup are
    summed. A lead from a later scene, which only a *scene_list that does not start
    with startup gives, is left out, and a scene left with none follows the one before it.
    """
    chain = chain_scenes(game)
    before: dict[str, list[str]] = {scene: [] for scene in chain}
    if not back_jump(game):
        position = {scene: i for i, scene in enumerate(chain)}
        for scene, targets in next_scenes(game).items():
            for target in targets:
                if position[target] > position[scene]:
                    before[target].append(scene)
    for previous, scene in pairwise(chain):
        if not before[scene]:
            before[scene].append(previous)
    return before


def _walk(
    game: Game,
    ops: dict[str, list[SetOp]],
    starts: dict[str, tuple[int | float, int | float]] | None = None,
    skip_startup: bool = False,
) -> dict[str, _Walk]:
    """Walk the played scenes in the order the game can play them, following the best
    path through each.

    Each stat starts at its *create value, or at (low, high) from `starts`; with
    `starts`, only those stats are walked. A scene starts from the highest high and
    the lowest low of the scenes before it (scenes_before), so a scene picked instead
    of another does not start from that one's changes.
    """
    begin: dict[str, tuple[int | float, int | float]] = {}
    for name, d in game.declared.items():
        if d.kind != "number" or not ops[name] or (starts is not None and name not in starts):
            continue
        begin[name] = starts[name] if starts is not None else (d.value, d.value)
    walks = {name: _Walk(high, low, high, low) for name, (low, high) in begin.items()}
    by_scene: dict[str, dict[str, list[SetOp]]] = defaultdict(lambda: defaultdict(list))
    for name in walks:
        for op in ops[name]:
            by_scene[op.scene][name].append(op)
    best, _, why = scene_plan(game)
    labels = _entry_labels(game)
    chain, before = chain_scenes(game), scenes_before(game)

    visits: dict[str, dict[str, _Visit]] = {}
    for scene in chain:
        visit = {name: _entering(visits, before[scene], name, walks[name]) for name in walks}
        touched = by_scene.get(scene, {})
        if touched and not (skip_startup and scene == STARTUP):
            if scene in best:
                entering = {name: (visit[name].high, visit[name].low) for name in touched}
                ranges = start_ranges(game, scene, entering, labels.get(scene, ()))
            else:  # summed after a back jump
                ranges = {name: PathRange(None, None, LOOP, why) for name in touched}
            for name, scene_ops in touched.items():
                v = visit[name]
                inside = _Walk(v.high, v.low, v.high, v.low)
                path = ranges.get(name, PathRange(None, None))
                sum_high, sum_low = _step(inside, scene, scene_ops, path)
                walks[name].summed |= inside.summed
                walks[name].reasons += inside.reasons
                visit[name] = replace(
                    v,
                    high=inside.high,
                    low=inside.low,
                    top=inside.top,
                    bottom=inside.bottom,
                    high_summed=sum_high,
                    low_summed=sum_low,
                )
        visits[scene] = visit
    ends = [scene for scene in chain if not any(scene in before[s] for s in chain)]
    for name, walk in walks.items():
        _extremes(walk, name, visits, chain, ends)
    for scene in game.gosub_scenes:
        for name, scene_ops in by_scene.get(scene, {}).items():
            _step(walks[name], scene, scene_ops, None)
    _calls_into_chain(game, walks, by_scene)
    return walks


def _entering(
    visits: dict[str, dict[str, _Visit]], before: list[str], name: str, start: _Walk
) -> _Visit:
    """A stat's values on entering a scene: the highest high and the lowest low of the
    scenes before it, the first in order on a tie, or the start for startup."""
    if not before:
        return _Visit(start.high, start.low, start.high, start.low)
    high_from = max(before, key=lambda s: visits[s][name].high)
    low_from = min(before, key=lambda s: visits[s][name].low)
    high, low = visits[high_from][name].high, visits[low_from][name].low
    return _Visit(high, low, high, low, high_from, low_from)


def _extremes(
    walk: _Walk, name: str, visits: dict[str, dict[str, _Visit]], chain: list[str], ends: list[str]
) -> None:
    """Set a walked stat's extremes, the parts of its basis and its end values.

    The top is the highest value in any scene, and its parts name the scenes on the path
    to the first scene that reaches it. The end values, which *gosub_scene sums start
    from, are the widest of the scenes that the game can end in.
    """
    top_scene = max(chain, key=lambda s: visits[s][name].top)
    bottom_scene = min(chain, key=lambda s: visits[s][name].bottom)
    walk.high_parts = _path_parts(visits, name, top_scene, walk.top, high=True)
    walk.low_parts = _path_parts(visits, name, bottom_scene, walk.bottom, high=False)
    walk.top = max(walk.top, visits[top_scene][name].top)
    walk.bottom = min(walk.bottom, visits[bottom_scene][name].bottom)
    walk.high = max(visits[scene][name].high for scene in ends)
    walk.low = min(visits[scene][name].low for scene in ends)


def _path_parts(
    visits: dict[str, dict[str, _Visit]], name: str, scene: str, start: int | float, high: bool
) -> list[str]:
    """Basis parts for the path from startup to `scene`: each scene that moved the
    extreme along it, with the change, as `scene +3` or `scene -2 (summed)`."""
    path: list[str] = []
    at: str | None = scene
    while at is not None:
        path.append(at)
        at = visits[at][name].high_from if high else visits[at][name].low_from
    parts: list[str] = []
    extreme = start
    for at in reversed(path):
        v = visits[at][name]
        value, summed = (v.top, v.high_summed) if high else (v.bottom, v.low_summed)
        if (value > extreme) if high else (value < extreme):
            parts.append(f"{at} {_signed(value - extreme)}{' (summed)' if summed else ''}")
            extreme = value
    return parts


def _entry_labels(game: Game) -> dict[str, list[str]]:
    """Labels that played scenes enter a scene at (*goto_scene / *redirect_scene <scene>
    <label>), per target scene. The walk starts the scene's best path at each of them too."""
    labels: dict[str, list[str]] = defaultdict(list)
    for scene in game.played:
        for _, target, label in scene_jumps(game.lines[scene], ("goto_scene", "redirect_scene")):
            if label and target in game.lines and label not in labels[target]:
                labels[target].append(label)
    return dict(labels)


def _calls_into_chain(
    game: Game, walks: dict[str, _Walk], by_scene: dict[str, dict[str, list[SetOp]]]
) -> None:
    """*gosub_scene calls into a scene that is also walked in order. The walk only
    follows that scene from its top, so the code each call can run is summed once per
    call site."""
    chain = set(chain_scenes(game))
    sites: Counter[tuple[str, str]] = Counter()
    for scene in game.played:
        for _, target, label in scene_jumps(game.lines[scene], ("gosub_scene",)):
            if target in chain:
                sites[(target, label)] += 1
    for (scene, label), count in sites.items():
        touched = by_scene.get(scene)
        if not touched:
            continue
        numbers = label_lines(game, scene, label)
        where = f"{scene} {label}".strip()
        for name, scene_ops in touched.items():
            called = [
                replace(op, calls=op.calls * count)
                for op in scene_ops
                if numbers is None or op.line in numbers
            ]
            if not called:
                continue
            walk = walks[name]
            before = (walk.top, walk.bottom)
            _step(walk, where, called, None)
            if (walk.top, walk.bottom) != before:
                text = (
                    f"*gosub_scene {where} is called from {_times(count, 'place')}; "
                    "its changes are summed once per call"
                )
                walk.reasons.append(Reason("subroutine", text))


def _step(walk: _Walk, scene: str, ops: list[SetOp], path: PathRange | None) -> tuple[bool, bool]:
    """Apply one scene: its best path when known, else the sum of its changes.
    Return whether the high and the low side were summed.

    `path` is None for a scene reached only by *gosub_scene, which is always summed.
    A PathRange(None, None) without a code means the scene has no path effect.
    """
    if path is not None and path.code is None and path.high is None:
        return False, False  # no add, set or range on a reachable line
    old_top, old_bottom = walk.top, walk.bottom
    sum_high = path is None or path.high is None
    sum_low = path is None or path.low is None
    if sum_high:
        sets = [op.amount for op in ops if op.kind == SET]
        sets += [op.high for op in ops if op.kind == RANGE]
        base = max([walk.high, *sets])
        walk.high = base + sum(
            op.amount * op.calls for op in ops if op.kind == ADD and op.amount and op.amount > 0
        )
    else:
        walk.high = path.high
    # a summed high is at least every value inside the scene; a path gives its own peak
    walk.top = max(walk.top, walk.high if sum_high else path.top)
    if sum_low:
        sets = [op.amount for op in ops if op.kind == SET]
        sets += [op.low for op in ops if op.kind == RANGE]
        base = min([walk.low, *sets])
        decreases = [op for op in ops if op.kind == ADD and op.amount and op.amount < 0]
        if any(op.guard is None for op in decreases):
            walk.low = base - sum(-op.amount * op.calls for op in decreases)
        else:
            walk.low = min([base, *(op.guard for op in decreases)])
    else:
        walk.low = path.low
    walk.bottom = min(walk.bottom, walk.low if sum_low else path.bottom)
    if sum_high or sum_low:
        walk.summed.update((op.scene, op.line) for op in ops)
        if path is not None and path.code != FLOW_EXPR:  # an expression is already a reason
            why = f"{path.code} at {path.detail}"
            walk.reasons.append(
                Reason(path.code, f"{scene} ({why}): its changes are summed instead")
            )
    note = " (summed)"
    if walk.top != old_top:
        walk.high_parts.append(f"{scene} {_signed(walk.top - old_top)}{note if sum_high else ''}")
    if walk.bottom != old_bottom:
        change = _signed(walk.bottom - old_bottom)
        walk.low_parts.append(f"{scene} {change}{note if sum_low else ''}")
    return sum_high, sum_low


def _signed(value: int | float) -> str:
    return f"+{fmt(value)}" if value > 0 else fmt(value)


def span(low: int | float, high: int | float) -> str:
    return f"{fmt(low)} to {fmt(high)}"


def rounded(s: Suggestion) -> tuple[int, int]:
    """Limits as whole numbers, as configs need: min rounded down, max up."""
    return math.floor(s.min), math.ceil(s.max)


def _where(op: SetOp) -> str:
    return f"{op.scene}:{op.line}"


def _first(ops: list[SetOp]) -> str:
    return f'(first at {_where(ops[0])}: "{ops[0].text}")'


def _times(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _common_reasons(ops: list[SetOp], shadows: list[Shadow]) -> list[Reason]:
    reasons: list[Reason] = []
    by_kind: dict[str, list[SetOp]] = defaultdict(list)
    for op in ops:
        by_kind[op.kind].append(op)
    if exprs := by_kind[EXPR]:
        text = f"set from an expression {_times(len(exprs), 'time')} {_first(exprs)}"
        reasons.append(Reason("expr", text))
    computed = [op for op in ops if op.kind in (ADD, FAIRMATH) and op.amount is None]
    if computed:
        text = f"{_times(len(computed), 'step')} with a computed amount {_first(computed)}"
        reasons.append(Reason("amount", text))
    if others := by_kind[OTHER]:
        reasons.append(Reason("other", f"changed with *, /, ^, & or modulo {_first(others)}"))
    if typed := by_kind[TYPE]:
        reasons.append(Reason("type", f"set to text or true/false {_first(typed)}"))
    if shadows:
        scenes = ", ".join(dict.fromkeys(s.scene for s in shadows))
        reasons.append(Reason("shadow", f"a *temp of the same name hides it in {scenes}"))
    return reasons


def _suggest(
    declared: Declared, ops: list[SetOp], walk: _Walk | None, shadows: list[Shadow]
) -> Suggestion:
    name, create = declared.name, declared.value
    reasons = _common_reasons(ops, shadows)

    if not ops:
        basis = "not changed by this game's scenes (may come from an imported save)"
        return Suggestion(name, CONSTANT, create, create, create, basis, tuple(reasons))

    if any(op.kind == FAIRMATH for op in ops):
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

    return _counter(name, create, ops, walk, reasons)


def _counter(
    name: str,
    create: int | float,
    ops: list[SetOp],
    walk: _Walk,
    reasons: list[Reason],
) -> Suggestion:
    reasons += walk.reasons
    subs = [op for op in ops if op.subroutine and (op.scene, op.line) in walk.summed]
    if subs:
        reasons.append(
            Reason(
                "subroutine",
                f"{_times(len(subs), 'change')} inside subroutines in summed scenes, counted "
                f"once per call site (first at {_where(subs[0])}, {_times(subs[0].calls, 'call')})",
            )
        )
    unguarded = [
        op
        for op in ops
        if op.kind == ADD
        and op.amount
        and op.amount < 0
        and op.guard is None
        and (op.scene, op.line) in walk.summed
    ]
    if unguarded:
        reasons.append(
            Reason(
                "unguarded",
                f'{_times(len(unguarded), "decrease")} with no "{name} > n" guard '
                f"in a summed scene (first at {_where(unguarded[0])}); the min subtracts all of "
                "that scene's decreases",
            )
        )
    high = ", ".join([f"start {fmt(create)}", *walk.high_parts])
    low = ", ".join([f"start {fmt(create)}", *walk.low_parts])
    basis = f"max {fmt(walk.top)} = {high}; min {fmt(walk.bottom)} = {low}"
    low_limit, high_limit = tidy(walk.bottom), tidy(walk.top)
    return Suggestion(name, COUNTER, low_limit, high_limit, create, basis, tuple(reasons))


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
    """Numeric save values of one stat outside low..high, as one finding for all slots."""
    parts: list[str] = []
    for slot, stats in saves.items():
        if name not in stats:
            continue
        try:
            value = numeric_value(stats[name])
        except SaveFormatError:
            continue  # compare_config reports it
        if not low <= value <= high:
            parts.append(f"{slot} {fmt(value)}")
    if not parts:
        return []
    verb = "is" if len(parts) == 1 else "are"
    return [
        Finding(name, kind, f"{' and '.join(parts)} {verb} outside the {what} {span(low, high)}")
    ]


def _not_numbers(name: str, saves: dict[str, dict]) -> list[Finding]:
    """Save values of one stat that are not numbers."""
    findings: list[Finding] = []
    for slot, stats in saves.items():
        if name not in stats:
            continue
        try:
            numeric_value(stats[name])
        except SaveFormatError:
            shown = json.dumps(stats[name], ensure_ascii=False)
            findings.append(Finding(name, "save", f"{slot} value {shown} is not a number"))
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
        findings += _not_numbers(name, saves)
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
        findings += _outside(name, low, high, saves, "suggested", "suggested")
    return findings
