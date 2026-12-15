import pytest
from conftest import FIXTURES, SCENES, STATE, tree_snapshot

from choicesaves.current_page import Page, PageError, PageLine, Variable, read_page
from choicesaves.gamefiles import load_scenes
from choicesaves.savefile import read_data


def test_page_of_the_test_save():
    before = tree_snapshot(SCENES)
    save = read_data((FIXTURES / "testgame/remote" / STATE).read_bytes(), STATE)
    page = read_page(load_scenes(SCENES).scenes, save)
    assert tree_snapshot(SCENES) == before
    text = (SCENES / "2-test.txt").read_text().splitlines()
    assert (page.scene, page.line) == ("2-test", 2)
    assert [(line.number, line.text) for line in page.lines] == list(enumerate(text, 1))[1:]
    assert [(v.name, v.value, v.source, v.lines) for v in page.variables] == [
        ("mystical", 35, "stats", (2,)),
        ("health", 54, "stats", (3,)),
        ("level", None, None, (4,)),
        ("legacy", None, None, (5,)),
        ("gold", None, None, (6,)),
        ("favor", None, None, (7,)),
        ("chapter", "2", "stats", (7, 8)),
        ("mood", None, None, (8,)),
        ("trust", None, None, (9,)),
        ("rival", None, None, (10,)),
        ("name", "Ana Ló", "stats", (12,)),
        ("next_scene", None, None, (15,)),
    ]


def page_of(text: str, line_num: int = 0, stats=None, temps=None) -> Page:
    save = {"stats": {"sceneName": "s", **(stats or {})}, "lineNum": line_num}
    if temps is not None:
        save["temps"] = temps
    return read_page({"s": text}, save)


@pytest.mark.parametrize(
    ("line", "names"),
    [
        ("*choice", ()),
        ("  #Push ${name}, $!{Title} and $!!{rank}.", ("name", "title", "rank")),
        ("  *selectable_if (trust >= 1) #Ask @{met_otavia again|first}.", ("trust", "met_otavia")),
        ("  *disable_reuse *if (rival > 0) *selectable_if (not(gold)) #Mock.", ("rival", "gold")),
        ("  *hide_reuse #Leave (trust) and @{(wins > 2) boast|sulk ${mood}}.", ("wins", "mood")),
        ("*if (trust > 0) and (chapter = 1)", ("trust", "chapter")),
        ("*elseif round(favor) modulo 2 = 0 or TRUE", ("favor",)),
        ('*if name = "trust or rival"', ("name",)),
        ("*set TRUST %+ (bonus * 2)", ("trust", "bonus")),
        ('*set name "${first} the brave"', ("name", "first")),
        ("*set {target} 3", ("target",)),
        ("*temp gold 0", ("gold",)),
        ("*input_number trust 0 limit", ("trust", "limit")),
        ("*rand rival 1 6", ("rival",)),
        ('*setref "trust" 3', ()),
        ("*goto next", ()),
        ("*goto {target}", ("target",)),
        ("*gosub reward favor 2", ("favor",)),
        ("*gosub_scene bonus extra level", ("level",)),
        ("*gosub_scene {next_scene} {next_label} gold", ("next_scene", "next_label", "gold")),
        ("*goto_scene 2-test", ()),
        ("*page_break Onward, ${name}", ("name",)),
        ("*comment trust ${trust}", ()),
        ("Plain text with trust, (rival) and {braces}.", ()),
        ("*label next", ()),
    ],
)
def test_variables_a_line_uses(line, names):
    assert page_of(line).lines == (PageLine(1, line, names),)


def test_values_come_from_temps_before_stats():
    page = page_of(
        "*set gold +1\n*set trust 2\n*set rival 3\n*set gold -1",
        stats={"gold": 10, "trust": "5"},
        temps={"gold": 7, "choice_reuse": "allow"},
    )
    assert page.variables == (
        Variable("gold", 7, "temps", (1, 4)),
        Variable("trust", "5", "stats", (2,)),
        Variable("rival", None, None, (3,)),
    )


def test_page_runs_from_the_save_line_to_the_end_of_the_scene():
    page = page_of("﻿*set a 1\r\n\r\n  *set b 2\r\n*finish\r\n", line_num=1)
    assert page.line == 2
    assert page.lines == (
        PageLine(2, "", ()),
        PageLine(3, "  *set b 2", ("b",)),
        PageLine(4, "*finish", ()),
    )


def test_page_at_the_scenes_last_line():
    assert page_of("*set a 1\n*finish\n", line_num=1).lines == (PageLine(2, "*finish", ()),)
    # after a *page_break on the last line, the game resumes on the empty line after it
    assert page_of("*set a 1\n*page_break\n", line_num=2).lines == (PageLine(3, "", ()),)


@pytest.mark.parametrize(
    ("save", "message"),
    [
        ({"stats": {}, "lineNum": 0}, r"names no scene \(stats.sceneName\)"),
        ({"stats": {"sceneName": 3}, "lineNum": 0}, "names no scene"),
        ({"lineNum": 0}, "names no scene"),
        ({"stats": {"sceneName": "2-test"}}, "no line number in scene 2-test"),
        ({"stats": {"sceneName": "2-test"}, "lineNum": -1}, r"lineNum is -1\)"),
        ({"stats": {"sceneName": "2-test"}, "lineNum": "3"}, "no line number"),
        ({"stats": {"sceneName": "2-test"}, "lineNum": True}, "no line number"),
        ({"stats": {"sceneName": "1-start"}, "lineNum": 1}, "scene 1-start is not in the game's"),
        (
            {"stats": {"sceneName": "2-test"}, "lineNum": 142},
            "line 143 is past the end of scene 2-test, which has 16 lines",
        ),
        (
            {"stats": {"sceneName": "2-test"}, "lineNum": 17},
            "line 18 is past the end of scene 2-test, which has 16 lines",
        ),
    ],
)
def test_page_errors(save, message):
    with pytest.raises(PageError, match=message):
        read_page(load_scenes(SCENES).scenes, save)
