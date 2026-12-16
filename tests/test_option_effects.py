"""The rules these tests check are in docs/planning/option-effects.md."""

import copy

import pytest
from conftest import FIXTURES, SCENES, STATE

from choicesaves import option_effects
from choicesaves.expression import Unknown
from choicesaves.gamefiles import load_scenes
from choicesaves.option_effects import (
    CANNOT,
    CHOICE,
    END,
    INPUT_TEXT,
    MISSING,
    Change,
    Effects,
    Place,
    Stop,
    read_effects,
)
from choicesaves.savefile import read_data

INTRO = "1-intro"
TEST = "2-test"


def changes(walk) -> list[tuple]:
    """(name, temp, before, after, line) of each change, with "scene:line" outside `s`."""
    return [(c.name, c.temp, c.before, c.after, _line(c.place)) for c in walk.changes]


def _line(place: Place | None) -> int | str | None:
    if place is None:
        return None
    return place.line if place.scene in ("s", INTRO) else f"{place.scene}:{place.line}"


def options(effects: Effects) -> list[tuple[int, str, str, str]]:
    """(line, text, shown, then) of each option."""
    return [
        (o.place.line, o.text, o.shown, effects.then_text(o.walk.stop)) for o in effects.options
    ]


def effects_of(text: str, line_num: int = 0, stats=None, temps=None, scenes=None, **save):
    """The effects of a save on 0-based line `line_num` of scene s, with `text`."""
    save = {"stats": {"sceneName": "s", **(stats or {})}, "lineNum": line_num, **save}
    save["temps"] = {"choice_reuse": "allow", "_looplimit": 1000, **(temps or {})}
    return read_effects({"s": text, **(scenes or {})}, save)


def test_effects_of_a_test_game_save():
    """The test save moved to 1-intro's first line: the page sets chapter and the gold
    temp before its choice, and each option leads through 2-test to its *input_number."""
    save = read_data((FIXTURES / "testgame/remote" / STATE).read_bytes(), STATE)
    save["stats"]["sceneName"] = INTRO
    save["lineNum"] = 0
    kept = copy.deepcopy(save)
    effects = read_effects(load_scenes(SCENES).scenes, save)
    assert save == kept
    assert effects.scene == INTRO
    assert effects.page.stop == Stop(CHOICE, Place(INTRO, 6), 0)
    assert effects.choice == Place(INTRO, 6)
    assert changes(effects.page) == [("chapter", False, "2", "1", 1), ("gold", True, MISSING, 5, 4)]
    then = "then asks for a number at 2-test line 9"
    assert options(effects) == [
        (7, "Push through.", "yes", then),
        (11, "Ask Otavia.", "greyed: needs trust >= 1", then),
        (15, "Mock the rival.", "yes", then),
    ]
    # Stats startup creates and the save lacks start at their *create values. The gold
    # temp ends with 1-intro, and 2-test doubles the gold stat.
    in_test = [
        ("chapter", False, "1", "2", "2-test:1"),
        ("mystical", False, 35, 41, "2-test:2"),
        ("health", False, 54, 36, "2-test:3"),
        ("level", False, "1", 2, "2-test:4"),
        ("legacy", False, "0", "high", "2-test:5"),
        ("gold", False, "10", 20, "2-test:6"),
        ("favor", False, "0", 6, "2-test:7"),
        ("mood", False, "50", 52, "2-test:8"),
    ]
    push, ask, mock = (option.walk for option in effects.options)
    assert changes(push) == [
        ("forceful", False, "20", 36, 8),
        ("trust", False, "0", -1, 21),
        ("rival", False, "2", 1, 23),
        *in_test,
    ]
    assert changes(ask)[:3] == [
        ("otavia", False, "20", 32, 12),
        ("trust", False, "0", -1, 13),
        ("rival", False, "2", 1, 23),
    ]
    assert changes(mock) == [("rival", False, "2", 0, 23), *in_test]


REUSE = """\
*label top
*choice
  *hide_reuse #Ask about the weather.
    *set asked +1
    *goto top
  *disable_reuse #Ask about the road.
    *goto top
  #Leave.
    *set left true
    *finish
"""
NEXT = "*choice\n  #Wait.\n    *ending\n"
GAME = {"startup": "*scene_list\n  startup\n  s\n  next\n", "next": NEXT}


def test_reuse_and_the_same_choice_again():
    """Options picked before under *hide_reuse and *disable_reuse, and an empty page
    that *finish leaves at once for the next scene's choice."""
    used = {"2": 1, "5": 1}
    effects = effects_of(
        REUSE, stats={"asked": 0, "left": False}, scenes=GAME, temps={"choice_used": used}
    )
    assert options(effects) == [
        (3, "Ask about the weather.", "no: picked before", "then this choice again"),
        (6, "Ask about the road.", "greyed: picked before", "then this choice again"),
        (8, "Leave.", "yes", "then the choice at next line 1"),
    ]
    weather, road, leave = (option.walk for option in effects.options)
    assert changes(weather) == [("asked", False, 0, 1, 4)]
    assert changes(road) == []
    assert changes(leave) == [("left", False, False, True, 9)]


CONDITIONS = """\
*temp roll 0
*rand roll 1 6
*choice
  *if strength > 50
    #Lift the gate.
      *goto done
  *elseif strength > 20
    #Push the gate.
      *goto done
  *else
    #Give up.
      *goto done
  *if roll > 3
    #Roll high.
      *goto done
  *if (strength > 90) #Break the gate.
    *goto done
  *selectable_if (strength > 90) #Bend the gate.
    *goto done
  *selectable_if (roll = 6) #Roll a six.
    *goto done
  #Check the roll.
    *if roll > 3
      *goto done
    *goto done
*label done
*choice
  #End.
    *ending
"""


@pytest.mark.parametrize(
    ("strength", "lift", "push", "give_up"),
    [
        (60, "yes", "no: line 4 runs instead", "no: line 4 runs instead"),
        (30, "no: needs strength > 50", "yes", "no: line 7 runs instead"),
        (10, "no: needs strength > 50", "no: needs strength > 20", "yes"),
    ],
)
def test_what_the_game_shows(strength, lift, push, give_up):
    effects = effects_of(CONDITIONS, stats={"strength": strength})
    roll = Unknown("roll", "is random (line 2)")
    assert changes(effects.page) == [("roll", True, MISSING, roll, 2)]
    then = "then the choice at line 27"
    assert options(effects) == [
        (5, "Lift the gate.", lift, then),
        (8, "Push the gate.", push, then),
        (11, "Give up.", give_up, then),
        (14, "Roll high.", "unknown: needs roll > 3", then),
        (16, "Break the gate.", "no: needs strength > 90", then),
        (18, "Bend the gate.", "greyed: needs strength > 90", then),
        (20, "Roll a six.", "unknown: needs roll = 6", then),
        (22, "Check the roll.", "yes", "stops at line 23: needs roll, which is random (line 2)"),
    ]


def test_a_choice_with_no_option_to_pick_stops_the_page():
    effects = effects_of("*choice\n  *if false\n    #Hidden.\n      *finish\n")
    assert effects.page.stop == Stop(CANNOT, Place("s", 1), 0, "No selectable options")
    assert (effects.choice, effects.options) == (None, ())


FAKE = """\
*fake_choice
  #Smile.
    *set mood +1
  #Frown.
    *set mood -1
  #Shrug.
Text.
*choice
  #Go.
    *ending
"""


def test_fake_choice_options_go_on_after_the_choice():
    effects = effects_of(FAKE, stats={"mood": 5})
    then = "then the choice at line 8"
    assert options(effects) == [
        (2, "Smile.", "yes", then),
        (4, "Frown.", "yes", then),
        (6, "Shrug.", "yes", then),
    ]
    assert [changes(option.walk) for option in effects.options] == [
        [("mood", False, 5, 6, 3)],
        [("mood", False, 5, 4, 5)],
        [],
    ]


@pytest.mark.parametrize(
    ("ends", "stop"),
    [
        # Both versions of the game's rules: Lords of Infinity's keeps a depth count,
        # Blood Money's does not; neither changes where the option's lines end.
        ({"3": 5}, {"_fakeChoiceDepth": 1}),
        ({"3": 5}, {}),
    ],
)
def test_a_save_inside_a_fake_choice_option(ends, stop):
    """The game saved the line after the option the player picked; the option's
    lines end where temps._choiceEnds says."""
    effects = effects_of(FAKE, 2, stats={"mood": 5}, temps={"_choiceEnds": ends, **stop}, indent=4)
    assert effects.page.stop == Stop(CHOICE, Place("s", 8), 0)
    assert changes(effects.page) == [("mood", False, 5, 6, 3)]


def test_falling_out_of_a_choice_option_stops_the_walk():
    """Blood Money's rules mark the end of a *choice option with 0."""
    effects = effects_of(FAKE, 2, stats={"mood": 5}, temps={"_choiceEnds": {"3": 0}}, indent=4)
    assert effects.page.stop.kind == CANNOT
    assert effects.page.stop.place == Place("s", 4)
    assert effects.page.stop.reason.startswith("It is illegal to fall out of a *choice")


SCENES_AND_TEMPS = """\
*temp local 1
*set local 2
*gosub_scene shop
*choice
  #Leave.
    *set local 3
    *set gold +1
    *goto_scene next
  #Stay.
    *set local 4
    *gosub_scene shop
    *choice
      #Buy.
        *finish
"""
SHOP = "*temp price 5\n*set gold +price\n*return\n"


def test_temps_of_other_scenes_are_not_shown():
    """A *goto_scene drops the page's temps; a *gosub_scene keeps them for its *return,
    and its own temps are not shown."""
    game = {**GAME, "shop": SHOP}
    effects = effects_of(SCENES_AND_TEMPS, stats={"gold": 0}, scenes=game)
    assert changes(effects.page) == [
        ("local", True, MISSING, "2", 2),
        ("gold", False, 0, 5, "shop:2"),
    ]
    assert options(effects) == [
        (5, "Leave.", "yes", "then the choice at next line 1"),
        (9, "Stay.", "yes", "then the choice at line 12"),
    ]
    leave, stay = (option.walk for option in effects.options)
    assert changes(leave) == [("gold", False, 5, 6, 7)]
    assert changes(stay) == [("local", True, "2", "4", 10), ("gold", False, 5, 10, "shop:2")]


PAGES = """\
Hello.
*page_break
*page_break
Second page.
*finish
"""


def test_pages_turned():
    """A *page_break on an empty page is skipped; a *finish after text is a page."""
    game = {"startup": "*scene_list\n  startup\n  s\n  next\n", "next": NEXT}
    effects = effects_of(PAGES, scenes=game)
    assert effects.page.stop == Stop(CHOICE, Place("next", 1), 2)
    assert options(effects) == [(2, "Wait.", "yes", "then the game ends at next line 3")]


@pytest.mark.parametrize(
    ("text", "stop"),
    [
        ("*input_text name\n", Stop(INPUT_TEXT, Place("s", 1), 0)),
        ("Bye.\n*ending\n", Stop(END, Place("s", 2), 0)),
        ("Bye.\n*finish\n", Stop(END, Place("s", 2), 0)),  # s is the last scene
        ("Bye.\n", Stop(END, Place("s", 1), 0)),
        ("*set nothing 1\n", Stop(CANNOT, Place("s", 1), 0, "Non-existent variable 'nothing'")),
        ("*bug Oops ${gold}\n", Stop(CANNOT, Place("s", 1), 0, "Bug: Oops 3")),
        ("*script alert(1)\n", Stop(CANNOT, Place("s", 1), 0, "the app cannot follow *script")),
        ("*fly\n", Stop(CANNOT, Place("s", 1), 0, "Non-existent command 'fly'")),
        (
            "*choice a b\n  #A\n    *finish\n",
            Stop(CANNOT, Place("s", 1), 0, "the app does not read a choice with groups"),
        ),
        (
            "*label top\n*goto top\n",
            Stop(CANNOT, Place("s", 1), 0, "visited this line too many times (1000)"),
        ),
        (
            "*if choice_is_steam\n  *finish\n",
            Stop(
                CANNOT,
                Place("s", 1),
                0,
                "needs choice_is_steam, which depends on the device or the store",
            ),
        ),
    ],
)
def test_where_the_page_walk_stops_instead_of_a_choice(text, stop):
    effects = effects_of(text, stats={"gold": 3}, scenes={"startup": "*scene_list\n  s\n"})
    assert effects.page.stop == stop
    assert effects.options == ()


def test_a_walk_stops_after_too_many_lines(monkeypatch):
    monkeypatch.setattr(option_effects, "MAX_LINES", 50)
    effects = effects_of("*looplimit 0\n*label top\n*goto top\n")
    assert effects.page.stop.reason == "the walk ran 50 lines without reaching a choice"


EQUALS = """\
*set count "4"
*set count 4
*delete gone
*set choice_x 2
*looplimit 5
*choice
  #A.
    *finish
"""


def test_changes_compare_with_the_games_equals():
    """The text "4" and the number 4 are the same value; a deleted variable is MISSING;
    names the game keeps for itself are left out."""
    effects = effects_of(EQUALS, stats={"count": "4", "gone": 1, "choice_x": 1})
    assert changes(effects.page) == [("gone", False, 1, MISSING, 3)]


def test_then_text():
    effects = Effects("s", option_effects.Walk((), Stop(CHOICE, Place("s", 9), 0)), ())
    assert effects.then_text(Stop(CHOICE, Place("s", 9), 1)) == "then this choice again, 1 page on"
    assert (
        effects.then_text(Stop(CHOICE, Place("t", 4), 3))
        == "then the choice at t line 4, 3 pages on"
    )
    assert (
        effects.then_text(Stop(CANNOT, Place("s", 2), 2, "why"))
        == "stops at line 2, 2 pages on: why"
    )


def test_change_fields():
    change = Change("gold", False, 1, 2, Place("s", 3))
    assert (change.name, change.temp, change.before, change.after) == ("gold", False, 1, 2)


# The expected values below agree with both versions of the game's own deploy/scene.js
# (docs/evidence/T113-option-effects.md).
GAME_START = """\
*scene_list
  startup
  s
  t
*create gold 0
*create count 1
*create total 0
*create_array arr2 2 5 6
*achievement win visible 10 Win
  Pre.
  Post.
"""


def game_effects(text: str, stats: dict, **scenes: str) -> Effects:
    """The effects of a save on the first line of scene s, in a game whose startup
    creates gold, count, total and arr2, and whose last scene t ends the game."""
    save = {"stats": {"sceneName": "s", **stats}, "lineNum": 0, "indent": 0}
    save["temps"] = {"choice_reuse": "allow", "_choiceEnds": {}, "_looplimit": 1000}
    return read_effects({"startup": GAME_START, "s": text, "t": "Last.\n*ending\n", **scenes}, save)


REFERENCES = """\
*temp_array arr 3 1 2 3
*set arr[2] +5
*set {which} 7
*setref "count" 9
*temp_array zeros 2
*delete_array zeros
*set arr2_1 %+10
*gosub sub 4 "x"
*gotoref target
Skipped.
*label here
*choice
  #A
    *finish
  #B
    *rand gold 3 3
    *finish
*label sub
*params n s
*set count +n
*return
"""


def test_arrays_references_and_parameters():
    effects = game_effects(REFERENCES, {"which": "gold", "target": "here"})
    assert effects.page.stop == Stop(CHOICE, Place("s", 12), 0)
    assert changes(effects.page) == [
        ("arr_1", True, MISSING, "1", 1),
        ("arr_3", True, MISSING, "3", 1),
        ("arr_count", True, MISSING, 3, 1),
        ("arr_2", True, MISSING, 7, 2),
        ("gold", False, "0", "7", 3),
        ("arr2_1", False, "5", 14, 7),
        ("param_count", True, MISSING, 2, 19),
        ("n", True, MISSING, "4", 19),
        ("param_1", True, MISSING, "4", 19),
        ("s", True, MISSING, "x", 19),
        ("param_2", True, MISSING, "x", 19),
        ("count", False, "1", 13, 20),
    ]
    assert options(effects) == [
        (13, "A", "yes", "then the game ends at t line 2"),
        (15, "B", "yes", "then the game ends at t line 2"),
    ]
    assert changes(effects.options[1].walk) == [("gold", False, "7", "3", 16)]


IMPLICIT = """\
*if x > 1
  *set y 1
*else
  *set y 2
*choice
  #A
    *set y +10
  #B
    *set y +20
*set z 1
*choice
  #C
    *finish
"""


def test_implicit_control_flow():
    """With implicit_control_flow, a branch and an option end without a *goto."""
    effects = game_effects(IMPLICIT, {"implicit_control_flow": True, "x": 0, "y": 0, "z": 0})
    assert changes(effects.page) == [("y", False, 0, "2", 4)]
    assert options(effects) == [
        (6, "A", "yes", "then the choice at line 11"),
        (8, "B", "yes", "then the choice at line 11"),
    ]
    assert [changes(option.walk) for option in effects.options] == [
        [("y", False, "2", 12, 7), ("z", False, 0, "1", 10)],
        [("y", False, "2", 22, 9), ("z", False, 0, "1", 10)],
    ]


SCENE_JUMPS = """\
*gosub_scene s sub 5
*goto_scene t start 3 "a"
*label sub
*params n
*set total +n
*return
"""
T_START = """\
Skipped
*label start
*params a b
*set total +a
*set gold &b
*choice
  #X
    *gosub_scene u
    *finish
  #Y
    *goto_scene s
"""


def test_scene_jumps_with_labels_and_parameters():
    """A *gosub_scene into its own scene, a *goto_scene to a label with parameters, and
    a *goto_scene back to a scene that starts over."""
    effects = game_effects(SCENE_JUMPS, {}, t=T_START, u='*set gold &"u"\n*return\n')
    assert effects.page.stop == Stop(CHOICE, Place("t", 6), 0)
    assert changes(effects.page) == [
        ("total", False, "0", 8, "t:4"),
        ("gold", False, "0", "0a", "t:5"),
    ]
    assert options(effects) == [
        (7, "X", "yes", "then the game ends at t line 9"),
        (10, "Y", "yes", "then this choice again"),
    ]
    assert [changes(option.walk) for option in effects.options] == [
        [("gold", False, "0a", "0au", "u:1")],
        [("total", False, 8, 16, "t:4"), ("gold", False, "0a", "0aa", "t:5")],
    ]


LOOP = """\
*looplimit 3
*label top
*set gold +1
*if gold < 3
  *goto top
*choice
  #Again.
    *goto top
  #Stop.
    *finish
"""


def test_looplimit_counts_visits_from_before_the_choice():
    """The page's two visits to top count in the option walk, as the game keeps one
    count per scene."""
    effects = game_effects(LOOP, {})
    assert options(effects) == [
        (7, "Again.", "yes", "then this choice again"),
        (9, "Stop.", "yes", "then the game ends at t line 2"),
    ]
    assert changes(effects.options[0].walk) == [("gold", False, 3, 4, 3)]


ACHIEVEMENTS = """\
*check_achievements
*if not(choice_achieved_win)
  *comment award it once
  *achieve win
*set gold +1
*choice
  #Win.
    *if gold > 5
      *set count 0
    *elseif not(choice_achieved_win)
      *achieve win

    *comment the walk passes over both branches
    *set count +1
    *finish
  #Lose.
    *if not(choice_achieved_win)
      *achieve win
      *set count -1
    *finish
"""


def test_a_walk_passes_over_a_check_that_changes_nothing():
    """A branch on a value the app cannot know, with only *achieve and *comment lines
    and no *elseif or *else after it, leads to the same line either way."""
    effects = game_effects(ACHIEVEMENTS, {})
    assert effects.page.stop == Stop(CHOICE, Place("s", 6), 0)
    assert changes(effects.page) == [("gold", False, "0", 1, 5)]
    why = "needs choice_achieved_win, which depends on the player's achievements"
    assert options(effects) == [
        (7, "Win.", "yes", "then the game ends at t line 2"),
        (16, "Lose.", "yes", f"stops at line 17: {why}"),
    ]
    assert changes(effects.options[0].walk) == [("count", False, "1", 2, 14)]


@pytest.mark.parametrize(
    "branch",
    [
        "  *achieve win\n  *set gold 1\n",
        "  *achieve win\n  Well done.\n",  # text counts toward the page
        "  *achieve lose\n",  # startup declares no such achievement
        "  *achieve win\n*else\n  *achieve win\n",  # the game falls into the *else
        "    *achieve win\n  *achieve win\n",  # skipping the branch stops on its indent
    ],
)
def test_a_check_that_may_change_something_stops_the_walk(branch):
    check = "*check_achievements\n*if not(choice_achieved_win)\n"
    effects = game_effects(f"{check}{branch}*choice\n  #A\n    *finish\n", {})
    why = "needs choice_achieved_win, which depends on the player's achievements"
    assert effects.page.stop == Stop(CANNOT, Place("s", 2), 0, why)
