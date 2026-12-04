import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import SCENES, make_asar, tree_snapshot

from choicesaves import cli
from choicesaves.statcli import screen_text, short

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def game(env, tmp_path):
    """The synthetic save and config from `env`, with the fixture scenes in an app.asar."""
    install = env.exe.parent
    make_asar(
        install / "resources/app.asar",
        {f"deploy/scenes/{p.name}": p.read_bytes() for p in sorted(SCENES.iterdir())},
    )
    return SimpleNamespace(env=env, install=install, games_dir=tmp_path / "games")


def run(capsys, *argv):
    code = cli.main(["stats", *map(str, argv)])
    out, err = capsys.readouterr()
    return code, out, err


def folders(game):
    return [
        tree_snapshot(game.install),
        tree_snapshot(game.env.save_dir.parent),
        tree_snapshot(game.games_dir),
    ]


def table_rows(out: str) -> dict[str, list[str]]:
    """Table lines keyed by stat name, split on runs of two or more spaces."""
    lines = out.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Stat "))
    rows = {}
    for line in lines[start + 1 :]:
        if not line or line.startswith(("Not ", "Uncertain", "Warnings", "How ")):
            break
        cells = [c for c in line.split("  ") if c]
        rows[cells[0].strip()] = [c.strip() for c in cells[1:]]
    return rows


def test_report_for_a_configured_game(game, capsys):
    before = folders(game)
    code, out, err = run(capsys, "testgame", "--games-dir", game.games_dir)
    assert folders(game) == before
    assert (code, err) == (0, "")

    lines = out.splitlines()
    assert lines[0] == "Test Game (testgame)"
    assert lines[1] == (
        "Game files: ~/games/TestGame/resources/app.asar (deploy/scenes/) (8 scenes, 5 played)"
    )
    assert lines[2] == (
        "Save:       ~/steam/userdata/1/999/remote (storePStestgamePS: state, statetemp)"
    )
    assert lines[3] == (
        "Declared:   17 stats: 14 numeric, 1 text, 2 true/false (--all shows text and true/false)"
    )
    rows = table_rows(out)
    assert list(rows) == [
        "chapter",
        "forceful",
        "devious",
        "mystical",
        "mood",
        "health",
        "otavia",
        "trust",
        "favor",
        "rival",
        "gold",
        "legacy",
        "bonus_points",
        "level",
    ]
    assert rows["chapter"] == ["Chapter (text)", "0", "2", "0 to 3", "-"]
    assert rows["mystical"] == [
        "Mystical / Mundane (pair)",
        "20",
        "35",
        "41",
        "0 to 100",
        "0 to 100",
    ]
    assert rows["health"] == ["health / Sickly (pair)", "60", "54", "0 to 100", "0 to 100", "mixed"]
    assert rows["trust"] == ["Trust (text, conditional)", "0", "-", "-1 to 10", "-"]
    assert rows["favor"] == [
        "(condition)",
        "0",
        "-",
        "-1 to 5",
        "-",
        "amount",
    ]
    assert rows["bonus_points"] == ["-", "0", "-", "0 to 4", "-", "subroutine"]

    assert "\nUncertain suggestions\n" in out
    assert (
        "  favor         amount      1 step with a computed amount (first at 2-test:7: "
        '"*set favor +(chapter)")' in out
    )
    assert "\nWarnings\n  2-test:15: *goto_scene with a computed target\n" in out
    assert "Scenes used for limits, best path in order: startup, 1-intro, 2-test, 3-end\n" in out
    assert "Summed (only reached by *gosub_scene): bonus\n" in out
    assert "Not used: choicescript_stats, screenshots, stats_more" in out
    assert "Stats screen: choicescript_stats, stats_more" in out


def test_report_without_a_config(game, capsys):
    before = folders(game)
    code, out, _ = run(capsys, "--game-dir", game.install, "--save-dir", game.env.save_dir)
    assert folders(game) == before
    assert code == 0
    assert out.splitlines()[0] == "TestGame"
    assert "(storePStestgamePS: state, statetemp)" in out
    rows = table_rows(out)
    assert rows["forceful"] == ["Forceful (percent)", "20", "20", "0 to 100", "-"]


def test_report_without_a_save(game, capsys):
    code, out, _ = run(capsys, "--game-dir", game.install)
    assert code == 0
    assert "Save:       none given (--save-dir)" in out
    assert table_rows(out)["mystical"] == ["Mystical / Mundane (pair)", "20", "-", "0 to 100", "-"]


def test_install_folder_can_be_the_scenes_folder(capsys):
    code, out, _ = run(capsys, "--game-dir", SCENES)
    assert code == 0
    assert out.splitlines()[0] == "testgame_scenes"


def test_save_folder_with_several_saves_needs_a_prefix(game, tmp_path, capsys):
    saves = tmp_path / "saves"
    saves.mkdir()
    for prefix in ("storePSaPS", "storePSbPS"):
        (saves / f"{prefix}state").write_bytes(f"PS{prefix[7:]}state\n".encode() + b'{"stats":{}}')
    code, out, err = run(capsys, "--game-dir", game.install, "--save-dir", saves)
    assert (code, out) == (1, "")
    assert "found: storePSaPSstate, storePSbPSstate); give --prefix" in err
    code, out, _ = run(
        capsys, "--game-dir", game.install, "--save-dir", saves, "--prefix", "storePSaPS"
    )
    assert code == 0
    assert "storePSbPS" not in out


def test_unreadable_save_is_reported(game, tmp_path, capsys):
    saves = tmp_path / "saves"
    saves.mkdir()
    (saves / "xPSstate").write_bytes(b"PSstate\nnot json")
    code, out, _ = run(capsys, "--game-dir", game.install, "--save-dir", saves, "--prefix", "xPS")
    assert code == 0
    assert "            xPSstate: payload is not JSON" in out
    assert "            xPSstatetemp: not found" in out
    assert table_rows(out)["chapter"][2] == "-"


def test_stat_filter(game, capsys):
    code, out, _ = run(
        capsys, "testgame", "--games-dir", game.games_dir, "--stat", "Trust", "--stat", "nosuch"
    )
    assert code == 0
    assert list(table_rows(out)) == ["trust"]
    assert "Not declared by the game: nosuch" in out
    assert "\nHow the limits were found\n" in out
    assert (
        "  trust: counter; max 10 = start 0, startup +5, 1-intro +1, 2-test +4; "
        "min -1 = start 0, 1-intro -1" in out
    )
    assert "Not changed by played scenes" not in out


def test_stat_filter_repeats_and_text_stats(game, capsys):
    code, out, _ = run(
        capsys,
        "testgame",
        "--games-dir",
        game.games_dir,
        "--stat",
        "trust",
        "--stat",
        "Trust",
        "--stat",
        "name",
    )
    assert code == 0
    assert list(table_rows(out)) == ["trust"]
    assert sum(line.startswith("trust ") for line in out.splitlines()) == 1
    assert out.count("  trust: counter;") == 1
    assert "Not a numeric stat: name (text; --all shows it)" in out
    assert "Not declared by the game: name" not in out


def test_all_adds_text_and_true_false_stats(game, capsys):
    code, out, _ = run(capsys, "testgame", "--games-dir", game.games_dir, "--all")
    assert code == 0
    assert "--all shows" not in out
    section = out.split("\nText and true/false stats\n")[1].split("\n\n")[0].splitlines()
    assert section[0].split() == ["Stat", "Kind", "Start", "State", "Temp"]
    assert section[1].split() == ["seen_intro", "boolean", "false", "true"]
    assert section[2].split() == ["met_otavia", "boolean", "false", "false"]
    assert section[3].split() == ["name", "text", '"unknown"', '"Ana', 'Ló"']
    assert section[4] == "In the save but not declared: choice_title, sceneName"


def test_input_errors(game, tmp_path, capsys):
    code, _, err = run(capsys, "nosuch", "--games-dir", game.games_dir)
    assert code == 1
    assert "known game ids: testgame" in err
    code, _, err = run(capsys)
    assert (code, err) == (
        1,
        "choice-saves stats: give a game id, or --game-dir for a game without a config\n",
    )
    code, _, err = run(capsys, "--game-dir", tmp_path / "nowhere")
    assert code == 1
    assert "folder not found" in err
    empty = tmp_path / "empty"
    empty.mkdir()
    code, _, err = run(capsys, "--game-dir", empty)
    assert code == 1
    assert "no ChoiceScript scenes found" in err


def test_screen_text():
    from choicesaves.choicescript import ChartRow

    long = ChartRow("x", "text", "A very long label that goes on and on", None, False, "s", 1)
    assert screen_text(long) == "A very long label that goes on an… (text)"
    assert screen_text(None) == "-"
    assert screen_text(ChartRow("x", "expression", None, None, False, "s", 1)) == "(expression)"


def test_short_paths(fake_home):
    assert short(fake_home / "a/b") == "~/a/b"
    assert short(fake_home) == "~"
    assert short(Path("/opt/game")) == "/opt/game"
    assert short(Path(f"{fake_home}x/y")) == f"{fake_home}x/y"


def test_window_is_the_default(monkeypatch):
    import choicesaves.gui

    seen = []
    monkeypatch.setattr(choicesaves.gui, "main", lambda argv: seen.append(argv) or 7)
    assert cli.main(["--games-dir", "x"]) == 7
    assert seen == [["--games-dir", "x"]]


def test_launcher_from_another_folder_without_tkinter(game, tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
    env["HOME"] = str(game.env.save_dir.parents[4])
    args = ["stats", "--game-dir", str(game.install), "--save-dir", str(game.env.save_dir)]
    result = subprocess.run(
        [sys.executable, str(ROOT / "choice-saves"), *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Uncertain suggestions" in result.stdout
    check = (
        "import sys; from choicesaves.cli import main; "
        f"main({args!r}); print('tkinter' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", check],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.rstrip().endswith("False")


# --- draft ---------------------------------------------------------------------


def test_draft(game, capsys):
    before = folders(game)
    code, out, err = run(capsys, "testgame", "--games-dir", game.games_dir, "--draft")
    assert folders(game) == before
    assert code == 0
    assert out == (
        "[\n"
        '  {"name": "forceful", "min": 0, "max": 100},\n'
        '  {"name": "devious", "min": 0, "max": 100},\n'
        '  {"name": "mystical", "label": "Mystical / Mundane", "min": 0, "max": 100},\n'
        '  {"name": "mood", "label": "Happy / Sad", "min": 0, "max": 100},\n'
        '  {"name": "health", "label": "health / Sickly", "min": 0, "max": 100},\n'
        '  {"name": "otavia", "label": "Otavia\'s Regard", "min": 0, "max": 100},\n'
        '  {"name": "trust", "min": -1, "max": 10},\n'
        '  {"name": "favor", "min": -1, "max": 5},\n'
        '  {"name": "rival", "min": 0, "max": 6},\n'
        '  {"name": "bonus_points", "min": 0, "max": 4}\n'
        "]\n"
    )
    assert err == (
        "10 stats in the draft; uncertain limits for mood, health, favor, bonus_points "
        "(run without --draft to see why)\n"
    )


def test_draft_passes_the_config_checks(game, capsys):
    from choicesaves.config import _load_stats

    _, out, _ = run(capsys, "--game-dir", game.install, "--draft")
    specs = _load_stats(json.loads(out), "draft")
    assert [s.name for s in specs][:3] == ["forceful", "devious", "mystical"]
    assert specs[2].label == "Mystical / Mundane"


def test_draft_of_chosen_stats(game, capsys):
    code, out, err = run(
        capsys, "--game-dir", game.install, "--draft", "--stat", "Chapter", "--stat", "name"
    )
    assert code == 0
    # "Chapter" is what the editor shows for "chapter" without a label, so none is written
    assert json.loads(out) == [{"name": "chapter", "min": 0, "max": 3}]
    assert err == "Not numeric stats of the game, left out: name\n1 stats in the draft\n"


def test_draft_rounds_limits_outward(tmp_path, capsys):
    scenes = tmp_path / "game/scenes"
    scenes.mkdir(parents=True)
    (scenes / "startup.txt").write_text(
        "*scene_list\n\tstartup\n\tch1\n*create x 0.5\n*create y 0\n"
    )
    (scenes / "ch1.txt").write_text("*set x +1.25\n*set y -0.5\n*set y +2\n")
    code, out, _ = run(capsys, "--game-dir", tmp_path / "game", "--draft")
    assert code == 0
    assert json.loads(out) == [
        {"name": "x", "min": 0, "max": 2},
        {"name": "y", "min": -1, "max": 2},
    ]


def test_empty_draft(tmp_path, capsys):
    scenes = tmp_path / "scenes"
    scenes.mkdir()
    (scenes / "startup.txt").write_text('*create name "a"\n')
    code, out, err = run(capsys, "--game-dir", tmp_path, "--draft")
    assert (code, out, err) == (0, "[]\n", "0 stats in the draft\n")


# --- config check --------------------------------------------------------------


def section(out: str, title: str) -> list[str]:
    """Lines of a report section, from its title to the next blank line."""
    return out.split(f"\n{title}\n")[1].split("\n\n")[0].splitlines()


def write_config(games_dir, stats):
    cfg = {
        "name": "Custom",
        "save_dir": "~/steam/userdata/1/999/remote",
        "file_prefix": "storePStestgamePS",
        "executable": "~/games/TestGame/TestGame",
        "main_save": "state",
        "edit_saves": ["state", "statetemp"],
        "stats": stats,
    }
    (games_dir / "custom.json").write_text(json.dumps(cfg))


def test_config_check_for_a_matching_config(game, capsys):
    code, out, _ = run(capsys, "testgame", "--games-dir", game.games_dir)
    assert code == 0
    title = f"Config check ({short(game.games_dir / 'testgame.json')})"
    assert section(out, title) == [
        "  Limits and save values match the config.",
        "  On the stats screen but not configured: chapter, mood, trust, gold",
    ]
    assert "Save values outside the suggested limits" not in out


def test_config_check_finds_each_kind(game, capsys):
    write_config(
        game.games_dir,
        [
            {"name": "nosuch", "min": 0, "max": 10},
            {"name": "name", "min": 0, "max": 10},
            {"name": "trust", "min": 0, "max": 5},
            {"name": "mystical", "min": 0, "max": 38},
            {"name": "chapter", "min": 0, "max": 1},
            {"name": "level", "min": 0, "max": 9},
            {"name": "bonus_points", "min": 0, "max": 4},
            {"name": "forceful", "min": 0, "max": 100},
        ],
    )
    before = folders(game)
    code, out, _ = run(capsys, "custom", "--games-dir", game.games_dir)
    assert folders(game) == before
    assert code == 0
    title = f"Config check ({short(game.games_dir / 'custom.json')})"
    lines = section(out, title)
    cells = [[c for c in line.split("  ") if c] for line in lines[:-1]]
    assert [[c.strip() for c in row] for row in cells] == [
        ["nosuch", "undeclared", "not declared by the game"],
        ["name", "not numeric", "declared as text, not a number"],
        ["trust", "limits", "config 0 to 5, suggested -1 to 10"],
        ["trust", "not in save", "not in state or statetemp"],
        ["mystical", "limits", "config 0 to 38, suggested 0 to 100"],
        ["mystical", "save", "statetemp 41 is outside the configured 0 to 38"],
        ["chapter", "limits", "config 0 to 1, suggested 0 to 3"],
        ["chapter", "save", "state 2 and statetemp 2 are outside the configured 0 to 1"],
        ["level", "limits", "config 0 to 9, suggested 1 to 1; uncertain: expr"],
        ["level", "not in save", "not in state or statetemp"],
        ["bonus_points", "not in save", "not in state or statetemp"],
    ]
    assert lines[-1] == (
        "  On the stats screen but not configured: devious, mood, health, otavia, gold"
    )


def test_config_check_follows_the_stat_filter(game, capsys):
    write_config(
        game.games_dir,
        [{"name": "mystical", "min": 0, "max": 38}, {"name": "x", "min": 0, "max": 1}],
    )
    _, out, _ = run(capsys, "custom", "--games-dir", game.games_dir, "--stat", "mystical")
    lines = section(out, f"Config check ({short(game.games_dir / 'custom.json')})")
    assert [line.split()[:2] for line in lines] == [["mystical", "limits"], ["mystical", "save"]]


def test_config_check_without_saves(game, tmp_path, capsys):
    _, out, _ = run(
        capsys, "testgame", "--games-dir", game.games_dir, "--save-dir", tmp_path / "nowhere"
    )
    title = f"Config check ({short(game.games_dir / 'testgame.json')})"
    assert section(out, title)[0] == "  Limits match the config."


def test_save_values_outside_the_suggestions(game, tmp_path, capsys):
    saves = tmp_path / "saves"
    saves.mkdir()
    for slot, trust in (("state", 50), ("statetemp", 4)):
        stats = {"trust": trust, "bonus_points": -3, "chapter": "2", "rival": "many"}
        (saves / f"storePStgPS{slot}").write_text(f"PStgPS{slot}\n" + json.dumps({"stats": stats}))
    code, out, _ = run(capsys, "--game-dir", game.install, "--save-dir", saves)
    assert code == 0
    assert "Config check" not in out
    lines = section(out, "Save values outside the suggested limits")
    assert [[c.strip() for c in line.split("  ") if c] for line in lines] == [
        ["trust", "suggested", "state 50 is outside the suggested -1 to 10"],
        ["bonus_points", "suggested", "state -3 and statetemp -3 are outside the suggested 0 to 4"],
    ]
    assert table_rows(out)["rival"][2] == '"many"'


# --- imported saves (T40) ------------------------------------------------------------


def write_book(games_dir, tmp_path, game_id, chapter, imports_from=None):
    """A configured game whose scenes are a plain folder: favor starts at 0, then `chapter`."""
    scenes = tmp_path / game_id / "scenes"
    scenes.mkdir(parents=True)
    (scenes / "startup.txt").write_text("*scene_list\n\tstartup\n\tch1\n*create favor 0\n*finish\n")
    (scenes / "ch1.txt").write_text(chapter)
    cfg = {
        "name": game_id,
        "save_dir": str(tmp_path / game_id / "saves"),
        "file_prefix": f"storePS{game_id}PS",
        "executable": str(tmp_path / game_id / "Game"),
        "main_save": "state",
        "edit_saves": ["state"],
        "stats": [{"name": "favor", "min": 0, "max": 1}],
    }
    if imports_from:
        cfg["imports_from"] = imports_from
    (games_dir / f"{game_id}.json").write_text(json.dumps(cfg))


def test_import_from_a_chain_of_games(game, tmp_path, capsys):
    write_book(game.games_dir, tmp_path, "book0", "*set favor +7\n")
    write_book(game.games_dir, tmp_path, "book1", "*set favor +20\n", imports_from="book0")
    before = folders(game)
    code, out, _ = run(capsys, "testgame", "--games-dir", game.games_dir, "--import-from", "book1")
    assert code == 0
    assert "Imports:    a save from book1; limits allow its values" in out
    # book0 0..7, book1 7 + 20 = 27, testgame's 1-intro adds 5 on the best path
    assert table_rows(out)["favor"][3] == "-1 to 32"
    assert folders(game) == before


def test_import_loop_is_an_error(game, tmp_path, capsys):
    write_book(game.games_dir, tmp_path, "book1", "*set favor +1\n", imports_from="testgame")
    code, _, err = run(capsys, "testgame", "--games-dir", game.games_dir, "--import-from", "book1")
    assert code == 1
    assert "imports form a loop: testgame -> book1 -> testgame" in err


def test_import_from_an_unknown_game(game, capsys):
    code, _, err = run(capsys, "testgame", "--games-dir", game.games_dir, "--import-from", "nosuch")
    assert code == 1
    assert "--import-from: no config" in err
