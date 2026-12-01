import json
from datetime import datetime

import pytest
from conftest import PREFIX, snapshot

from choicesaves.backups import create_backup, read_save_dir, scan_backups, verify_backup
from choicesaves.editor import EditError, create_edited_backup, load_for_edit
from choicesaves.savefile import dump_json, parse_state

STATE = PREFIX + "state"
TEMP = PREFIX + "statetemp"
EDITED = (STATE, TEMP)


@pytest.fixture
def source(env):
    return create_backup(env.game, label="source", root=env.root, now=datetime(2026, 1, 1))


def stats(backup, name):
    return parse_state(verify_backup(backup)[name][0], name).stats


def edit(env, backup, values, label="", **kw):
    return create_edited_backup(
        env.game, backup, values, label, root=env.root, now=datetime(2026, 1, 2), **kw
    )


def test_load_shows_main_save_values(env, source):
    view = load_for_edit(env.game, source)
    rows = {r.spec.name: r for r in view.rows}
    assert [r.spec.name for r in view.rows] == [
        "forceful",
        "devious",
        "mystical",
        "health",
        "otavia",
    ]
    assert rows["forceful"].value == 20 and rows["forceful"].others == {}
    assert rows["mystical"].value == 35 and rows["mystical"].others == {"statetemp": 41}
    assert rows["health"].value == 54
    assert all(r.editable for r in view.rows)
    assert view.missing == []


def test_edit_creates_new_backup_and_keeps_types(env, source):
    save_before = snapshot(env.save_dir)
    source_before = snapshot(source.files_dir)
    result = edit(env, source, {"forceful": 77, "health": 60}, label="check3")

    assert result.kind == "edited"
    assert result.label == "check3"
    assert result.source == source.id
    assert result.changes == {"forceful": ["20", "77"], "health": [54, 60]}
    for name in EDITED:
        s = stats(result, name)
        assert s["forceful"] == "77"
        assert s["health"] == 60
    assert snapshot(source.files_dir) == source_before
    assert snapshot(env.save_dir) == save_before  # the real save folder is never written
    meta = json.loads((result.path / "backup.json").read_text())
    assert meta["changes"]["forceful"] == ["20", "77"]


def test_only_edited_files_and_stats_change(env, source):
    result = edit(env, source, {"forceful": 77})
    old, new = verify_backup(source), verify_backup(result)
    assert old.keys() == new.keys()
    for name in old:
        if name in EDITED:
            a = parse_state(old[name][0], name)
            b = parse_state(new[name][0], name)
            assert {k: v for k, v in a.stats.items() if k != "forceful"} == {
                k: v for k, v in b.stats.items() if k != "forceful"
            }
            assert {k: v for k, v in a.data.items() if k != "stats"} == {
                k: v for k, v in b.data.items() if k != "stats"
            }
            assert new[name][1] == old[name][1]  # mode kept
        else:
            assert new[name] == old[name]  # restart point, checkpoint, setting: byte-identical


def test_unchanged_value_is_not_written(env, source):
    # mystical shows 35 (state); statetemp has 41. Leaving 35 must not touch statetemp.
    result = edit(env, source, {"mystical": 35, "forceful": 21})
    assert result.changes == {"forceful": ["20", "21"]}
    assert stats(result, TEMP)["mystical"] == 41
    assert stats(result, STATE)["mystical"] == 35


def test_changed_value_written_to_both_files(env, source):
    result = edit(env, source, {"mystical": 50})
    assert stats(result, STATE)["mystical"] == 50
    assert stats(result, TEMP)["mystical"] == 50


def test_default_label(env, source):
    assert edit(env, source, {"forceful": 30}).label == f"edited from {source.describe()}"


@pytest.mark.parametrize(
    "values, message",
    [
        ({"forceful": 101}, "outside 0 to 100"),
        ({"forceful": -1}, "outside 0 to 100"),
        ({"forceful": True}, "whole number"),
        ({"forceful": 5.5}, "whole number"),
        ({"forceful": "50"}, "whole number"),
        ({"chapter": 3}, "not an editable stat"),
        ({"forceful": 20}, "no stat was changed"),
        ({}, "no stat was changed"),
    ],
)
def test_refused_edits(env, source, values, message):
    with pytest.raises(EditError, match=message):
        edit(env, source, values)
    assert [b.id for b in scan_backups(env.game, env.root).backups] == [source.id]


def custom_backup(env, change_state):
    files = read_save_dir(env.game)
    data, mode = files[STATE]
    save = parse_state(data, STATE)
    change_state(save.data)
    files[STATE] = (save.key + b"\n" + dump_json(save.data), mode)
    return create_backup(env.game, files=files, root=env.root, now=datetime(2026, 1, 1, 1))


def test_non_numeric_stat_not_editable(env):
    b = custom_backup(env, lambda d: d["stats"].update(otavia=True))
    rows = {r.spec.name: r for r in load_for_edit(env.game, b).rows}
    assert not rows["otavia"].editable and "boolean" in rows["otavia"].problem
    with pytest.raises(EditError, match="cannot be edited"):
        edit(env, b, {"otavia": 50})
    edit(env, b, {"forceful": 50})  # other stats still editable


def test_stat_missing_from_a_file_not_editable(env):
    b = custom_backup(env, lambda d: d["stats"].pop("devious"))
    rows = {r.spec.name: r for r in load_for_edit(env.game, b).rows}
    assert "not in the save" in rows["devious"].problem


def test_file_that_does_not_roundtrip_is_refused(env):
    files = read_save_dir(env.game)
    data, mode = files[TEMP]
    files[TEMP] = (data.replace(b'"version":12', b'"version": 12'), mode)
    b = create_backup(env.game, files=files, root=env.root, now=datetime(2026, 1, 1, 1))
    with pytest.raises(EditError, match="refusing to edit"):
        load_for_edit(env.game, b)


def test_damaged_source_refused(env, source):
    (source.files_dir / STATE).write_bytes(b"corrupt")
    with pytest.raises(EditError, match="damaged"):
        edit(env, source, {"forceful": 50})


def test_missing_statetemp_edits_state_only(env):
    files = read_save_dir(env.game)
    del files[TEMP]
    b = create_backup(env.game, files=files, root=env.root, now=datetime(2026, 1, 1, 1))
    view = load_for_edit(env.game, b)
    assert view.missing == ["statetemp"]
    result = edit(env, b, {"forceful": 50})
    assert TEMP not in verify_backup(result)
    assert stats(result, STATE)["forceful"] == "50"


def test_missing_main_save_refused(env):
    files = read_save_dir(env.game)
    del files[STATE]
    b = create_backup(env.game, files=files, root=env.root, now=datetime(2026, 1, 1, 1))
    with pytest.raises(EditError, match="no 'state' save"):
        load_for_edit(env.game, b)
