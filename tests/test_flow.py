import time

from conftest import SCENES

from choicesaves.choicescript import parse_game, parse_lines
from choicesaves.flow import EXPR, FAIR, FLOW, LOOP, PathRange, can_finish, start_ranges
from choicesaves.gamefiles import load_scenes


def ranges(body: str, creates: str = "*create x 0\n*create y 0\n") -> dict[str, PathRange]:
    return start_ranges(parse_game({"startup": creates + body}))


def x_range(body: str, start: int = 0) -> tuple:
    r = ranges(body, f"*create x {start}\n")["x"]
    return (r.high, r.low, r.code)


def test_fixture_recap_paths_give_the_best_path_not_the_sum():
    game = parse_game(load_scenes(SCENES).scenes)
    result = start_ranges(game)
    # full recap: +2 then +3 or -1; short recap: +4; import: no change (*restore_game ends)
    assert result["trust"] == PathRange(5, 0)
    increases = [op.amount for op in game.ops if op.scene == "startup" and op.stat == "trust"]
    assert sum(d for d in increases if d > 0) == 9
    assert result["otavia"] == PathRange(None, None, FAIR, "startup:54")
    assert set(result) == {"trust", "otavia"}


def test_sequence():
    assert x_range("*set x +1\n*set x +2\n*set x -1\n", start=5) == (7, 7, None)


def test_choice_options_are_alternatives():
    body = "*choice\n\t#A\n\t\t*set x +3\n\t\t*finish\n\t#B\n\t\t*set x -2\n\t\t*finish\n"
    assert x_range(body) == (3, -2, None)


def test_option_bodies_continue_after_the_choice():
    body = (
        "*fake_choice\n\t#A\n\t\t*set x +3\n\t#B\n\t#C\n\t\t*set x -1\n"
        "*choice\n\t#D\n\t\t*set x +1\n\t#E\n\t\tText.\n"
        "*set x +10\n"
    )
    assert x_range(body) == (14, 9, None)


def test_wrapped_and_nested_options():
    body = (
        "*choice\n"
        "\t*if (y > 1) #A\n\t\t*set x +1\n\t\t*finish\n"
        "\t*selectable_if (y > 1) #B\n\t\t*set x +2\n\t\t*finish\n"
        "\t*disable_reuse *if (y) #C\n\t\t*set x +3\n\t\t*finish\n"
        "\t*hide_reuse #D\n\t\t*set x +4\n\t\t*finish\n"
        "\t*if y = 2\n\t\t#E\n\t\t\t*set x +5\n\t\t\t*finish\n"
        "\t*else\n\t\t#F\n\t\t\t*set x -6\n\t\t\t*finish\n"
    )
    assert x_range(body) == (5, -6, None)


def test_if_chains():
    with_else = "*if y\n\t*set x +1\n*elseif y = 2\n\t*set x +2\n*else\n\t*set x -1\n*set x +10\n"
    assert x_range(with_else) == (12, 9, None)
    without_else = "*if y\n\t*set x +1\n*elseif y = 2\n\t*set x +2\n*set x +10\n"
    assert x_range(without_else) == (12, 10, None)
    two_ifs = "*if y\n\t*set x +1\n*if y\n\t*set x +1\n"
    assert x_range(two_ifs) == (2, 0, None)
    nested = "*if y\n\t*if y = 1\n\t\t*set x +5\n\t*set x +1\n*else\n\t*set x -3\n"
    assert x_range(nested) == (6, -3, None)


def test_gotos_and_labels():
    body = (
        "*choice\n\t#A\n\t\t*goto a\n\t#B\n\t\t*goto b\n"
        "*label a\n*set x +5\n*goto done\n"
        "*label b\n*set x +7\n*goto done\n"
        "*label done\n*set x +1\n"
    )
    assert x_range(body) == (8, 6, None)


def test_scene_ends_and_unreachable_lines():
    for end in ("*finish", "*goto_scene ch2", "*ending", "*restore_game", "*redirect_scene x"):
        assert x_range(f"*set x +1\n{end}\n*set x +100\n") == (1, 1, None)
    assert x_range("*goto skip\n*set x +100\n*label skip\n*set x +1\n") == (1, 1, None)


def test_gosub_scene_continues():
    assert x_range("*gosub_scene other\n*set x +1\n") == (1, 1, None)


def test_absolute_sets_and_ranges():
    body = "*if y\n\t*set x 10\n*set x +1\n"
    assert x_range(body, start=3) == (11, 4, None)
    assert x_range("*rand x 1 6\n*set x +1\n", start=50) == (7, 2, None)
    assert x_range("*input_number x 0 10\n") == (10, 0, None)


def test_gosub_subroutines():
    body = "*gosub add\n*gosub add\n*finish\n*label add\n*set x +2\n*return\n"
    assert x_range(body) == (4, 4, None)
    resets = "*gosub reset\n*set x +1\n*finish\n*label reset\n*if y\n\t*set x 10\n*return\n"
    assert x_range(resets, start=3) == (11, 4, None)
    nested = (
        "*gosub outer\n*finish\n"
        "*label outer\n*gosub inner\n*gosub inner\n*return\n"
        "*label inner\n*set x +3\n*return\n"
    )
    assert x_range(nested) == (6, 6, None)


def test_subroutine_that_can_end_the_scene():
    body = (
        "*gosub maybe_end\n*set x +1\n*finish\n"
        "*label maybe_end\n*set x +5\n*if y\n\t*finish\n*return\n"
    )
    assert x_range(body) == (6, 5, None)


def test_recursive_gosub_is_unclear():
    body = "*gosub a\n*finish\n*label a\n*set x +1\n*gosub a\n*return\n"
    assert ranges(body)["x"].code == FLOW


def test_recursive_gosub_with_a_guard_is_unclear():
    # the low pass runs each call from a new value, so recursion is caught by label
    body = "*gosub dec\n*finish\n*label dec\n*if x > 0\n\t*set x -1\n\t*gosub dec\n*return\n"
    r = ranges(body, "*create x 3\n")["x"]
    assert (r.code, r.detail) == (FLOW, "startup: recursive *gosub")


def test_loop_that_raises_a_stat_is_unbounded_high():
    body = "*label top\n*set x +1\n*choice\n\t#Again\n\t\t*goto top\n\t#Stop\n\t\t*finish\n"
    # Inside a loop, steps in the safe direction are left out: low is 0, not the true 1.
    assert ranges(body)["x"] == PathRange(None, 0, LOOP, "startup:4")


def test_loop_that_lowers_a_stat_is_unbounded_low():
    body = "*label top\n*set x -1\n*if y\n\t*goto top\n"
    assert ranges(body)["x"] == PathRange(0, None, LOOP, "startup:4")  # true high is -1


def test_loop_without_changes_is_fine():
    body = (
        "*label menu\n*choice\n\t#Help\n\t\t*goto menu\n\t#Import\n\t\t*restore_game cancel=menu\n"
        "\t\t*goto menu\n\t#Start\n\t\t*set x +2\n\t\t*finish\n"
    )
    assert x_range(body) == (2, 0, None)


def test_loop_with_a_reset_keeps_the_reset_value():
    body = "*label top\n*set x 4\n*set x -1\n*if y\n\t*goto top\n*set x +1\n"
    r = ranges(body)["x"]
    assert r.high == 5 and r.low is None and r.code == LOOP


def test_unclear_gotos():
    assert ranges("*set x +1\n*goto nowhere\n")["x"].code == FLOW
    assert ranges("*set x +1\n*goto {target}\n")["x"].code == FLOW
    assert ranges("*set x +1\n*gotoref target\n")["x"].code == FLOW
    assert ranges("*set x +1\n*gosub nowhere\n")["x"].code == FLOW


def test_expressions_and_fairmath():
    r = ranges("*set x +1\n*set x (y + 2)\n*set y %+10\n")
    assert r["x"] == PathRange(None, None, EXPR, "startup:4")
    assert r["y"] == PathRange(None, None, FAIR, "startup:5")


def test_unreachable_expression_is_ignored():
    assert x_range("*set x +1\n*finish\n*set x (y + 2)\n") == (1, 1, None)


def test_only_numeric_stats_changed_in_the_scene():
    r = start_ranges(
        parse_game({"startup": '*create x 0\n*create name "a"\n*create y 1\n*set name "b"\n'})
    )
    assert r == {}


def test_other_scenes():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n*create x 0\n*finish\n",
            "ch1": "*choice\n\t#A\n\t\t*set x +1\n\t#B\n\t\t*set x +2\n",
        }
    )
    assert start_ranges(game, "ch1")["x"] == PathRange(2, 1)


def test_long_scene_without_recursion_limits():
    steps = 3000
    body = "".join(f"*label l{i}\n*set x +1\n*goto l{i + 1}\n" for i in range(steps))
    body += f"*label l{steps}\n*finish\n"
    began = time.perf_counter()
    assert x_range(body) == (steps, steps, None)
    assert time.perf_counter() - began < 5


def test_elsif_is_a_branch():
    body = "*if y\n\t*set x +1\n*elsif y\n\t*set x +5\n*else\n\t*set x -1\n"
    assert x_range(body) == (5, -1, None)


def test_goto_random_scene_ends_the_scene():
    assert x_range("*goto_random_scene\n\tch1\n\tch2\n*set x +3\n") == (0, 0, None)


def test_labels_other_scenes_jump_to_are_entries():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n*create x 0\n*finish\n",
            "ch1": "*set x -5\n*label mid\n*set x +2\n*finish\n*label late\n*set x +9\n",
        }
    )
    assert start_ranges(game, "ch1")["x"] == PathRange(-3, -3)
    r = start_ranges(game, "ch1", labels=["Mid", "late", "mid"])["x"]
    assert (r.high, r.low, r.top, r.bottom, r.code) == (9, -3, 9, -5, None)
    missing = start_ranges(game, "ch1", labels=["nowhere"])["x"]
    detail = "ch1: no *label nowhere, which another scene jumps to"
    assert missing == PathRange(None, None, FLOW, detail)


# --- guard floors (T31) -----------------------------------------------------------


def test_guarded_decrease_stops_at_its_floor():
    assert x_range("*if x > 0\n\t*set x -1\n") == (0, 0, None)
    assert x_range("*if (x >= 0)\n\t*set x -1\n") == (0, -1, None)
    # the Book Two adamf shape: +1 steps that a path can skip, then a guarded -1
    body = "*if y\n\t*set x +1\n*if y\n\t*set x +1\n*if (x > 0)\n\t*set x -1\n"
    assert ranges(body)["x"] == PathRange(2, 0)


def test_unguarded_steps_before_and_after_a_guard():
    body = "*set x -1\n*if x > 0\n\t*set x -1\n*if x > 0\n\t*set x -1\n"
    assert x_range(body, start=2) == (1, 0, None)
    assert x_range("*if x > 0\n\t*set x -1\n*set x -1\n") == (-1, -1, None)


def test_two_subtracts_under_one_guard():
    # T52: the guard is checked once, so the second subtract goes one step below 0
    assert x_range("*if x > 0\n\t*set x -1\n\t*set x -1\n", start=1)[1] == -1
    # in a loop that checks the guard each time round, the floor counts both subtracts
    body = "*label top\n*if x > 0\n\t*set x -1\n\t*set x -1\n*if y\n\t*goto top\n"
    assert x_range(body, start=3) == (3, -1, None)


def test_guard_from_an_earlier_branch():
    # T53: the *else of *if x <= 0 runs only when x > 0, so its -1 stops at 0
    assert x_range("*if x <= 0\n\t*finish\n*else\n\t*set x -1\n") == (0, 0, None)


def test_guard_floor_below_a_literal_set():
    body = "*if y\n\t*set x 5\n*if x > 3\n\t*set x -2\n"
    assert x_range(body) == (5, 0, None)


def test_loop_with_only_guarded_decreases_is_bounded():
    body = "*label top\n*if x > 0\n\t*set x -1\n*if y\n\t*goto top\n"
    assert x_range(body, start=3) == (3, 0, None)


DEC = "*label dec\n*if x > 0\n\t*set x -1\n*return\n"


def test_guards_inside_subroutines():
    # T54: a subroutine runs from the stat's value at the call, so its guard counts
    assert x_range("*gosub dec\n*finish\n" + DEC) == (0, 0, None)
    assert x_range("*gosub dec\n*gosub dec\n*finish\n" + DEC, start=1) == (1, 0, None)
    # a subroutine that calls another passes on its own value at that call
    nested = "*gosub outer\n*finish\n*label outer\n*set x -1\n*gosub dec\n*return\n" + DEC
    assert x_range(nested, start=1) == (0, 0, None)


def test_guards_inside_a_subroutine_called_in_a_loop_are_ignored():
    # Known gap: a call inside a loop has no single value, so the subroutine's guard is
    # left out, its -1 repeats without limit, and the caller sums the scene instead
    body = "*label top\n*gosub dec\n*if y\n\t*goto top\n*finish\n" + DEC
    assert x_range(body, start=1) == (1, None, LOOP)


# --- peaks and given start values (T38) --------------------------------------------


def test_peaks_count_values_inside_the_scene():
    r = ranges("*set x +5\n*set x -5\n*set x -3\n*set x +3\n")["x"]
    assert (r.high, r.low, r.top, r.bottom) == (0, 0, 5, -3)


def test_peaks_include_the_start_and_subroutines():
    r = ranges("*gosub up\n*finish\n*label up\n*set x +4\n*set x -6\n*return\n", "*create x 1\n")
    assert (r["x"].high, r["x"].top, r["x"].bottom) == (-1, 5, -1)


def test_given_start_values():
    game = parse_game(
        {
            "startup": "*scene_list\n\tstartup\n\tch1\n*create x 0\n*finish\n",
            "ch1": "*set x +1\n*if x > 0\n\t*set x -3\n",
        }
    )
    r = start_ranges(game, "ch1", {"x": (5, -2)})["x"]
    assert (r.high, r.low, r.top, r.bottom) == (6, -2, 6, -2)  # x > 0, then -3


def test_can_finish():
    assert can_finish(parse_lines("*finish\n"))
    assert can_finish(parse_lines(""))  # running past the last line is a finish
    assert can_finish(parse_lines("*fake_choice\n\t#A\n\t\t*goto_scene a\n\t#B\n\t\tText.\n"))
    assert can_finish(parse_lines("*goto nowhere\n"))  # the flow cannot follow it
    assert not can_finish(parse_lines("*goto_scene a\n"))
    assert not can_finish(parse_lines("*if x\n\t*ending\n*else\n\t*restart\n"))
    assert not can_finish(parse_lines("*label top\n*goto top\n"))
