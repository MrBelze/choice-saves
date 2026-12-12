import time

import pytest
from conftest import SCENES, tree_snapshot

from choicesaves.choicescript import (
    ADD,
    EXPR,
    FAIRMATH,
    OTHER,
    RANGE,
    SET,
    TYPE,
    ChartRow,
    ChoiceScriptError,
    Declared,
    Line,
    SetSpec,
    classify_range,
    classify_set,
    condition,
    conjuncts,
    disjuncts,
    literal,
    lower_bound,
    parse_game,
    parse_lines,
    scene_jumps,
    unwrap,
)
from choicesaves.gamefiles import load_scenes


def game(startup: str, **scenes: str):
    return parse_game({"startup": startup, **scenes})


def ops_of(g, stat):
    return [op for op in g.ops if op.stat == stat]


def guards(startup: str, stat: str = "x"):
    """(line, amount, guard floor) of each op on `stat`."""
    return [(op.line, op.amount, op.guard) for op in ops_of(game(startup), stat)]


# --- lines -------------------------------------------------------------------


def test_parse_lines():
    text = "﻿*Title My Game\r\n\n*comment skipped\n\t*Set x +1\n    #Option text\r\nplain"
    assert parse_lines(text) == [
        Line(1, 0, "*Title My Game", "title", "My Game"),
        Line(4, 1, "*Set x +1", "set", "x +1"),
        Line(5, 4, "#Option text", None, ""),
        Line(6, 0, "plain", None, ""),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("*if x > 1", "x > 1"),
        ("*elseif (x > 1) and (y)", "(x > 1) and (y)"),
        ("*if (x > 1) #Option", "(x > 1)"),
        ('*selectable_if (name = "a)") #Pick', '(name = "a)")'),
        ("*disable_reuse *if (x > 1) #Option", "(x > 1)"),
        ("*hide_reuse #Option", None),
        ("*else", None),
        ("*set x 1", None),
    ],
)
def test_condition(text, expected):
    assert condition(parse_lines(text)[0]) == expected


# --- *create -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value", "kind"),
    [
        ("20", 20, "number"),
        ("-3", -3, "number"),
        ("2.5", 2.5, "number"),
        ('"unknown"', "unknown", "text"),
        ('"say \\"hi\\""', 'say "hi"', "text"),
        ('""', "", "text"),
        ("TRUE", True, "boolean"),
        ("false", False, "boolean"),
        ("other_var", None, "unknown"),
        ('"50" 1', None, "unknown"),
    ],
)
def test_literal(text, value, kind):
    assert literal(text) == (value, kind)


def test_declared_stats():
    g = game(
        '*create Forceful 20\n*create name "Ana"\n*create flag true\n'
        "*create odd other\n*create forceful 99\n*create\n",
        ch1="*create late 1\n",
    )
    assert g.declared == {
        "forceful": Declared("forceful", 20, "number", 1),
        "name": Declared("name", "Ana", "text", 2),
        "flag": Declared("flag", True, "boolean", 3),
        "odd": Declared("odd", None, "unknown", 4),
    }
    assert [str(n) for n in g.notes] == [
        "startup:4: *create odd: value 'other' is not understood",
        "startup:5: forceful is declared twice; the first counts",
        "startup:6: *create without a name",
        "ch1:1: *create outside startup is ignored",
    ]


def test_no_startup_scene():
    with pytest.raises(ChoiceScriptError):
        parse_game({"ch1": ""})


# --- scene list and played scenes --------------------------------------------


def test_played_scenes():
    g = game(
        "*scene_list\n\tstartup\n\t$ ch1\n\t$ch2\n\tgone\n*create x 0\n",
        ch1="*gosub_scene sub\n*gosub_scene sub label\n*goto_scene side\n",
        ch2="*redirect_scene ch1\n*goto_scene {next}\n*gosub_scene nowhere\n",
        sub="*set x +1\n*return\n",
        side="*gosub_scene shared\n",
        shared="*return\n",
        choicescript_stats="*goto_scene extra\n",
        extra="",
        screenshots="*set x 99\n",
    )
    assert g.scene_list == ("startup", "ch1", "ch2", "gone")
    assert g.played == ("startup", "ch1", "ch2", "sub", "side", "shared")
    assert g.unplayed == ("choicescript_stats", "extra", "screenshots")
    assert g.gosub_scenes == {"sub": 2, "shared": 1}
    assert g.stats_screen == ("choicescript_stats", "extra")
    assert [str(n) for n in g.notes] == [
        "startup:0: scene 'gone' in *scene_list not found",
        "ch2:2: *goto_scene with a computed target",
        "ch2:3: scene 'nowhere' not found",
    ]
    assert [op.scene for op in g.ops] == ["sub"]  # screenshots is not played


def test_elsif_is_read_as_elseif():
    lines = parse_lines("*if x\n\t*set x 1\n*ElsIf y\n\t*set x 2\n*hide_reuse *elsif z\n")
    assert [line.command for line in lines] == ["if", "set", "elseif", "set", "hide_reuse"]
    assert unwrap(lines[4]) == ("elseif", "z")
    g = game("*create x 5\n*if y\n\t*set x 1\n*elsif x > 2\n\t*set x -1\n")
    assert [(op.line, op.guard) for op in ops_of(g, "x")] == [(3, None), (5, 2)]


def test_goto_random_scene_targets_are_played():
    g = game(
        "*scene_list\n\tstartup\n\tch1\n*create x 0\n",
        ch1="*goto_random_scene\n\ta\n\t*allow_reuse b\n\t*if (x > 1) c\n"
        "\t*allow_reuse *if ((x > 2) and (x < 9)) d\n*set x 1\n",
        a="",
        b="",
        c="",
        d="",
        e="",
    )
    assert g.played == ("startup", "ch1", "a", "b", "c", "d")
    assert g.unplayed == ("e",)
    assert [t for _, t, _ in scene_jumps(g.lines["ch1"])] == ["a", "b", "c", "d"]


def test_scene_reached_by_goto_scene_is_not_a_subroutine():
    g = game(
        "*scene_list\n\tstartup\n\tch1\n*create x 0\n",
        ch1="*gosub_scene sub\n*goto_scene sub\n",
        sub="*set x +1\n",
    )
    assert g.gosub_scenes == {}
    assert ops_of(g, "x")[0].calls == 1


# --- *set --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "spec"),
    [
        ("x %+10", SetSpec("x", FAIRMATH, 10)),
        ("x %- 5", SetSpec("x", FAIRMATH, -5)),
        ("x %+(y * 2)", SetSpec("x", FAIRMATH, None)),
        ("x +1", SetSpec("x", ADD, 1)),
        ("natef+1", SetSpec("natef", ADD, 1)),
        ("x - 2", SetSpec("x", ADD, -2)),
        ("x -1", SetSpec("x", ADD, -1)),  # no negative number token in ChoiceScript
        ("x +2.5", SetSpec("x", ADD, 2.5)),
        ("x +(y)", SetSpec("x", ADD, None)),
        ("x - y", SetSpec("x", ADD, None)),
        ("x *2", SetSpec("x", OTHER)),
        ("x / 2", SetSpec("x", OTHER)),
        ("x ^2", SetSpec("x", OTHER)),
        ('x & "s"', SetSpec("x", OTHER)),
        ("x modulo 3", SetSpec("x", OTHER)),
        ("Charming 67", SetSpec("charming", SET, 67)),
        ("x 0", SetSpec("x", SET, 0)),
        ('x "high"', SetSpec("x", TYPE)),
        ("x TRUE", SetSpec("x", TYPE)),
        ("faces (100 - delgados)", SetSpec("faces", EXPR)),
        ("x y", SetSpec("x", EXPR)),
        ("x 5 + y", SetSpec("x", EXPR)),
        ("x", SetSpec("x", EXPR)),
        ("{ref} 3", SetSpec(None, EXPR)),
        ("arr[1] 2", SetSpec(None, EXPR)),
        ("arr [i] +1", SetSpec(None, EXPR)),
    ],
)
def test_classify_set(args, spec):
    assert classify_set(args) == spec


@pytest.mark.parametrize(
    ("args", "spec"),
    [
        ("x 0 10", SetSpec("x", RANGE, low=0, high=10)),
        ("X -5 5", SetSpec("x", RANGE, low=-5, high=5)),
        ("x 1 max", SetSpec("x", EXPR)),
        ("x 0.5 1", SetSpec("x", EXPR)),
        ("x", SetSpec("x", EXPR)),
        ("{x} 1 2", SetSpec(None, EXPR)),
    ],
)
def test_classify_range(args, spec):
    assert classify_range(args) == spec


def test_ops_only_for_declared_stats_and_computed_targets_noted():
    g = game(
        "*create x 0\n*temp t 0\n*set t +1\n*set x +1\n*set {name} 3\n"
        '*setref "x" 2\n*input_number x 0 5\n*rand t 1 2\n'
    )
    assert [(op.line, op.kind) for op in g.ops] == [(4, ADD), (7, RANGE)]
    assert [str(n) for n in g.notes] == [
        "startup:5: *set with a computed target: any stat may change",
        "startup:6: *setref: any stat may change here",
    ]
    assert g.ops[0].text == "*set x +1"


def test_temp_with_a_stat_name_shadows_it_in_that_scene():
    g = game(
        "*scene_list\n\tstartup\n\tch1\n\tch2\n*create gold 0\n",
        ch1="*set gold +1\n*temp gold 5\n*set gold +2\n",
        ch2="*set gold +3\n",
    )
    assert [(op.scene, op.amount) for op in g.ops] == [("ch2", 3)]
    assert [(s.stat, s.scene, s.line) for s in g.shadows] == [("gold", "ch1", 2)]


# --- guards ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cond", "parts"),
    [
        ("x > 0", ["x > 0"]),
        ("((x > 0))", ["x > 0"]),
        ("(x > 0) and (y = 1)", ["x > 0", "y = 1"]),
        ("(x > 0) AND ((y = 1) and (z))", ["x > 0", "y = 1", "z"]),
        ("(x > 0) or (y = 1)", []),
        ("(x > 0) and ((y = 1) or (z))", ["x > 0"]),  # the "or" part guarantees nothing
        ('(name = "a and b") and (x > 1)', ['name = "a and b"', "x > 1"]),
        ("(band > 1) and (ore > 2)", ["band > 1", "ore > 2"]),
    ],
)
def test_conjuncts(cond, parts):
    assert conjuncts(cond) == parts


@pytest.mark.parametrize(
    ("conj", "bound"),
    [
        ("x > 0", 1),
        ("x >= 0", 0),
        ("x>=1", 1),
        ("X = 3", 3),
        ("0 < x", 1),
        ("2 <= x", 2),
        ("(x > -1)", 0),
        ("x < 5", None),
        ("x != 0", None),
        ("y > 0", None),
        ("x > y", None),
        ("xy > 0", None),
    ],
)
def test_lower_bound(conj, bound):
    assert lower_bound(conj, "x") == bound


@pytest.mark.parametrize(
    ("cond", "parts"),
    [
        ("x <= 0", ["x <= 0"]),
        ("(x <= 0) or (y = 1)", ["x <= 0", "y = 1"]),
        ("((x < 1) OR (y)) or (z = 2)", ["x < 1", "y", "z = 2"]),
        ("(x <= 0) and (y = 1)", []),
        ("(x <= 0) or ((y = 1) and (z))", ["x <= 0"]),  # the "and" part rules out nothing
        ('(name = "a or b") or (x < 1)', ['name = "a or b"', "x < 1"]),
    ],
)
def test_disjuncts(cond, parts):
    assert disjuncts(cond) == parts


@pytest.mark.parametrize(
    ("conj", "bound"),
    [
        ("x <= 0", 1),
        ("x < 0", 0),
        ("x<1", 1),
        ("X != 3", 3),
        ("0 >= x", 1),
        ("2 > x", 2),
        ("(x <= -1)", 0),
        ("x > 5", None),
        ("x = 0", None),
        ("y <= 0", None),
        ("x <= y", None),
    ],
)
def test_lower_bound_when_false(conj, bound):
    assert lower_bound(conj, "x", holds=False) == bound


GUARDS = """\
*create x 5
*create y 0
*if x > 0
\t*set x -1
*if (x >= 0)
\t*set x -1
*if (y = 1) and (x > 2)
\t*set x -2
*if (x > 0) or (y > 0)
\t*set x -1
*if x > 0
\t*set y 1
*else
\t*set x -1
*if x > 3
\t*if y = 0
\t\t*set x -1
\t*else
\t\t*set x -3
*if x >= 1
\t*set x +2
*if y > 0
\t*set x -1
*choice
\t*selectable_if (x >= 2) #Spend.
\t\t*set x -2
\t*disable_reuse *if (x > 0) #Spend one.
\t\t*set x -1
\t#Free.
\t\t*set x -1
*set x -1
"""


def test_guards():
    assert guards(GUARDS) == [
        (4, -1, 0),  # > 0
        (6, -1, -1),  # >= 0
        (8, -2, 1),  # and-part x > 2
        (10, -1, None),  # or
        (14, -1, None),  # *else of a condition on x
        (17, -1, 3),  # outer *if x > 3
        (19, -3, 1),  # outer guard still holds in the inner *else
        (21, 2, None),  # increases have no guard
        (23, -1, None),  # condition on another stat
        (26, -2, 0),  # *selectable_if option
        (28, -1, 0),  # *disable_reuse *if option
        (30, -1, None),  # plain option
        (31, -1, None),  # no condition
    ]


SHARED_GUARDS = """\
*create x 5
*create y 0
*if x > 0
\t*set x -1
\t*set x +3
\t*set x -2
*if x > 1
\t*if y = 1
\t\t*set x -1
\t*set x -1
*if x > 2
\t*choice
\t\t#One.
\t\t\t*set x -1
\t\t#Two.
\t\t\t*set x -2
\t*if y = 0
\t\t*set x -1
\t*elseif y = 1
\t\t*set x -2
\t*else
\t\t*set x -3
\t*set x -1
*if x > 0
\t*set x 1
\t*set x -1
*if x > 0
\t*rand x 0 3
\t*set x -1
"""


def test_subtracts_under_one_guard_share_its_floor():
    # T52: a guard is checked once, so every subtract that can run after it on one pass
    # through its block counts against its floor; increases are left out.
    assert guards(SHARED_GUARDS) == [
        (4, -1, 0),
        (5, 3, None),
        (6, -2, -2),  # 1 - (1 + 2)
        (9, -1, 1),  # inside an *if with no bound on x
        (10, -1, 0),  # after that *if, which can run first
        (14, -1, 2),
        (16, -2, 1),  # another option of the same *choice does not run first
        (18, -1, 0),  # after the *choice: at most its larger option, 2
        (20, -2, -1),  # the earlier *if branch of the same chain does not run first
        (22, -3, -2),
        (23, -1, -3),  # 3 - (2 + 3 + 1): the *choice, the chain's largest branch, itself
        (25, 1, None),
        (26, -1, None),  # a literal *set after the guard: its floor no longer holds
        (28, None, None),
        (29, -1, None),  # likewise *rand
    ]


ELSE_GUARDS = """\
*create x 5
*create y 0
*if x <= 0
\t*set y 1
*else
\t*set x -1
*if x < 1
\t*set y 1
*elseif y = 1
\t*set x -1
*elseif x != 4
\t*set y 1
*else
\t*set x -2
*if (x <= 2) or (y = 1)
\t*set y 1
*else
\t*set x -1
*if (x <= 2) and (y = 1)
\t*set y 1
*else
\t*set x -1
*if 3 >= x
\t*set y 1
*elseif x > 5
\t*set x -1
*if x <= 0
\t*set y 1
*if y = 1
\t*set y 2
*else
\t*set x -1
*choice
\t*if x <= 0
\t\t#Rest.
\t\t\t*finish
\t*else
\t\t#Spend.
\t\t\t*set x -1
"""


def test_guards_from_earlier_branches_of_a_chain():
    # T53: in an *elseif or *else, the earlier conditions of the chain are false
    assert guards(ELSE_GUARDS) == [
        (6, -1, 0),  # x <= 0 is false
        (10, -1, 0),  # x < 1 is false
        (14, -2, 2),  # x < 1 and x != 4 are false, so x = 4
        (18, -1, 2),  # both "or" parts are false
        (22, -1, None),  # a false "and" rules out nothing
        (26, -1, 5),  # its own x > 5 beats the false 3 >= x
        (32, -1, None),  # an *if before the chain is not part of it
        (39, -1, 0),  # options inside an *else of a *choice
    ]


def test_guards_in_malformed_chains_follow_the_flow_graph():
    # *if chains are grouped as flow.py groups them: a chain needs an *if head and ends
    # at its *else, so a second *else and a stray *elseif have no earlier branches
    text = (
        "*create x 5\n*create y 0\n"
        "*if x <= 0\n\t*set y 1\n*else\n\t*set x -1\n*else\n\t*set x -1\n"
        "*elseif x <= 0\n\t*set x -1\n"
    )
    assert guards(text) == [(6, -1, 0), (8, -1, None), (10, -1, None)]
    # inside a guard, the second *else is a statement of its own, so its -1 adds on
    inner = (
        "*create x 5\n*create y 0\n*if x > 0\n"
        "\t*if y\n\t\t*set x -1\n\t*else\n\t\t*set x -1\n\t*else\n\t\t*set x -1\n"
        "\t*set x -1\n"
    )
    assert guards(inner)[-1] == (10, -1, -2)  # 1 - (1 + 1 + 1)


def test_large_guarded_block_is_fast():
    # each statement's drop is worked out once, not again for every later subtract
    body = "*if x > 0\n" + "\t*set x -1\n\t*if y\n\t\t*set y 0\n" * 1000
    began = time.perf_counter()
    floors = [guard for _, _, guard in guards("*create x 5\n*create y 0\n" + body)]
    assert time.perf_counter() - began < 1
    assert floors[0] == 0 and floors[-1] == 1 - 1000


# --- subroutines -------------------------------------------------------------


def test_gosub_label_sections():
    g = game(
        "*create x 0\n*gosub add\n*gosub add\n*gosub add\n*gosub nothing\n*goto skip\n"
        "*label add\n*set x +1\n*return\n"
        "*label nothing\n*set x +5\n*goto skip\n"
        "*label skip\n*set x +10\n"
    )
    assert [(op.amount, op.calls, op.subroutine) for op in g.ops] == [
        (1, 3, "startup/add"),
        (5, 1, None),  # the section has no *return, so it is not a subroutine
        (10, 1, None),
    ]


def test_gosub_scene_and_label_calls_multiply():
    g = game(
        "*scene_list\n\tstartup\n\tch1\n*create x 0\n",
        ch1="*gosub_scene sub\n*gosub_scene sub\n",
        sub="*set x +1\n*gosub inner\n*gosub inner\n*return\n*label inner\n*set x +2\n*return\n",
    )
    assert [(op.amount, op.calls, op.subroutine) for op in g.ops] == [
        (1, 2, "sub"),
        (2, 4, "sub/inner"),
    ]


# --- stats screen ------------------------------------------------------------


def chart(stats: str, startup="*create a 0\n*create b 0\n*create c 0\n*create d 0\n"):
    return game(startup, choicescript_stats=stats)


def test_chart_percent_and_text_rows():
    g = chart(
        "*stat_chart\n"
        "\tpercent A\n"
        "\ttext b [b]Bee[/B] [i]count[/i]\n"
        "\t\tA definition, not the label.\n"
        "\tpercent\tc\n"
        "\tpercent (d) Dee Value\n"
    )
    assert [(r.stat, r.bar, r.label, r.opposed_label, r.line) for r in g.chart] == [
        ("a", "percent", "A", None, 2),
        ("b", "text", "Bee count", None, 3),
        ("c", "percent", "c", None, 5),
        ("d", "percent", "Dee Value", None, 6),
    ]


def test_chart_opposed_pairs():
    g = chart(
        "*stat_chart\n"
        "  opposed_pair a\n"
        "    Left\n"
        "  opposed_pair b\n"
        "    Bold\n"
        "    Shy\n"
        "  opposed_pair c\n"
        "    Calm\n"
        "      Keeps cool.\n"
        "    Wild\n"
        "      Loses it.\n"
        "  opposed_pair D \n"
        "    Day\n"
        "    Night\n"
    )
    assert [(r.stat, r.label, r.opposed_label) for r in g.chart] == [
        ("a", "a", "Left"),
        ("b", "Bold", "Shy"),
        ("c", "Calm", "Wild"),
        ("d", "Day", "Night"),
    ]
    assert g.notes == ()


def test_chart_conditions_expressions_and_order():
    g = chart(
        "*if c > 1\n"
        "\t*stat_chart\n"
        "\t\ttext a A\n"
        '*if (name = "b") and (d)\n'
        "\tText.\n"
        "*stat_chart\n"
        "\tpercent (a + b) Total\n"
        "\tpercent c C\n"
        "\tpercent a Again\n",
        startup='*create a 0\n*create b 0\n*create c 0\n*create d 0\n*create name "x"\n',
    )
    assert [(r.stat, r.bar, r.label, r.conditional, r.line) for r in g.chart] == [
        ("a", "text", "A", True, 3),
        ("name", "condition", None, True, 4),
        ("d", "condition", None, True, 4),
        ("b", "expression", None, False, 7),
        ("c", "percent", "C", False, 8),
    ]


def test_chart_rows_for_undeclared_variables_are_dropped():
    g = chart("*stat_chart\n\tpercent choice_purchased_cheats\n\ttext a\n")
    assert [r.stat for r in g.chart] == ["a"]


def test_bad_chart_rows_are_noted():
    g = chart("*stat_chart\n*stat_chart\n\tbar a\n\topposed_pair b\n\t\t\tdeep\n\ttext c\n")
    assert [str(n) for n in g.notes] == [
        "choicescript_stats:1: *stat_chart has no rows",
        "choicescript_stats:3: *stat_chart row is not percent, text or pair",
    ]
    assert [(r.stat, r.label, r.opposed_label) for r in g.chart] == [
        ("b", "b", "deep"),
        ("c", "c", None),
    ]


# --- the fixture game --------------------------------------------------------


def test_fixture_game():
    before = tree_snapshot(SCENES)
    g = parse_game(load_scenes(SCENES).scenes)
    assert tree_snapshot(SCENES) == before

    assert g.played == ("startup", "1-intro", "2-test", "3-end", "bonus")
    assert g.unplayed == ("choicescript_stats", "screenshots", "stats_more")
    assert len(g.declared) == 17
    assert [(s.stat, s.scene) for s in g.shadows] == [("gold", "1-intro")]
    assert [(op.scene, op.line, op.amount, op.guard) for op in ops_of(g, "trust")] == [
        ("startup", 40, 2, None),
        ("startup", 43, 3, None),
        ("startup", 46, -1, None),
        ("startup", 50, 4, None),
        ("1-intro", 9, 1, None),
        ("1-intro", 13, -1, 0),
        ("1-intro", 21, -2, -1),
        ("2-test", 9, None, None),
    ]
    assert [(op.kind, op.calls, op.subroutine) for op in ops_of(g, "bonus_points")] == [
        (ADD, 2, "bonus"),
        (ADD, 2, "bonus"),
    ]
    assert [(op.kind, op.amount) for op in ops_of(g, "mood")] == [(FAIRMATH, 5), (FAIRMATH, None)]
    assert {op.kind for op in ops_of(g, "forceful")} == {FAIRMATH}  # cheats are not played
    assert g.chart[0] == ChartRow(
        "chapter", "text", "Chapter", None, False, "choicescript_stats", 3
    )
    assert [r.stat for r in g.chart] == [
        "chapter",
        "forceful",
        "devious",
        "mystical",
        "mood",
        "health",
        "otavia",
        "name",
        "met_otavia",
        "trust",
        "favor",
        "rival",
        "gold",
        "legacy",
    ]
    assert [str(n) for n in g.notes] == [
        "2-test:15: *goto_scene with a computed target",
        "3-end:2: scene 'missing_scene' not found",
        "2-test:11: *setref: any stat may change here",
        "2-test:12: *set with a computed target: any stat may change",
    ]
