import json
from datetime import datetime

import pytest

from choicesaves import config
from choicesaves.backups import create_backup, scan_backups
from choicesaves.config import ConfigError, load_game, load_games

NOW = datetime(2026, 11, 28, 12, 0, 0)


def write(tmp_path, data, name="testgame.json"):
    p = tmp_path / name
    p.write_text(json.dumps(data) if not isinstance(data, str) else data)
    return p


def valid():
    return {
        "name": "Test Game",
        "save_dir": "~/saves/remote",
        "file_prefix": "storePStestPS",
        "executable": "/opt/test/Test",
        "main_save": "state",
        "edit_saves": ["state", "statetemp"],
        "chapter_stat": "chapter",
        "stats": [{"name": "strength", "min": 0, "max": 100}],
    }


def test_bundled_configs_load_sorted_by_id():
    assert [g.id for g in load_games()] == ["bloodmoney", "wayhaven1", "wayhaven2", "wayhaven3"]


def test_games_sorted_by_file_name_not_display_name(tmp_path):
    write(tmp_path, {**valid(), "name": "Zebra"}, name="a.json")
    write(tmp_path, {**valid(), "name": "Aardvark"}, name="b.json")
    assert [g.id for g in load_games(tmp_path)] == ["a", "b"]


def bundled(game_id):
    return next(g for g in load_games() if g.id == game_id)


def test_bloodmoney_config_loads(fake_home):
    g = bundled("bloodmoney")
    assert g.name == "Blood Money"
    assert g.save_dir == fake_home / ".local/share/Steam/userdata/<account id>/886180/remote"
    assert g.executable.name == "BloodMoney"
    assert g.file_name("state") == "storePSbloodmoneyPSstate"
    assert g.main_save == "state"
    assert g.edit_saves == ("state", "statetemp")
    assert len(g.stats) == 19
    assert all((s.min, s.max) == (0, 100) for s in g.stats)
    assert g.stat("aleixi").label == "Aleixi"


def test_wayhaven_config_loads(fake_home):
    g = bundled("wayhaven1")
    assert g.name == "Wayhaven Chronicles: Book One"
    assert g.save_dir == fake_home / ".local/share/Steam/userdata/<account id>/800600/remote"
    assert g.executable.name == "WayhavenChroniclesBookOne"
    assert g.file_name("state") == "storePSwayhaven1PSstate"
    assert g.main_save == "state"
    assert g.edit_saves == ("state", "statetemp")
    assert g.chapter_stat == "sceneName"
    assert [(s.name, s.min, s.max) for s in g.stats] == [
        ("people", 0, 100),
        ("combat", 0, 100),
        ("science", 0, 100),
        ("deduction", 0, 100),
        ("mayor", 0, 3),
        ("captainr", 0, 4),
        ("teamunity", 0, 100),
        ("adamr", 0, 11),
        ("nater", 0, 9),
        ("felixr", 0, 9),
        ("masonr", 0, 8),
        ("adamf", 0, 19),
        ("natef", 0, 25),
        ("felixf", 0, 24),
        ("masonf", 0, 19),
    ]
    assert g.stat("people").label == "People"
    assert g.stat("teamunity").label == "Team Unity"
    assert g.stat("adamr").label == "Ava du Mortain Flirt"
    assert g.stat("masonf").label == "Morgan Friend"
    assert all(s.group is None for s in g.stats)


def test_wayhaven2_config_loads(fake_home):
    g = bundled("wayhaven2")
    assert g.imports_from == "wayhaven1"
    assert g.name == "Wayhaven Chronicles: Book Two"
    assert g.save_dir == fake_home / ".local/share/Steam/userdata/<account id>/1233950/remote"
    assert g.executable.name == "WayhavenChroniclesBookTwo"
    assert g.file_name("state") == "storePSwayhaven2PSstate"
    assert g.main_save == "state"
    assert g.edit_saves == ("state", "statetemp")
    assert g.chapter_stat == "sceneName"
    assert [(s.group, s.name, s.min, s.max) for s in g.stats] == [
        ("Flirt", "adamr", 0, 11),
        ("Flirt", "felixr", 0, 9),
        ("Flirt", "masonr", 0, 8),
        ("Flirt", "nater", 0, 9),
        ("Friend", "adamf", 0, 33),
        ("Friend", "felixf", 0, 41),
        ("Friend", "masonf", 0, 37),
        ("Friend", "natef", 0, 39),
        ("Relations", "agency", 0, 7),
        ("Relations", "bobbynewr", 0, 8),
        ("Relations", "captainr", -1, 7),
        ("Relations", "mayor", 0, 6),
        ("Relations", "motherr", 0, 4),
        ("Relations", "mothernewr", 0, 100),
        ("Relations", "verdar", 0, 5),
        ("Skills", "combat", 0, 100),
        ("Skills", "deduction", 0, 100),
        ("Skills", "people", 0, 100),
        ("Skills", "science", 0, 100),
        ("Team", "teamplayer", 0, 100),
        ("Team", "teamunity", 0, 100),
    ]
    keys = [(s.group.lower(), s.label.lower()) for s in g.stats]
    assert keys == sorted(keys)
    assert g.stat("agency").label == "Agency"
    assert g.stat("mayor").label == "Mayor"
    assert g.stat("mothernewr").label == "Mother (Current)"
    assert g.stat("deduction").label == "Deduction/Know"
    assert g.stat("adamr").label == "Ava du Mortain Flirt"


def test_wayhaven3_config_loads(fake_home):
    g = bundled("wayhaven3")
    assert g.imports_from == "wayhaven2"
    assert g.name == "Wayhaven Chronicles: Book Three"
    assert g.save_dir == fake_home / ".local/share/Steam/userdata/<account id>/2120320/remote"
    assert g.executable.name == "WayhavenChronicles3"
    assert g.file_name("state") == "storePSwayhaven3PSstate"
    assert g.main_save == "state"
    assert g.edit_saves == ("state", "statetemp")
    assert g.chapter_stat == "sceneName"
    assert [(s.group, s.name, s.min, s.max) for s in g.stats] == [
        ("Defence", "scombat", 0, 101),
        ("Defence", "sresearch", 0, 100),
        ("Flirt", "adamr", 0, 11),
        ("Flirt", "felixr", 0, 9),
        ("Flirt", "masonr", 0, 8),
        ("Flirt", "nater", 0, 10),
        ("Friend", "adamf", 0, 45),
        ("Friend", "felixf", 0, 55),
        ("Friend", "masonf", 0, 45),
        ("Friend", "natef", 0, 54),
        ("Personality", "abold", 0, 100),
        ("Personality", "bold", 0, 100),
        ("Personality", "bybook", 0, 100),
        ("Personality", "charming", 0, 100),
        ("Personality", "easygoing", 0, 100),
        ("Personality", "friendly", 0, 100),
        ("Personality", "heart", 0, 100),
        ("Personality", "impulsive", 0, 100),
        ("Personality", "instinct", 0, 100),
        ("Personality", "leadership", 0, 100),
        ("Personality", "nbold", 0, 100),
        ("Personality", "optimist", 0, 100),
        ("Personality", "persuasion", 0, 100),
        ("Personality", "sarcastic", 0, 100),
        ("Personality", "unquestioning", 0, 100),
        ("Relations", "agency", 0, 10),
        ("Relations", "bobbynewr", 0, 17),
        ("Relations", "captainr", -1, 11),
        ("Relations", "mayor", 0, 12),
        ("Relations", "motherr", 0, 4),
        ("Relations", "mothernewr", 0, 100),
        ("Relations", "sin", 0, 7),
        ("Relations", "verdar", 0, 5),
        ("Romance", "adamrom", 0, 32),
        ("Romance", "bobrp", 0, 4),
        ("Romance", "naterom", 0, 33),
        ("Skills", "combat", 0, 100),
        ("Skills", "deduction", 0, 100),
        ("Skills", "people", 0, 100),
        ("Skills", "science", 0, 100),
        ("Team", "teamplayer", 0, 100),
        ("Team", "teamunity", 0, 100),
    ]
    keys = [(s.group.lower(), s.label.lower()) for s in g.stats]
    assert keys == sorted(keys)
    assert g.stat("agency").label == "Agency"
    assert g.stat("bobbynewr").label == "Bobby"
    assert g.stat("mothernewr").label == "Mother (Current)"
    assert g.stat("people").label == "People/Psychology"
    assert g.stat("natef").label == "Natalie Sewell Friend"


def test_valid_config_expands_home(tmp_path, fake_home):
    g = load_game(write(tmp_path, valid()))
    assert g.id == "testgame"
    assert g.save_dir == fake_home / "saves/remote"
    assert g.chapter_stat == "chapter"


def test_imports_from_optional(tmp_path):
    data = valid()
    assert load_game(write(tmp_path, data)).imports_from is None
    data["imports_from"] = "book1"
    assert load_game(write(tmp_path, data)).imports_from == "book1"


def test_chapter_stat_optional(tmp_path):
    data = valid()
    del data["chapter_stat"]
    assert load_game(write(tmp_path, data)).chapter_stat is None


def test_stat_label_optional(tmp_path):
    data = valid()
    data["stats"].append({"name": "teamunity", "label": "Team Unity", "min": 0, "max": 100})
    g = load_game(write(tmp_path, data))
    assert g.stat("teamunity").label == "Team Unity"
    assert g.stat("strength").label == "Strength"


def test_stat_group_optional(tmp_path):
    data = valid()
    data["stats"] += [
        {"name": "charm", "group": "Social", "min": 0, "max": 100},
        {"name": "wit", "group": "Social", "min": 0, "max": 100},
        {"name": "speed", "min": 0, "max": 100},
    ]
    g = load_game(write(tmp_path, data))
    assert [s.group for s in g.stats] == [None, "Social", "Social", None]


def split_group(d):
    d["stats"] = [
        {"name": "a", "group": "One", "min": 0, "max": 1},
        {"name": "b", "group": "Two", "min": 0, "max": 1},
        {"name": "c", "group": "One", "min": 0, "max": 1},
    ]


def split_group_by_ungrouped(d):
    d["stats"] = [
        {"name": "a", "group": "One", "min": 0, "max": 1},
        {"name": "b", "min": 0, "max": 1},
        {"name": "c", "group": "One", "min": 0, "max": 1},
    ]


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.pop("save_dir"), "missing fields: save_dir"),
        (lambda d: d.update(extra=1), "unknown fields: extra"),
        (lambda d: d.update(file_prefix=""), "'file_prefix' must be a non-empty string"),
        (lambda d: d.update(save_dir="relative/path"), "absolute path"),
        (lambda d: d.update(edit_saves=[]), "'edit_saves' must be a non-empty list"),
        (lambda d: d.update(edit_saves=["state", "state"]), "duplicates"),
        (lambda d: d.update(main_save="other"), "'main_save' must be one of"),
        (lambda d: d.update(stats=[]), "'stats' must be a non-empty list"),
        (lambda d: d["stats"].append({"name": "strength", "min": 0, "max": 5}), "duplicate stat"),
        (lambda d: d["stats"][0].update(min=10, max=5), "greater than"),
        (lambda d: d["stats"][0].update(min=True), "must be an integer"),
        (lambda d: d["stats"][0].update(max="100"), "must be an integer"),
        (lambda d: d["stats"][0].pop("max"), "fields name, min, max and optionally label"),
        (lambda d: d["stats"][0].update(extra=1), "fields name, min, max and optionally label"),
        (lambda d: d["stats"][0].update(label=""), "'label' must be a non-empty string"),
        (lambda d: d["stats"][0].update(label=" "), "'label' must be a non-empty string"),
        (lambda d: d["stats"][0].update(label=5), "'label' must be a non-empty string"),
        (lambda d: d["stats"][0].update(group=""), "'group' must be a non-empty string"),
        (lambda d: d["stats"][0].update(group=" "), "'group' must be a non-empty string"),
        (lambda d: d["stats"][0].update(group=None), "'group' must be a non-empty string"),
        (lambda d: d.update(imports_from="Book One"), "'imports_from' must be a game id"),
        (lambda d: d.update(imports_from=""), "'imports_from' must be a game id"),
        (lambda d: d.update(imports_from="testgame"), "cannot name the game itself"),
        (split_group, r"stats\[2\]: stats in group 'One' must be listed together"),
        (split_group_by_ungrouped, r"stats\[2\]: stats in group 'One' must be listed together"),
    ],
)
def test_invalid_config_rejected(tmp_path, change, message):
    data = valid()
    change(data)
    with pytest.raises(ConfigError, match=message):
        load_game(write(tmp_path, data))


def test_bad_json_rejected(tmp_path):
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_game(write(tmp_path, "{not json"))


def test_non_utf8_config_rejected(tmp_path):
    p = tmp_path / "testgame.json"
    p.write_bytes(b'{"name": "Caf\xe9"}')
    with pytest.raises(ConfigError, match="cannot read"):
        load_game(p)


def test_bad_file_name_rejected(tmp_path):
    with pytest.raises(ConfigError, match="file name"):
        load_game(write(tmp_path, valid(), name="Bad Name.json"))


def test_no_configs(tmp_path):
    with pytest.raises(ConfigError, match="no game config"):
        load_games(tmp_path)


def test_installed_games_keeps_only_games_with_an_executable(tmp_path, fake_home):
    for game_id in ("a", "b", "c"):
        data = {**valid(), "executable": f"~/games/{game_id}/Game"}
        write(tmp_path, data, name=f"{game_id}.json")
    for game_id in ("a", "c"):
        exe = fake_home / f"games/{game_id}/Game"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"\x7fELF fake")
    (fake_home / "games/b/Game").mkdir(parents=True)  # a folder, not the executable
    assert [g.id for g in config.installed_games(load_games(tmp_path))] == ["a", "c"]


def test_installed_games_none_installed(tmp_path):
    write(tmp_path, {**valid(), "executable": str(tmp_path / "missing/Game")})
    assert config.installed_games(load_games(tmp_path)) == []


NEW_ROOT = ".local/share/choice-saves"
OLD_ROOT = ".local/share/cog-saves"


def test_backup_root_is_the_new_folder_when_neither_exists(fake_home):
    assert config.backup_root() == fake_home / NEW_ROOT
    assert not (fake_home / NEW_ROOT).exists()


def test_backup_root_falls_back_to_the_old_folder(fake_home):
    (fake_home / OLD_ROOT / "testgame").mkdir(parents=True)
    assert config.backup_root() == fake_home / OLD_ROOT


def test_backup_root_new_folder_wins_once_it_exists(fake_home):
    (fake_home / NEW_ROOT).mkdir(parents=True)
    assert config.backup_root() == fake_home / NEW_ROOT
    (fake_home / OLD_ROOT).mkdir(parents=True)
    assert config.backup_root() == fake_home / NEW_ROOT


def test_backup_root_ignores_an_old_file(fake_home):
    (fake_home / OLD_ROOT).parent.mkdir(parents=True)
    (fake_home / OLD_ROOT).write_text("not a folder")
    assert config.backup_root() == fake_home / NEW_ROOT


def test_backups_made_before_the_rename_are_listed(fake_home, env):
    """A backup in the old folder is found, and a new backup joins it there."""
    old = create_backup(env.game, label="before", root=fake_home / OLD_ROOT, now=NOW)
    assert config.backup_root() == fake_home / OLD_ROOT
    new = create_backup(env.game, label="after")
    assert new.path.parent.parent == fake_home / OLD_ROOT
    assert [b.label for b in scan_backups(env.game).backups] == ["after", "before"]
    assert old.path.is_dir()
    assert not (fake_home / NEW_ROOT).exists()
