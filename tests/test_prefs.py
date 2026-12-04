import stat

from choicesaves.prefs import last_game_path, read_last_game, write_last_game


def test_last_game_path_default(fake_home):
    assert last_game_path() == fake_home / ".local/state/choice-saves/last-game"


def test_last_game_path_follows_xdg_state_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    assert last_game_path() == tmp_path / "xdg/choice-saves/last-game"


def test_last_game_path_ignores_relative_xdg_state_home(fake_home, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", "relative/state")
    assert last_game_path() == fake_home / ".local/state/choice-saves/last-game"


def test_last_game_round_trip(tmp_path):
    path = tmp_path / "state/choice-saves/last-game"
    assert read_last_game(path) is None
    write_last_game(path, "wayhaven2")
    assert read_last_game(path) == "wayhaven2"
    assert stat.S_IMODE(path.stat().st_mode) == 0o644
    write_last_game(path, "bloodmoney")
    assert read_last_game(path) == "bloodmoney"


def test_unreadable_last_game_is_none(tmp_path):
    empty = tmp_path / "empty"
    empty.write_text("\n")
    binary = tmp_path / "binary"
    binary.write_bytes(b"\xff\xfe")
    folder = tmp_path / "folder"
    folder.mkdir()
    assert [read_last_game(p) for p in (empty, binary, folder)] == [None, None, None]
