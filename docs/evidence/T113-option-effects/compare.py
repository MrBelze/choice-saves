"""Compare choicesaves.option_effects with the game's own deploy/scene.js.

Evidence for T113 (Read what each option changes); see ../T113-option-effects.md.

For every backup of every game in games/, and for the scenes of
tests/test_option_effects.py, this runs the page walk and each option walk twice: with
option_effects, and with game.js, which runs the game's scene.js in Node. It compares
where each walk stops, the pages it turns and every stat and temp there. Walks that
option_effects stops on a value it cannot know are counted, not compared.

Run from the repository root: python3 docs/evidence/T113-option-effects/compare.py
It needs Node.js and the games' install folders; it writes only to a temporary folder.
"""

import collections
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import test_option_effects as cases  # noqa: E402
from conftest import FIXTURES, SCENES, STATE  # noqa: E402

from choicesaves import option_effects as oe  # noqa: E402
from choicesaves.asar import read_file, read_index  # noqa: E402
from choicesaves.config import load_game  # noqa: E402
from choicesaves.expression import Unknown  # noqa: E402
from choicesaves.gamefiles import load_scenes  # noqa: E402
from choicesaves.savefile import read_data  # noqa: E402

HARNESS = Path(__file__).with_name("game.js")
KINDS = {oe.CHOICE: "choice", oe.INPUT_TEXT: "input_text", oe.INPUT_NUMBER: "input_number"}
KINDS[oe.END] = "end"
# temps that record how a choice was shown, which the walk keeps in its own way
BOOKKEEPING = {"_choiceEnds", "_fakeChoiceDepth", "choice_crc", "choice_used"}


def scripts(game, folder: Path) -> Path:
    """The game's deploy/scene.js, util.js and navigator.js, copied to `folder`."""
    folder.mkdir()
    asar = game.executable.parent / "resources/app.asar"
    index = read_index(asar)
    for name in ("scene.js", "util.js", "navigator.js"):
        (folder / name).write_bytes(read_file(asar, index[f"deploy/{name}"]))
    return folder


def same(ours, theirs) -> bool:
    """JSON equality that tells numbers from text; an Unknown of ours matches anything."""
    if isinstance(ours, Unknown):
        return True
    if isinstance(ours, bool) or isinstance(theirs, bool):
        return type(ours) is type(theirs) and ours == theirs
    if isinstance(ours, int | float) and isinstance(theirs, int | float):
        return ours == theirs
    if isinstance(ours, dict) and isinstance(theirs, dict):
        return ours.keys() == theirs.keys() and all(same(ours[k], theirs[k]) for k in ours)
    if isinstance(ours, list) and isinstance(theirs, list):
        return len(ours) == len(theirs) and all(map(same, ours, theirs))
    return type(ours) is type(theirs) and ours == theirs


def differences(ours: dict, theirs: dict, skip: set) -> list:
    keys = sorted((set(ours) | set(theirs)) - skip)
    return [
        (key, ours.get(key, "-"), theirs.get(key, "-"))
        for key in keys
        if (key in ours) != (key in theirs) or (key in ours and not same(ours[key], theirs[key]))
    ]


def walks(scenes: dict, save: dict):
    """The page walk's (stop, state) and each option's (stop, state, pick), by line."""
    home = oe.read_page(scenes, save).scene
    game = oe._Game(scenes)
    stats, temps = copy.deepcopy(save["stats"]), copy.deepcopy(save.get("temps") or {})
    state = oe._State(stats["sceneName"], save["lineNum"], save.get("indent", 0), temps, stats)
    oe._Walker.execute(game, state)
    page = oe._Walker(game, state, home)
    stop = page.run()
    options = {}
    if stop.kind == oe.CHOICE:
        try:
            picks = page.read_choice()
        except oe._Halt as halt:
            return (page.halted(halt), page.s), options
        for pick in picks:
            walker = oe._Walker(game, copy.deepcopy(page.s), home)
            options[pick.index + 1] = (walker.run(pick), walker.s, pick)
    return (stop, page.s), options


def check(label, stop, state, theirs, problems, counts) -> None:
    if stop.kind == oe.CANNOT:
        counts[f"ours stops: {stop.reason.split(',')[0][:60]}"] += 1
        return
    kind = KINDS[stop.kind]
    ours_at = (stop.place.scene, stop.place.line, stop.pages)
    theirs_at = (theirs.get("scene"), theirs.get("line"), theirs["pages"])
    if theirs["kind"] != kind or ours_at != theirs_at:
        problems.append(f"{label}: ours {kind} {ours_at}, game {theirs['kind']} {theirs_at}")
        return
    found = differences(state.stats, theirs["stats"], {"scene"})
    found += differences(state.temps, theirs["temps"], BOOKKEEPING)
    if found:
        problems.append(f"{label}: values differ {found[:6]}")
        return
    counts["walks agree"] += 1


def compare(label, scenes, save, folder, problems, counts) -> None:
    given = json.dumps({"scenes": scenes, "save": save})
    run = subprocess.run(
        ["node", str(HARNESS), str(folder)], input=given, capture_output=True, text=True
    )
    if run.returncode:
        problems.append(f"{label}: game.js failed: {run.stderr[:300]}")
        return
    game = json.loads(run.stdout)
    (stop, state), ours = walks(scenes, save)
    check(f"{label} page", stop, state, game["page"], problems, counts)
    if stop.kind != oe.CHOICE or game["page"]["kind"] != "choice":
        return
    for theirs in game["options"]:
        mine = ours.get(theirs["option"])
        if mine is None:
            problems.append(f"{label} option at {theirs['option']}: only the game has it")
            continue
        check(f"{label} option at {theirs['option']}", *mine[:2], theirs, problems, counts)
    shown = {option["line"] for option in game["page"]["options"]}
    for line, (_, _, pick) in ours.items():
        if pick.shown.startswith("unknown:"):
            counts["shown unknown to us"] += 1
        elif pick.shown.startswith("no:") == (line in shown):
            game_shows = line in shown
            problems.append(f"{label} option at {line}: ours {pick.shown!r}, game: {game_shows}")
        else:
            counts["shown agrees"] += 1


def test_cases():
    """(label, scenes, save, which interpreters) for the scenes of the unit tests."""

    def save(line=0, stats=None, temps=None, **more):
        temps = {"choice_reuse": "allow", "_looplimit": 1000, **(temps or {})}
        stats = {"sceneName": "s", **(stats or {})}
        return {"stats": stats, "lineNum": line, "temps": temps, **more}

    both = ("lordsofinfinity", "bloodmoney")
    test_save = read_data((FIXTURES / "testgame/remote" / STATE).read_bytes(), STATE)
    test_save["stats"]["sceneName"], test_save["lineNum"] = cases.INTRO, 0
    yield "test game", load_scenes(SCENES).scenes, test_save, both
    reuse = save(stats={"asked": 0, "left": False}, temps={"choice_used": {"2": 1, "5": 1}})
    yield "REUSE", {"s": cases.REUSE, **cases.GAME}, reuse, both
    for strength in (60, 30, 10):
        conditions = save(stats={"strength": strength})
        yield f"CONDITIONS {strength}", {"s": cases.CONDITIONS}, conditions, both
    yield "FAKE", {"s": cases.FAKE}, save(stats={"mood": 5}), both
    inside = save(2, {"mood": 5}, {"_choiceEnds": {"3": 5}, "_fakeChoiceDepth": 1}, indent=4)
    yield "FAKE inside, depth", {"s": cases.FAKE}, inside, ("lordsofinfinity",)
    inside = save(2, {"mood": 5}, {"_choiceEnds": {"3": 5}}, indent=4)
    yield "FAKE inside", {"s": cases.FAKE}, inside, ("bloodmoney",)
    scenes = {"s": cases.SCENES_AND_TEMPS, **cases.GAME, "shop": cases.SHOP}
    yield "SCENES_AND_TEMPS", scenes, save(stats={"gold": 0}), both
    yield "PAGES", {"s": cases.PAGES, **cases.GAME}, save(), both
    yield "EQUALS", {"s": cases.EQUALS}, save(stats={"count": "4", "gone": 1, "choice_x": 1}), both
    game = {"startup": cases.GAME_START, "t": "Last.\n*ending\n"}
    temps = {"_choiceEnds": {}}
    references = save(stats={"which": "gold", "target": "here"}, temps=temps, indent=0)
    yield "REFERENCES", {**game, "s": cases.REFERENCES}, references, both
    implicit = {"implicit_control_flow": True, "x": 0, "y": 0, "z": 0}
    implicit = save(stats=implicit, temps=temps, indent=0)
    yield "IMPLICIT", {**game, "s": cases.IMPLICIT}, implicit, both
    jumps = {**game, "s": cases.SCENE_JUMPS, "t": cases.T_START, "u": '*set gold &"u"\n*return\n'}
    yield "SCENE_JUMPS", jumps, save(temps=temps, indent=0), both
    yield "LOOP", {**game, "s": cases.LOOP}, save(temps=temps, indent=0), both
    achievements = {**game, "s": cases.ACHIEVEMENTS}
    yield "ACHIEVEMENTS", achievements, save(temps=temps, indent=0), both


def main() -> None:
    problems: list[str] = []
    counts: collections.Counter = collections.Counter()
    backups = Path.home() / ".local/share/choice-saves"
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for config in sorted((ROOT / "games").glob("*.json")):
            game = load_game(config)
            folders[config.stem] = scripts(game, Path(tmp, config.stem))
            scenes = load_scenes(game.executable.parent).scenes
            for path in sorted((backups / config.stem).glob(f"*/remote/{game.file_prefix}state")):
                save = read_data(path.read_bytes(), path.name)
                label = f"{config.stem} {path.parent.parent.name}"
                compare(label, scenes, save, folders[config.stem], problems, counts)
        for label, scenes, save, versions in test_cases():
            for version in versions:
                case = f"tests {label} ({version})"
                compare(case, scenes, save, folders[version], problems, counts)
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problems")
    for name, count in sorted(counts.items()):
        print(f"{count:5} {name}")


if __name__ == "__main__":
    main()
