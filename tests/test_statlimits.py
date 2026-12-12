from conftest import SCENES

from choicesaves.choicescript import parse_game
from choicesaves.gamefiles import load_scenes
from choicesaves.statlimits import (
    CONSTANT,
    COUNTER,
    FAIRMATH_KIND,
    UNKNOWN,
    next_scenes,
    suggest,
)


def limits(startup: str, chapter: str = "", **scenes: str):
    """Suggestions for a game: startup (with *create lines), then one played chapter."""
    head = "*scene_list\n\tstartup\n\tch1\n"
    return suggest(parse_game({"startup": head + startup, "ch1": chapter, **scenes}))


def summary(s):
    return (s.kind, s.min, s.max, s.codes)


def test_fixture_game():
    result = suggest(parse_game(load_scenes(SCENES).scenes))
    assert {name: summary(s) for name, s in result.items()} == {
        "chapter": (COUNTER, 0, 3, ()),
        "forceful": (FAIRMATH_KIND, 0, 100, ()),  # the cheats page is not played
        "devious": (FAIRMATH_KIND, 0, 100, ()),
        "mystical": (FAIRMATH_KIND, 0, 100, ()),
        "health": (FAIRMATH_KIND, 0, 100, ("mixed",)),
        "otavia": (FAIRMATH_KIND, 0, 100, ()),
        # startup best path 5, then 6 in 1-intro, then *input_number 0 to 10; guards give -1
        "trust": (COUNTER, -1, 10, ()),
        # 2, then -1 (guarded) and -1 (unguarded) on one path, then *rand 1 to 6
        "rival": (COUNTER, 0, 6, ()),
        # 2-test has a computed amount, so it is summed; its step is not an increase
        "favor": (COUNTER, -1, 5, ("amount",)),
        "gold": (UNKNOWN, 10, 10, ("other", "shadow")),
        "mood": (FAIRMATH_KIND, 0, 100, ("amount",)),
        "legacy": (UNKNOWN, 0, 0, ("type",)),
        "level": (UNKNOWN, 1, 1, ("expr",)),
        "bonus_points": (COUNTER, 0, 4, ("subroutine",)),
    }
    assert "seen_intro" not in result and "name" not in result  # not numeric
    assert result["trust"].basis == (
        "max 10 = start 0, startup +5, 1-intro +1, 2-test +4; min -1 = start 0, 1-intro -1"
    )
    assert result["favor"].basis == "max 5 = start 0, 1-intro +5; min -1 = start 0, 1-intro -1"


# --- fairmath -----------------------------------------------------------------


def test_fairmath():
    s = limits("*create x 20\n", "*set x %+10\n*set x %-30\n*set x 50\n")["x"]
    assert summary(s) == (FAIRMATH_KIND, 0, 100, ())
    assert s.basis == "fairmath"


def test_fairmath_mixed_with_plain_steps_or_outside_values():
    assert limits("*create x 20\n", "*set x %+10\n*set x +5\n")["x"].codes == ("mixed",)
    assert limits("*create x 20\n", "*set x %+10\n*set x 150\n")["x"].codes == ("mixed",)
    assert limits("*create x 20\n", "*set x %+10\n*rand x 0 200\n")["x"].codes == ("mixed",)
    s = limits("*create x 120\n", "*set x %-10\n")["x"]
    assert s.codes == ("mixed",)
    assert s.reasons[0].text == "start value 120 is outside 0 to 100"


def test_fairmath_reason_texts():
    s = limits("*create x 20\n", "*set x %+10\n*set x +5\n")["x"]
    assert s.reasons[0].text == (
        'fairmath plus 1 plain step or set ("*set x +5" at ch1:2); 0 to 100 assumed'
    )
    s = limits("*create x 0\n", "*set x %+10\n*set x (100 - y)\n*create y 0\n")["x"]
    assert s.codes == ("expr",)
    assert s.reasons[0].text == 'set from an expression 1 time (first at ch1:2: "*set x (100 - y)")'


# --- counters -------------------------------------------------------------------


def test_exclusive_options_in_chapters_are_not_summed():
    s = limits("*create x 2\n", "*choice\n\t#A\n\t\t*set x +1\n\t#B\n\t\t*set x +3\n")["x"]
    assert summary(s) == (COUNTER, 2, 5, ())
    assert s.basis == "max 5 = start 2, ch1 +3; min 2 = start 2"


def test_scenes_are_walked_in_order():
    one_of = "*choice\n\t#A\n\t\t*set x +1\n\t#B\n\t\t*set x +1\n\t#C\n\t\t*set x +1\n"
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 0\n*finish\n",
            "ch1": one_of,
            "ch2": "*if x >= 1\n\t*set x +2\n" + one_of,
        }
    )
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 0, 4, ())
    assert s.basis == "max 4 = start 0, ch1 +1, ch2 +3; min 0 = start 0"


def test_a_value_reached_inside_a_scene_counts():
    s = limits("*create x 0\n", "*set x +5\n*set x -5\n*set x -3\n*set x +3\n")["x"]
    assert summary(s) == (COUNTER, -3, 5, ())


def test_peak_inside_a_subroutine_counts():
    chapter = "*gosub up\n*finish\n*label up\n*set x +4\n*set x -4\n*return\n"
    assert summary(limits("*create x 0\n", chapter)["x"]) == (COUNTER, 0, 4, ())


def test_a_jump_back_to_an_earlier_scene_sums_later_scenes():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 0\n*finish\n",
            "ch1": "*choice\n\t#A\n\t\t*set x +1\n\t#B\n\t\t*set x +2\n",
            "ch2": "*goto_scene ch1\n",
        }
    )
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 0, 3, ("loop",))
    assert s.reasons[0].text == (
        "ch1 (loop at ch2:1 goes back to ch1): its changes are summed instead"
    )


# --- scene order (T45) ----------------------------------------------------------


def order(scene_list: str, **scenes: str) -> dict[str, tuple[str, ...]]:
    """next_scenes for a game with this *scene_list, whose startup only finishes."""
    names = "".join(f"\t{name}\n" for name in scene_list.split())
    return next_scenes(parse_game({"startup": f"*scene_list\n{names}*finish\n", **scenes}))


def test_alternative_scenes_lead_to_the_scene_after_both():
    # the example in docs/planning/stat-tool.md (Scene order)
    assert order(
        "startup ch1 a b ch2",
        ch1="*choice\n\t#A\n\t\t*goto_scene a\n\t#B\n\t\t*goto_scene b\n",
        a="*goto_scene ch2\n",
        b="*finish\n",
        ch2="*finish\n",
    ) == {"startup": ("ch1",), "ch1": ("a", "b"), "a": ("ch2",), "b": ("ch2",), "ch2": ()}


def test_goto_random_scene_leads_to_each_listed_scene():
    result = order(
        "startup ch1 a b ch2",
        ch1="*goto_random_scene\n\ta\n\t*allow_reuse b\n",
        a="*goto_scene ch2\n",
        b="*goto_scene ch2\n",
        ch2="",
    )
    assert result["ch1"] == ("a", "b")


def test_running_past_the_last_line_is_a_finish():
    result = order(
        "startup ch1 ch2 ch3 ch4 last",
        ch1="Text only.\n",
        ch2="*if done\n\t*goto_scene ch4\n",  # falls past the end when done is false
        ch3="*if done\n\t*goto_scene last\n*else\n\t*ending\n",
        ch4="",
        last="",
    )
    assert result == {
        "startup": ("ch1",),
        "ch1": ("ch2",),
        "ch2": ("ch3", "ch4"),
        "ch3": ("last",),  # *ending goes nowhere
        "ch4": ("last",),
        "last": (),
    }


def test_finish_outside_the_scene_list_ends_the_game():
    result = order(
        "startup ch1 ch2",
        ch1="*choice\n\t#Side\n\t\t*goto_scene side\n\t#On\n\t\t*finish\n",
        side="*finish\n",
        ch2="",
    )
    assert result == {"startup": ("ch1",), "ch1": ("ch2", "side"), "ch2": (), "side": ()}


def test_gosub_scene_does_not_lead_to_its_scene():
    result = order(
        "startup ch1 ch2 ch3",
        ch1="*gosub_scene ch3 here\n*finish\n",
        ch2="",
        ch3="*label here\n*return\n",
    )
    assert result["ch1"] == ("ch2",)


def test_a_scene_no_path_reaches_follows_the_scene_before_it():
    # a and b lead only to each other, and ch1 jumps past both
    result = order(
        "startup ch1 a b ch2",
        ch1="*goto_scene ch2\n",
        a="*goto_scene b\n",
        b="*goto_scene a\n",
        ch2="",
    )
    assert result["ch1"] == ("ch2", "a")
    assert result["a"] == ("b",)
    # a computed jump has no known target, so ch2 follows ch1 as before T45
    assert order("startup ch1 ch2", ch1="*goto_scene {next}\n", ch2="")["ch1"] == ("ch2",)


def alternatives(a: str, b: str, ch2: str = "*finish\n", **scenes: str):
    """The example game in docs/planning/stat-tool.md (Scene order): x starts at 10,
    ch1 goes to a or b, and both go on to ch2."""
    return parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\ta\n\tb\n\tch2\n*create x 10\n*finish\n",
            "ch1": "*choice\n\t#A\n\t\t*goto_scene a\n\t#B\n\t\t*goto_scene b\n",
            "a": f"*set x {a}\n*goto_scene ch2\n",
            "b": f"*set x {b}\n*finish\n",
            "ch2": ch2,
            **scenes,
        }
    )


def test_alternative_scenes_start_from_the_scene_before_them():
    s = suggest(alternatives("+40", "-4"))["x"]
    assert summary(s) == (COUNTER, 6, 50, ())
    assert s.basis == "max 50 = start 10, a +40; min 6 = start 10, b -4"
    s = suggest(alternatives("-40", "+4"))["x"]
    assert summary(s) == (COUNTER, -30, 14, ())
    assert s.basis == "max 14 = start 10, b +4; min -30 = start 10, a -40"


def test_a_scene_after_alternatives_starts_from_the_widest_of_them():
    # ch2 enters at 50 from a and at 6 from b
    s = suggest(alternatives("+40", "-4", ch2="*set x +1\n*set x -2\n"))["x"]
    assert summary(s) == (COUNTER, 5, 51, ())
    assert s.basis == "max 51 = start 10, a +40, ch2 +1; min 5 = start 10, b -4, ch2 -1"


def test_gosub_scene_sums_start_from_the_widest_end():
    game = alternatives("+40", "-4", ch2="*gosub_scene extra\n*finish\n", extra="*set x +5\n")
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 6, 55, ("subroutine",))
    assert s.basis == "max 55 = start 10, a +40, extra +5 (summed); min 6 = start 10, b -4"


def test_import_walks_the_scene_order():
    s = suggest(alternatives("+40", "-4"), {"x": (0, 20)}, "book1")["x"]
    assert summary(s) == (COUNTER, -4, 60, ())
    assert s.basis == (
        "max 50 = start 10, a +40; min 6 = start 10, b -4; "
        "with an import from book1: max 60 = imported 20, a +40; min -4 = imported 0, b -4"
    )


def test_guarded_decreases():
    chapter = "*set x +4\n*if x > 0\n\t*set x -1\n*if (x >= 0)\n\t*set x -1\n"
    s = limits("*create x 0\n", chapter)["x"]
    assert summary(s) == (COUNTER, 0, 4, ())  # the decreases come after +4
    assert s.basis == "max 4 = start 0, ch1 +4; min 0 = start 0"
    below = limits("*create x 0\n", "*if (x >= 0)\n\t*set x -1\n")["x"]
    assert summary(below) == (COUNTER, -1, 0, ())
    only_above_zero = limits("*create x 0\n", "*set x +2\n*if x > 0\n\t*set x -1\n")["x"]
    assert summary(only_above_zero) == (COUNTER, 0, 2, ())


def test_two_subtracts_under_one_guard():
    # T52: before, each subtract got the floor 0 on its own and the min was 0
    chapter = "*if x > 0\n\t*set x -1\n\t*set x -1\n"
    s = limits("*create x 1\n", chapter)["x"]
    assert summary(s) == (COUNTER, -1, 1, ())
    summed = limits("*create x 1\n", chapter + "*goto {where}\n")["x"]
    assert summary(summed) == (COUNTER, -1, 1, ("flow",))


def test_decrease_in_the_else_of_a_guard_is_guarded():
    # T53: before, the *else decrease was unguarded, so the summed min was 2 - 3 = -1
    chapter = (
        "*if x > 0\n\t*set x -1\n*if x > 0\n\t*set x -1\n"
        "*if x <= 0\n\t*set y 1\n*else\n\t*set x -1\n*goto {where}\n"
    )
    s = limits("*create x 2\n*create y 0\n", chapter)["x"]
    assert summary(s) == (COUNTER, 0, 2, ("flow",))


def test_guard_inside_a_subroutine():
    # T54: before, each call subtracted 1 whatever x was, and the min was -1
    chapter = "*gosub dec\n*gosub dec\n*finish\n*label dec\n*if x > 0\n\t*set x -1\n*return\n"
    s = limits("*create x 1\n", chapter)["x"]
    assert summary(s) == (COUNTER, 0, 1, ())


def test_unguarded_decreases_follow_the_path():
    chapter = "*set x +2\n*if x > 0\n\t*set x -1\n*if y\n\t*set x -2\n"
    s = limits("*create x 3\n*create y 0\n", chapter)["x"]
    assert summary(s) == (COUNTER, 2, 5, ())
    assert s.basis == "max 5 = start 3, ch1 +2; min 2 = start 3, ch1 -1"


def test_unguarded_decreases_in_a_summed_scene_subtract_everything():
    chapter = "*set x +2\n*if x > 0\n\t*set x -1\n*if y\n\t*set x -2\n*goto {where}\n"
    s = limits("*create x 3\n*create y 0\n", chapter)["x"]
    assert summary(s) == (COUNTER, 0, 5, ("flow", "unguarded"))
    assert s.basis == "max 5 = start 3, ch1 +2 (summed); min 0 = start 3, ch1 -3 (summed)"
    assert s.reasons[1].text == (
        '1 decrease with no "x > n" guard in a summed scene (first at ch1:5); '
        "the min subtracts all of that scene's decreases"
    )


def test_literal_sets_and_ranges():
    s = limits("*create x 1\n", "*set x 10\n*set x +1\n*set x 0\n")["x"]
    assert summary(s) == (COUNTER, 0, 11, ())
    assert s.basis == "max 11 = start 1, ch1 +10; min 0 = start 1, ch1 -1"
    s = limits("*create x 5\n", "*input_number x 1 20\n")["x"]
    assert summary(s) == (COUNTER, 1, 20, ())  # literal bounds are exact


def test_fairmath_in_a_subroutine_is_not_marked():
    s = limits("*create x 0\n", "*gosub f\n*gosub f\n*finish\n*label f\n*set x %+5\n*return\n")
    assert summary(s["x"]) == (FAIRMATH_KIND, 0, 100, ())


def test_subroutines_count_per_call_site():
    chapter = "*gosub add\n*gosub add\n*gosub_scene sub\n*finish\n*label add\n*set x +2\n*return\n"
    s = limits("*create x 0\n", chapter, sub="*set x +1\n*return\n")
    assert summary(s["x"]) == (COUNTER, 0, 5, ("subroutine",))


def test_start_comes_from_the_best_path_through_startup():
    startup = (
        "*create x 0\n*choice\n\t#Full recap\n\t\t*set x +3\n\t\t*finish\n"
        "\t#Short recap\n\t\t*set x +5\n\t\t*finish\n\t#Premade\n\t\t*set x -1\n\t\t*finish\n"
    )
    s = limits(startup, "*set x +2\n")["x"]
    assert summary(s) == (COUNTER, -1, 7, ())
    assert s.basis == "max 7 = start 0, startup +5, ch1 +2; min -1 = start 0, startup -1"


def test_startup_loop_falls_back_to_the_sum():
    startup = (
        "*create x 0\n*label menu\n*set x +1\n*choice\n\t#Again\n\t\t*goto menu\n"
        "\t#Go\n\t\t*finish\n"
    )
    s = limits(startup, "*set x +2\n")["x"]
    # high is unbounded on the path, so startup's +1 is summed; low keeps the path value
    assert summary(s) == (COUNTER, 0, 3, ("loop",))
    assert s.reasons[0].text == "startup (loop at startup:6): its changes are summed instead"
    assert s.basis == "max 3 = start 0, startup +1 (summed), ch1 +2; min 0 = start 0"


def test_startup_with_unclear_flow_falls_back_to_the_sum():
    s = limits("*create x 0\n*set x +1\n*goto {where}\n", "*set x +2\n")["x"]
    assert summary(s) == (COUNTER, 0, 3, ("flow",))


def test_startup_expression_is_one_reason():
    s = limits("*create x 0\n*create y 0\n*set x +1\n*set x (y)\n", "*set x +2\n")["x"]
    assert summary(s) == (COUNTER, 0, 3, ("expr",))


# --- constant and unknown ----------------------------------------------------------


def test_constant_stats():
    s = limits("*create x 7\n", "", screenshots="*set x 99\n")["x"]
    assert summary(s) == (CONSTANT, 7, 7, ())
    assert s.basis == "not changed by this game's scenes (may come from an imported save)"


def test_unknown_stats():
    assert summary(limits("*create x 7\n*create y 0\n", "*set x (y)\n")["x"]) == (
        UNKNOWN,
        7,
        7,
        ("expr",),
    )
    assert summary(limits("*create x 7\n", '*set x "high"\n')["x"]) == (UNKNOWN, 7, 7, ("type",))


def test_float_values_stay_numbers():
    s = limits("*create x 0.5\n", "*set x +1.5\n")["x"]
    assert (s.min, s.max) == (0.5, 2)


def test_compare_config_directly():
    from choicesaves.config import StatSpec
    from choicesaves.statlimits import Finding, compare_config

    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n*create x 0\n*create y 0\n",
            "ch1": "*set x +2\n",
        }
    )
    s = suggest(game)
    matching = [StatSpec("x", 0, 2), StatSpec("y", 0, 0)]
    assert compare_config(matching, game.declared, s, {"state": {"x": 1, "y": "0"}}) == []
    assert compare_config(matching, game.declared, s, {"state": {"x": "abc", "y": 0}}) == [
        Finding("x", "save", 'state value "abc" is not a number')
    ]


def test_gosub_scene_into_a_walked_scene_is_summed_per_call():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 0\n*finish\n",
            "ch1": "*finish\n*label commit\n*set x 2\n*set x +1\n*return\n",
            "ch2": "*gosub_scene ch1 commit\n*gosub_scene ch1 commit\n",
        }
    )
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 0, 4, ("subroutine",))
    assert s.basis == "max 4 = start 0, ch1 commit +4 (summed); min 0 = start 0"
    assert s.reasons[0].text == (
        "*gosub_scene ch1 commit is called from 2 places; its changes are summed once per call"
    )


def test_labelled_goto_scene_enters_the_walk_at_the_label():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 10\n*finish\n",
            "ch1": "*choice\n\t#A\n\t\t*goto_scene ch2\n\t#B\n\t\t*redirect_scene ch2 alt\n",
            "ch2": "*set x -5\n*finish\n*label alt\n*set x +50\n*finish\n",
        }
    )
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 5, 60, ())
    assert s.basis == "max 60 = start 10, ch2 +50; min 5 = start 10, ch2 -5"


def test_goto_scene_to_a_missing_label_sums_the_scene():
    s = limits("*create x 0\n", "*goto_scene ch2 nowhere\n", ch2="*set x +3\n")
    # ch2 is played but not in *scene_list, so limits() walks it after ch1
    assert summary(s["x"]) == (COUNTER, 0, 3, ("flow",))


def test_goto_random_scene_back_to_an_earlier_scene_is_a_loop():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 0\n*finish\n",
            "ch1": "*choice\n\t#A\n\t\t*set x +1\n\t#B\n\t\t*set x +2\n",
            "ch2": "*goto_random_scene\n\tch1\n",
        }
    )
    assert summary(suggest(game)["x"]) == (COUNTER, 0, 3, ("loop",))


def test_labelled_gosub_scene_sums_are_marked_unguarded():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n\tch2\n*create x 10\n*finish\n",
            "ch1": "*gosub_scene ch2 sub\n*gosub_scene ch2 sub\n*finish\n",
            "ch2": "*set x -1\n*finish\n*label sub\n*set x -3\n*return\n",
        }
    )
    s = suggest(game)["x"]
    assert summary(s) == (COUNTER, 3, 10, ("subroutine", "unguarded"))
    unguarded = [r.text for r in s.reasons if r.code == "unguarded"]
    assert unguarded == [
        '1 decrease with no "x > n" guard in a summed scene (first at ch2:4); '
        "the min subtracts all of that scene's decreases"
    ]


# --- imported saves (T40) ----------------------------------------------------------


def import_game():
    return parse_game(
        {
            "startup": (
                "*scene_list\n\tstartup\n\tch1\n*create x 0\n*create kept 0\n*create fair 50\n"
                "*choice\n\t#Recap\n\t\t*set x +10\n\t\t*finish\n\t#Import\n\t\t*finish\n"
            ),
            "ch1": "*set x +2\n*set fair %+10\n",
        }
    )


def test_import_is_walked_through_the_chapters_without_startup():
    s = suggest(import_game(), {"x": (1, 20)}, "book1")["x"]
    # without import: 10 after the recap + 2; with import: 20 + 2, startup's +10 left out
    assert summary(s) == (COUNTER, 0, 22, ())
    assert s.basis == (
        "max 12 = start 0, startup +10, ch1 +2; min 0 = start 0; "
        "with an import from book1: max 22 = imported 20, ch1 +2; min 1 = imported 1"
    )


def test_import_of_a_stat_this_game_does_not_change():
    s = suggest(import_game(), {"kept": (0, 9)}, "book1")["kept"]
    assert (s.kind, s.min, s.max) == ("imported", 0, 9)
    assert s.basis == "not changed by this game's scenes; imported from book1: 0 to 9"
    same = suggest(import_game(), {"kept": (0, 0)}, "book1")["kept"]
    assert same.kind == CONSTANT


def test_import_leaves_fairmath_and_unknown_stats_alone():
    result = suggest(import_game(), {"fair": (0, 100), "nosuch": (0, 5)}, "book1")
    assert summary(result["fair"]) == (FAIRMATH_KIND, 0, 100, ())
    assert "nosuch" not in result
