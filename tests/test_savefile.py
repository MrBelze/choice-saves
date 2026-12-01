from pathlib import Path

import pytest

from choicesaves.savefile import (
    SaveFormatError,
    dump_json,
    numeric_value,
    parse_state,
    read_stat,
    split,
    with_stats,
)

REMOTE = Path(__file__).parent / "fixtures" / "testgame" / "remote"
STATE = "storePStestgamePSstate"
TEMP = "storePStestgamePSstatetemp"
PREF = "storePStestgamePSpreferredBackground"


def raw(name):
    return (REMOTE / name).read_bytes()


@pytest.mark.parametrize("name", sorted(p.name for p in REMOTE.iterdir() if "state" in p.name))
def test_state_files_roundtrip_exactly(name):
    save = parse_state(raw(name), name)
    assert save.to_bytes() == raw(name)
    assert not raw(name).endswith(b"\n")


def test_split_key_line():
    key, payload = split(raw(PREF))
    assert key == b"PStestgamePSpreferredBackground"
    assert payload == b"black"


def test_non_json_payload_is_not_a_state_save():
    with pytest.raises(SaveFormatError, match="not JSON"):
        parse_state(raw(PREF), PREF)


def test_key_must_match_file_name():
    with pytest.raises(SaveFormatError, match="does not match"):
        parse_state(raw(STATE), TEMP)


def test_missing_key_line():
    with pytest.raises(SaveFormatError, match="no storage key"):
        parse_state(b'{"stats":{}}', STATE)


def test_refuses_file_that_does_not_roundtrip():
    spaced = b"PStestgamePSstate\n" + b'{"stats": {"forceful": "20"}}'
    with pytest.raises(SaveFormatError, match="refusing to edit"):
        parse_state(spaced, STATE)


def test_with_stats_keeps_types_and_everything_else():
    save = parse_state(raw(STATE), STATE)
    edited = with_stats(save, {"forceful": 77, "mystical": 50})
    assert edited.stats["forceful"] == "77"
    assert edited.stats["mystical"] == 50
    assert save.stats["forceful"] == "20"  # original untouched
    before = dict(save.stats, forceful=None, mystical=None)
    after = dict(edited.stats, forceful=None, mystical=None)
    assert before == after
    assert list(edited.stats) == list(save.stats)  # key order kept
    assert {k: v for k, v in edited.data.items() if k != "stats"} == {
        k: v for k, v in save.data.items() if k != "stats"
    }
    out = edited.to_bytes()
    assert out.startswith(b"PStestgamePSstate\n")
    assert b'"forceful":"77"' in out and b'"mystical":50' in out
    assert parse_state(out, STATE).to_bytes() == out


def test_with_stats_float_stays_float():
    save = parse_state(b"PStestgamePSstate\n" + dump_json({"stats": {"x": 41.5}}), STATE)
    assert with_stats(save, {"x": 42}).stats["x"] == 42.0


@pytest.mark.parametrize(
    "name, value, message",
    [
        ("seen_intro", 1, "boolean"),
        ("name", 1, "not a number"),
        ("missing", 1, "not in the save"),
        ("forceful", True, "must be an integer"),
        ("forceful", 5.5, "must be an integer"),
    ],
)
def test_with_stats_refusals(name, value, message):
    save = parse_state(raw(STATE), STATE)
    with pytest.raises(SaveFormatError, match=message):
        with_stats(save, {name: value})


def test_numeric_value():
    assert numeric_value("20") == 20
    assert numeric_value(28) == 28
    assert numeric_value("41.5") == 41.5
    for bad in (True, "abc", "", None, [1]):
        with pytest.raises(SaveFormatError):
            numeric_value(bad)


def test_read_stat_is_lenient():
    assert read_stat(raw(STATE), STATE, "chapter") == "2"
    assert read_stat(raw(STATE), STATE, "nope") is None
    assert read_stat(raw(PREF), PREF, "chapter") is None
    assert read_stat(b"garbage", STATE, "chapter") is None
