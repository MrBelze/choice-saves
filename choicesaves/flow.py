"""Best single path through one scene.

A scene can hold alternative paths (recaps, premade characters, investigation
routes), so summing every change in it overstates a stat. This module builds the scene's control
flow (*goto, *gosub, *choice, *if, *finish and friends) and finds, for each
numeric stat the scene changes, the highest and lowest value one path through
the scene can leave it at. Conditions are ignored, so every branch counts as
possible. Rules and gaps are in docs/planning/stat-tool.md.

A stat's result is None (with a reason) when the path analysis cannot bound
it; the caller then falls back to summing the scene's changes.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .choicescript import (
    ADD,
    CONDITIONAL,
    FAIRMATH,
    RANGE,
    SET,
    STARTUP,
    Game,
    Line,
    first_word,
    is_option,
    unwrap,
)
from .savefile import tidy

EXIT = -1  # the scene ends: *finish, *goto_scene, end of file and so on
RETURN = -2  # a *return

_ENDS = (
    "finish",
    "goto_scene",
    "goto_random_scene",
    "ending",
    "restart",
    "redirect_scene",
    "restore_game",
    "restore_checkpoint",
    "end_trial",
    "abort",
)
_BRANCHES = ("elseif", "else")

# Reason codes
LOOP = "loop"  # a cycle changes the stat, so a path can repeat it without limit
FLOW = "flow"  # the scene's flow is unclear (computed or missing *goto targets, recursion)
EXPR = "expr"  # the scene sets the stat from an expression or with a computed amount
FAIR = "fairmath"  # fairmath stats are 0-100 whatever the path


@dataclass(frozen=True)
class PathRange:
    high: int | float | None  # highest value at the scene's end; None when unbounded
    low: int | float | None  # lowest value at the scene's end; None when unbounded
    code: str | None = None  # why high or low is None
    detail: str = ""  # where, for the report
    # Highest and lowest value at any point of one path, the start included. A step
    # can be undone later in the scene, so these can lie outside high and low. They
    # are None when high or low is, and equality compares only the fields above.
    top: int | float | None = field(default=None, compare=False)
    bottom: int | float | None = field(default=None, compare=False)


_State = tuple[float, float]  # (a, b): see "best path" below
# Subroutine results, keyed by (label node, the stat's value at the call or None). A
# label node on its own marks a subroutine that is being worked out, to catch recursion.
_Memo = dict[int | tuple[int, float | None], tuple[_State, _State] | None]

# Effect of one line on one stat: ("add", d, floor) or ("set", low, high). The floor is
# the lowest value after a guarded decrease (see choicescript.SetOp.guard), else None.
_Effect = tuple


@dataclass
class _Graph:
    lines: list[Line]
    succ: dict[int, list[int]] = field(default_factory=dict)
    labels: dict[str, int] = field(default_factory=dict)
    gosubs: dict[int, int] = field(default_factory=dict)  # *gosub node -> label node
    exit_calls: dict[int, int] = field(default_factory=dict)  # gosubs whose label can end the scene
    entry: int = EXIT
    unclear: str = ""  # first reason the flow is unclear


@dataclass
class _Node:
    index: int
    children: list[_Node]


class _Unbounded(Exception):
    def __init__(self, line: int):
        self.line = line


class _Unclear(Exception):
    pass


def start_ranges(
    game: Game,
    scene: str = STARTUP,
    starts: dict[str, tuple[int | float, int | float]] | None = None,
    labels: Iterable[str] = (),
) -> dict[str, PathRange]:
    """Highest and lowest value along one path, per numeric stat the scene changes.

    Without `starts`, every such stat starts at its *create value. With it, only the
    stats in `starts` are analysed, each from its given (high, low) on entering.
    `labels` are labels other scenes jump to (*goto_scene <scene> <label>). Each is
    another way into the scene, so the result covers the top and every label.
    """
    lines = game.lines[scene]
    graph = _build(lines)
    by_line: dict[int, list] = {}
    for op in game.ops:
        if op.scene == scene and game.declared[op.stat].kind == "number":
            by_line.setdefault(op.line, []).append(op)
    entries = [graph.entry]
    for label in dict.fromkeys(label.lower() for label in labels):
        node = graph.labels.get(label)
        if node in graph.succ:  # a wired *label line
            entries.append(node)
        else:
            # shown after "<scene>:", like the line-numbered reasons
            _unclear_at(graph, f" no *label {label}, which another scene jumps to")
    reachable = set().union(*(_reach(graph, entry) for entry in entries))

    effects: dict[str, dict[int, _Effect]] = {}
    unknown: dict[str, tuple[str, str]] = {}
    for index, line in enumerate(lines):
        for op in by_line.get(line.number, []):
            stats = effects.setdefault(op.stat, {})
            if op.kind == ADD and op.amount is not None:
                stats[index] = ("add", op.amount, op.guard)
            elif op.kind == SET:
                stats[index] = ("set", op.amount, op.amount)
            elif op.kind == RANGE:
                stats[index] = ("set", op.low, op.high)
            elif index in reachable and op.stat not in unknown:
                code = FAIR if op.kind == FAIRMATH else EXPR
                unknown[op.stat] = (code, f"{scene}:{line.number}")

    analysis = _Analysis(graph, _sccs(graph))
    results: dict[str, PathRange] = {}
    for stat in effects:
        if starts is not None and stat not in starts:
            continue
        if stat in unknown:
            code, where = unknown[stat]
            results[stat] = PathRange(None, None, code, where)
        elif graph.unclear:
            results[stat] = PathRange(None, None, FLOW, f"{scene}:{graph.unclear}")
        else:
            create = game.declared[stat].value
            high, low = starts[stat] if starts is not None else (create, create)
            results[stat] = _merge(
                [analysis.path_range(effects[stat], high, low, scene, e) for e in entries]
            )
    return results


def _merge(ranges: list[PathRange]) -> PathRange:
    """One range covering every entry into a scene: the highest high, the lowest low."""
    if len(ranges) == 1:
        return ranges[0]

    def pick(values: list, best: Callable) -> int | float | None:
        return None if any(v is None for v in values) else best(values)

    high = pick([r.high for r in ranges], max)
    low = pick([r.low for r in ranges], min)
    bad = next((r for r in ranges if r.code), None)
    return PathRange(
        high,
        low,
        bad.code if bad else None,
        bad.detail if bad else "",
        top=None if high is None else pick([r.top for r in ranges], max),
        bottom=None if low is None else pick([r.bottom for r in ranges], min),
    )


# --- building the graph -----------------------------------------------------


def _tree(lines: list[Line]) -> list[_Node]:
    root: list[_Node] = []
    stack: list[tuple[int, list[_Node]]] = [(-1, root)]
    for index, line in enumerate(lines):
        while len(stack) > 1 and stack[-1][0] >= line.indent:
            stack.pop()
        node = _Node(index, [])
        stack[-1][1].append(node)
        stack.append((line.indent, node.children))
    return root


def _build(lines: list[Line]) -> _Graph:
    graph = _Graph(lines)
    for index, line in enumerate(lines):
        if line.command == "label":
            graph.labels.setdefault(first_word(line.args).lower(), index)
    graph.entry = _wire_seq(graph, _tree(lines), EXIT)
    for node, label in graph.gosubs.items():
        if EXIT in _reach(graph, label, with_calls=False):
            graph.exit_calls[node] = label
    return graph


def _unclear(graph: _Graph, line: Line, message: str) -> None:
    _unclear_at(graph, f"{line.number}: {message}")


def _unclear_at(graph: _Graph, text: str) -> None:
    if not graph.unclear:
        graph.unclear = text


def _is_chain(line: Line, command: str) -> bool:
    return unwrap(line)[0] == command and not is_option(line)


def _wire_seq(graph: _Graph, nodes: list[_Node], cont: int) -> int:
    """Wire a list of sibling lines that continue at `cont`; return the first line's node."""
    statements: list[list[_Node]] = []
    for node in nodes:
        line = graph.lines[node.index]
        if statements and line.command in _BRANCHES and _is_chain(line, line.command):
            head = graph.lines[statements[-1][0].index]
            if _is_chain(head, "if") and graph.lines[statements[-1][-1].index].command != "else":
                statements[-1].append(node)
                continue
        statements.append([node])
    nxt = cont
    for statement in reversed(statements):
        nxt = _wire_statement(graph, statement, nxt)
    return nxt


def _wire_statement(graph: _Graph, statement: list[_Node], after: int) -> int:
    node = statement[0]
    line = graph.lines[node.index]
    command, args = unwrap(line)
    succ: list[int]

    if command == "if" and not is_option(line):
        # *if / *elseif / *else chain: each test can go to its body or the next test
        nxt = after
        for branch in reversed(statement):
            body = _wire_seq(graph, branch.children, after)
            branch_line = graph.lines[branch.index]
            graph.succ[branch.index] = [body] if branch_line.command == "else" else [body, nxt]
            nxt = branch.index
        return node.index

    if command in ("choice", "fake_choice"):
        options = _options(graph, node.children)
        succ = [_wire_seq(graph, option.children, after) for option in options] or [after]
    elif command == "goto":
        target = first_word(args).lower()
        if target in graph.labels:
            succ = [graph.labels[target]]
        else:
            _unclear(graph, line, f"*goto to an unknown or computed label '{target}'")
            succ = [EXIT]
    elif command == "gotoref":
        _unclear(graph, line, "*gotoref has a computed label")
        succ = [EXIT]
    elif command == "gosub":
        target = first_word(args).lower()
        if target in graph.labels:
            graph.gosubs[node.index] = graph.labels[target]
        else:
            _unclear(graph, line, f"*gosub to an unknown or computed label '{target}'")
        succ = [after]
    elif command == "return":
        succ = [RETURN]
    elif command in _ENDS:
        succ = [EXIT]
    else:
        succ = [after]  # includes *gosub_scene, which comes back to the next line
    graph.succ[node.index] = succ
    return node.index


def _options(graph: _Graph, nodes: list[_Node]) -> list[_Node]:
    """Options of a *choice, including options inside *if/*elseif/*else blocks."""
    found: list[_Node] = []
    for node in nodes:
        line = graph.lines[node.index]
        if is_option(line):
            found.append(node)
        elif unwrap(line)[0] in CONDITIONAL:
            found.extend(_options(graph, node.children))
    return found


def _successors(graph: _Graph, node: int) -> list[int]:
    """Next nodes. A *gosub also leads into its subroutine when that can end the scene."""
    out = list(graph.succ.get(node, []))
    if node in graph.exit_calls:
        out.append(graph.exit_calls[node])
    return out


def _reach(graph: _Graph, start: int, with_calls: bool = True) -> set[int]:
    """Nodes reachable from `start`, into every called subroutine when `with_calls`."""
    seen = {start}
    stack = [start]
    while stack:
        node = stack.pop()
        nxt_nodes = list(graph.succ.get(node, []))
        if with_calls and node in graph.gosubs:
            nxt_nodes.append(graph.gosubs[node])
        for nxt in nxt_nodes:
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


# --- strongly connected components -------------------------------------------


@dataclass
class _Sccs:
    """Components in the order Tarjan emits them: each after everything it reaches,
    so the component ids reversed are in topological order."""

    of: dict[int, int]  # node -> component id
    members: list[list[int]]
    cyclic: list[bool]


def _sccs(graph: _Graph) -> _Sccs:
    """Tarjan's algorithm without recursion; scenes can have thousands of lines."""
    nodes = sorted(set(graph.succ) | {EXIT, RETURN} | set(graph.gosubs.values()))
    index: dict[int, int] = {}
    low: dict[int, int] = {}
    on_stack: set[int] = set()
    stack: list[int] = []
    of: dict[int, int] = {}
    members: list[list[int]] = []
    counter = 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(_successors(graph, root)))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(_successors(graph, child))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                component: list[int] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    of[member] = len(members)
                    component.append(member)
                    if member == node:
                        break
                members.append(component)
    cyclic = [
        len(component) > 1 or component[0] in _successors(graph, component[0])
        for component in members
    ]
    return _Sccs(of, members, cyclic)


# --- best path ---------------------------------------------------------------

# A state describes the stat's possible values at a point: start + a along paths
# with no absolute set, or b along paths with one. For the high pass both are
# maximums; for the low pass, minimums.


@dataclass(frozen=True)
class _Mode:
    none: float  # the empty value: -inf for high, +inf for low
    better: Callable[[float, float], float]  # max for high, min for low
    grows: Callable[[float], bool]  # a step that moves the value the wrong way in a loop
    pick: int  # index of the set effect's bound: 2 (high) for high, 1 (low) for low


_HIGH = _Mode(-math.inf, max, lambda d: d > 0, 2)
_LOW = _Mode(math.inf, min, lambda d: d < 0, 1)


class _Analysis:
    def __init__(self, graph: _Graph, sccs: _Sccs):
        self.graph = graph
        self.sccs = sccs
        # per component, every edge out of it: (target component, into a subroutine
        # that can end the scene). Built once, as each stat and mode walks the same edges.
        self.edges = [self._edges(c) for c in range(len(sccs.members))]

    def _edges(self, component: int) -> list[tuple[int, bool]]:
        graph, sccs = self.graph, self.sccs
        out = []
        for node in sccs.members[component]:
            for nxt in _successors(graph, node):
                target = sccs.of[nxt]
                if target != component:
                    into_call = (
                        not sccs.cyclic[component]
                        and graph.exit_calls.get(node) == nxt
                        and nxt not in graph.succ.get(node, [])
                    )
                    out.append((target, into_call))
        return out

    def path_range(
        self,
        effects: dict[int, _Effect],
        high: int | float,
        low: int | float,
        scene: str,
        entry: int | None = None,
    ) -> PathRange:
        """Range from `entry` (default: the top of the scene) to the scene's end."""
        entry = self.graph.entry if entry is None else entry
        results: list[int | float | None] = []
        peaks: list[int | float | None] = []
        code, detail = None, ""
        for mode, start in ((_HIGH, high), (_LOW, low)):
            try:
                (a, b), (pa, pb) = self._propagate(entry, effects, mode, {EXIT, RETURN}, {}, start)
            except _Unbounded as e:
                results.append(None)
                peaks.append(None)
                code, detail = LOOP, f"{scene}:{self.graph.lines[e.line].number}"
                continue
            except _Unclear:
                return PathRange(None, None, FLOW, f"{scene}: recursive *gosub")
            value = mode.better(start + a, b)
            results.append(None if math.isinf(value) else tidy(value))
            peaks.append(None if results[-1] is None else tidy(mode.better(start + pa, pb)))
            if results[-1] is None and code is None:
                code, detail = FLOW, f"{scene}: no path reaches the end of the scene"
        return PathRange(results[0], results[1], code, detail, peaks[0], peaks[1])

    def _propagate(
        self,
        entry: int,
        effects: dict[int, _Effect],
        mode: _Mode,
        sinks: set[int],
        memo: _Memo,
        start: int | float | None = None,
    ) -> tuple[_State, _State]:
        """Combined state at `sinks` over all paths from node `entry` (a=0, no set yet),
        and the peak: the best state at any point on the way, `entry` included.

        `start` is the stat's lowest value at `entry` when it is known: in the scene's
        own low pass, and in a subroutine called from it outside a loop (T54). Guard
        floors need it. Without it guards are left out, which can only make the low
        value lower, never wrong the other way.
        """
        sccs = self.sccs
        sink_components = {sccs.of[node] for node in sinks}
        states: dict[int, tuple[float, float]] = {sccs.of[entry]: (0.0, mode.none)}
        result = (mode.none, mode.none)
        peak = (0.0, mode.none)

        def reach(state: _State) -> None:
            nonlocal peak
            peak = (mode.better(peak[0], state[0]), mode.better(peak[1], state[1]))

        for component in reversed(range(len(sccs.members))):
            if component not in states:
                continue
            a, b = states[component]
            members = sccs.members[component]
            if sccs.cyclic[component]:
                for node in members:
                    effect = effects.get(node)
                    if effect and effect[0] == "add" and mode.grows(effect[1]):
                        floor = _floor(effect, mode, start)
                        if floor is None:
                            raise _Unbounded(node)
                        b = mode.better(b, floor)  # a guarded decrease stops at its floor
                    if effect and effect[0] == "set":
                        b = mode.better(b, effect[mode.pick])
                    if node in self.graph.gosubs:
                        (sub_a, sub_b), (peak_a, peak_b) = self._call(node, effects, mode, memo)
                        if mode.grows(sub_a):
                            raise _Unbounded(node)
                        reach((a + peak_a, mode.better(b + peak_a, peak_b)))
                        b = mode.better(b, sub_b)
            else:
                node = members[0]
                a, b = self._apply(node, effects, mode, memo, a, b, start, reach)
            reach((a, b))
            if component in sink_components:
                result = (mode.better(result[0], a), mode.better(result[1], b))
            for target, into_call in self.edges[component]:
                # into a subroutine that can end the scene: the state before the call
                state = states[component] if into_call else (a, b)
                entry = states.get(target)
                states[target] = (
                    state
                    if entry is None
                    else (mode.better(entry[0], state[0]), mode.better(entry[1], state[1]))
                )
        return result, peak

    def _apply(
        self,
        node: int,
        effects: dict[int, _Effect],
        mode: _Mode,
        memo: _Memo,
        a: float,
        b: float,
        start: int | float | None,
        reach: Callable[[_State], None],
    ) -> _State:
        effect = effects.get(node)
        if effect is not None:
            if effect[0] == "add":
                a, b = a + effect[1], b + effect[1]
                floor = _floor(effect, mode, start)
                if floor is not None:
                    low = mode.better(start + a, b)
                    if not math.isinf(low):
                        a, b = mode.none, max(low, floor)  # now a known value: keep it in b
            else:
                a, b = mode.none, effect[mode.pick]
        if node in self.graph.gosubs:
            at = None  # the stat's value at the call, when the low pass knows it
            if mode is _LOW and start is not None:
                value = mode.better(start + a, b)
                at = None if math.isinf(value) else value
            (sub_a, sub_b), (peak_a, peak_b) = self._call(node, effects, mode, memo, at)
            if at is None:
                reach((a + peak_a, mode.better(b + peak_a, peak_b)))
                a, b = a + sub_a, mode.better(b + sub_a, sub_b)
            else:  # the subroutine ran from `at`: the result is a known value
                reach((mode.none, mode.better(at + peak_a, peak_b)))
                a, b = mode.none, mode.better(at + sub_a, sub_b)
        return a, b

    def _call(
        self,
        node: int,
        effects: dict[int, _Effect],
        mode: _Mode,
        memo: _Memo,
        at: float | None = None,
    ) -> tuple[_State, _State]:
        """(a, b) and peak of the subroutine a *gosub calls, from its label to a *return,
        relative to `at`, the stat's value at the call, when it is given."""
        label = self.graph.gosubs[node]
        found = memo.get((label, at))
        if found is not None:
            return found
        if label in memo:
            raise _Unclear()  # the subroutine calls itself
        memo[label] = None
        found = self._propagate(label, effects, mode, {RETURN}, memo, at)
        del memo[label]
        memo[(label, at)] = found
        return found


def _floor(effect: _Effect, mode: _Mode, start: int | float | None) -> int | float | None:
    """The guard floor that bounds the low value after this step, when it applies."""
    if mode is _LOW and start is not None and effect[0] == "add" and effect[2] is not None:
        return effect[2]
    return None


def can_finish(lines: list[Line]) -> bool:
    """Whether a scene can end as *finish does: by *finish, or by running past its
    last line, which the game treats as *finish (Scene.prototype.execute calls
    autofinish). Every line counts, reachable or not, and a *goto the flow cannot
    follow counts as a way to the end."""
    if any(line.command == "finish" for line in lines):
        return True
    graph = _build(lines)
    if graph.entry == EXIT:
        return True  # no executable line
    return any(
        EXIT in succ and unwrap(lines[node])[0] not in _ENDS for node, succ in graph.succ.items()
    )


def label_lines(game: Game, scene: str, label: str = "") -> set[int] | None:
    """Line numbers a *gosub_scene into `scene` at `label` can run, or None when the
    label is unknown. Without a label the call starts at the top of the scene."""
    graph = _build(game.lines[scene])
    start = graph.labels.get(label.lower()) if label else graph.entry
    if start is None:
        return None
    return {graph.lines[node].number for node in _reach(graph, start) if node >= 0}
