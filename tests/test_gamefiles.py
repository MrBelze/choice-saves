import json
import zipfile

import pytest
from conftest import make_asar, tree_snapshot

from choicesaves.gamefiles import MAX_DEPTH, GameFilesError, load_scenes

SCENES = {
    "startup": "*title Test\n*scene_list\n\tstartup\n\t1-intro\n",
    "1-intro": "Hello.\n*finish\n",
    "choicescript_stats": "*stat_chart\n\tpercent Forceful\n",
}


def compiled(text: str) -> bytes:
    return json.dumps({"crc": 1, "lines": text.split("\n"), "labels": {}}).encode()


def write_folder(folder, scenes):
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in scenes.items():
        (folder / f"{name}.txt").write_text(text, encoding="utf-8")


def test_same_scenes_from_archives_folders_and_compiled_files(tmp_path):
    # asar, with one scene unpacked
    asar_game = tmp_path / "asar"
    make_asar(
        asar_game / "resources/app.asar",
        {f"deploy/scenes/{n}.txt": t.encode() for n, t in SCENES.items()},
        unpacked=["deploy/scenes/1-intro.txt"],
    )
    # plain folder, as in an unpacked Electron build
    folder_game = tmp_path / "folder"
    write_folder(folder_game / "resources/app/deploy/scenes", SCENES)
    # NW.js, packed and unpacked
    packed = tmp_path / "packed"
    packed.mkdir()
    with zipfile.ZipFile(packed / "package.nw", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in SCENES.items():
            archive.writestr(f"web/scenes/{name}.txt", text)
    unpacked = tmp_path / "unpacked"
    write_folder(unpacked / "package.nw/web/scenes", SCENES)
    # compiled .txt.json files only
    json_game = tmp_path / "json"
    scenes_dir = json_game / "web/scenes"
    scenes_dir.mkdir(parents=True)
    for name, text in SCENES.items():
        (scenes_dir / f"{name}.txt.json").write_bytes(compiled(text))

    results = {}
    for game in (asar_game, folder_game, packed, unpacked, json_game):
        before = tree_snapshot(game)
        results[game.name] = load_scenes(game)
        assert tree_snapshot(game) == before

    for source in results.values():
        assert source.scenes == SCENES
        assert list(source.scenes) == sorted(SCENES)
    assert results["asar"].description == f"{asar_game}/resources/app.asar (deploy/scenes/)"
    assert results["asar"].compiled == ()
    assert results["folder"].description == str(folder_game / "resources/app/deploy/scenes")
    assert "package.nw" in results["packed"].description
    assert results["unpacked"].description == str(unpacked / "package.nw/web/scenes")
    assert results["json"].compiled == tuple(sorted(SCENES))


def test_package_zip_uses_shallowest_scenes_and_prefers_text(tmp_path):
    with zipfile.ZipFile(tmp_path / "package.nw", "w") as archive:
        archive.writestr("backup/web/scenes/startup.txt", "old")
        archive.writestr("web/scenes/startup.txt.json", compiled("line 1\nline 2"))
        archive.writestr("web/scenes/ch1.txt.json", b"invalid but unused")
        archive.writestr("web/scenes/ch1.txt", "chapter")
        archive.writestr("web/scenes/sub/other.txt", "ignored")
    source = load_scenes(tmp_path)
    assert source.scenes == {"startup": "line 1\nline 2", "ch1": "chapter"}
    assert source.compiled == ("startup",)


@pytest.mark.parametrize("packed", [True, False])
def test_package_root_wins_over_loose_scenes_but_yields_to_asar(tmp_path, packed):
    write_folder(tmp_path / "scenes", {"startup": "loose"})
    package = tmp_path / "package.nw"
    if packed:
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("startup.txt", "package")
    else:
        write_folder(package, {"startup": "package"})
    assert load_scenes(tmp_path).scenes == {"startup": "package"}
    make_asar(tmp_path / "resources/app.asar", {"scenes/startup.txt": b"asar"})
    assert load_scenes(tmp_path).scenes == {"startup": "asar"}


def test_package_zip_without_startup_falls_back_to_loose_scenes(tmp_path):
    with zipfile.ZipFile(tmp_path / "package.nw", "w") as archive:
        archive.writestr("scenes/ch1.txt", "incomplete")
    write_folder(tmp_path / "scenes", {"startup": "loose"})
    assert load_scenes(tmp_path).scenes == {"startup": "loose"}


def test_broken_package_zip_is_reported(tmp_path):
    (tmp_path / "package.nw").write_bytes(b"junk")
    write_folder(tmp_path / "scenes", {"startup": "loose"})
    with pytest.raises(GameFilesError, match=r"package\.nw"):
        load_scenes(tmp_path)


def test_asar_mixes_txt_and_compiled_and_skips_other_files(tmp_path):
    make_asar(
        tmp_path / "resources/app.asar",
        {
            "deploy/scenes/startup.txt": b"start",
            "deploy/scenes/startup.txt.json": compiled("ignored, .txt wins"),
            "deploy/scenes/only.txt.json": compiled("line 1\nline 2"),
            "deploy/scenes/notes.md": b"not a scene",
            "deploy/scenes/.txt": b"no name",
            "deploy/scenes/sub/deeper.txt": b"not in the scenes folder itself",
            "deploy/index.html": b"<html>",
            "extra/old/scenes/startup.txt": b"deeper copy, not used",
        },
    )
    source = load_scenes(tmp_path)
    assert source.scenes == {"only": "line 1\nline 2", "startup": "start"}
    assert source.compiled == ("only",)


def test_asar_without_scenes_falls_back_to_a_folder(tmp_path):
    make_asar(tmp_path / "resources/app.asar", {"main.js": b"x"})
    write_folder(tmp_path / "resources/app/scenes", {"startup": "s"})
    source = load_scenes(tmp_path)
    assert source.scenes == {"startup": "s"}


def test_install_folder_that_is_itself_the_scenes_folder(tmp_path):
    write_folder(tmp_path / "mygame", {"startup": "s", "ch1": "c"})
    assert load_scenes(tmp_path / "mygame").scenes == {"ch1": "c", "startup": "s"}


def test_shallowest_scenes_folder_wins(tmp_path):
    write_folder(tmp_path / "a/b/c/scenes", {"startup": "deep"})
    write_folder(tmp_path / "z/scenes", {"startup": "shallow"})
    assert load_scenes(tmp_path).scenes == {"startup": "shallow"}


def test_folder_named_scenes_needs_a_startup_scene(tmp_path):
    write_folder(tmp_path / "scenes", {"ch1": "no startup here"})
    write_folder(tmp_path / "x/y/scenes", {"startup": "s"})
    assert load_scenes(tmp_path).scenes == {"startup": "s"}


def test_depth_limit(tmp_path):
    deep = tmp_path.joinpath(*["d"] * MAX_DEPTH, "scenes")
    write_folder(deep, {"startup": "s"})
    with pytest.raises(GameFilesError) as e:
        load_scenes(tmp_path)
    assert "resources/app.asar: not found" in str(e.value)
    assert f"within {MAX_DEPTH} levels" in str(e.value)
    write_folder(deep.parent.parent / "scenes", {"startup": "s"})
    assert load_scenes(tmp_path).scenes == {"startup": "s"}


@pytest.mark.parametrize("name", ["link", "package.nw"])
def test_symlinked_folders_are_not_followed(tmp_path, name):
    outside = tmp_path / "outside"
    write_folder(outside / "scenes", {"startup": "s"})
    game = tmp_path / "game"
    game.mkdir()
    (game / name).symlink_to(outside, target_is_directory=True)
    with pytest.raises(GameFilesError, match="no ChoiceScript scenes found"):
        load_scenes(game)


def test_missing_install_folder(tmp_path):
    with pytest.raises(GameFilesError, match="folder not found"):
        load_scenes(tmp_path / "nope")


def test_scene_that_is_not_utf8(tmp_path):
    folder = tmp_path / "scenes"
    folder.mkdir()
    (folder / "startup.txt").write_bytes(b"caf\xe9")
    with pytest.raises(GameFilesError, match="startup.txt: not UTF-8"):
        load_scenes(tmp_path)


@pytest.mark.parametrize(
    "raw", [b"{bad", json.dumps({"lines": "x"}).encode(), json.dumps([1]).encode()]
)
def test_bad_compiled_scene(tmp_path, raw):
    folder = tmp_path / "scenes"
    folder.mkdir()
    (folder / "startup.txt.json").write_bytes(raw)
    with pytest.raises(GameFilesError, match="startup.txt.json"):
        load_scenes(tmp_path)


def test_broken_asar_is_reported(tmp_path):
    (tmp_path / "resources").mkdir()
    (tmp_path / "resources/app.asar").write_bytes(b"junk")
    with pytest.raises(GameFilesError, match="too short"):
        load_scenes(tmp_path)
