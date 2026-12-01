import pytest
from conftest import asar_bytes, make_asar, tree_snapshot

from choicesaves.asar import AsarEntry, AsarError, read_file, read_index


def test_literal_header_layout(tmp_path):
    """A header written byte by byte, independent of the test helper."""
    index = b'{"files":{"a.txt":{"size":2,"offset":"0"}}}'
    assert len(index) == 43  # padded to 44; payload 4 + 44 = 48; header pickle 52
    head = bytes.fromhex("0400000034000000300000002b000000")
    path = tmp_path / "app.asar"
    path.write_bytes(head + index + b"\0" + b"hi")

    entries = read_index(path)
    assert entries == {"a.txt": AsarEntry(path="a.txt", size=2, start=60, unpacked=False)}
    assert read_file(path, entries["a.txt"]) == b"hi"


def test_nested_packed_and_unpacked_files(tmp_path):
    path = make_asar(
        tmp_path / "app.asar",
        {
            "deploy/scenes/startup.txt": b"*title Test\n",
            "deploy/scenes/ch1.txt": b"Chapter one.",
            "deploy/index.html": b"<html>",
            "node_modules/lib/native.node": b"\x7fELF",
            "empty.txt": b"",
        },
        unpacked=["node_modules/lib/native.node"],
        links={"deploy/latest": "deploy/scenes"},
    )
    entries = read_index(path)

    assert list(entries) == sorted(
        [
            "deploy/index.html",
            "deploy/scenes/ch1.txt",
            "deploy/scenes/startup.txt",
            "empty.txt",
            "node_modules/lib/native.node",
        ]
    )
    assert entries["node_modules/lib/native.node"].unpacked
    assert entries["node_modules/lib/native.node"].start is None
    assert read_file(path, entries["deploy/scenes/startup.txt"]) == b"*title Test\n"
    assert read_file(path, entries["deploy/scenes/ch1.txt"]) == b"Chapter one."
    assert read_file(path, entries["empty.txt"]) == b""
    assert read_file(path, entries["node_modules/lib/native.node"]) == b"\x7fELF"


def test_extra_entry_keys_are_ignored(tmp_path):
    index = {
        "files": {
            "run.sh": {"size": 3, "offset": "0", "executable": True, "integrity": {"hash": "x"}}
        }
    }
    path = tmp_path / "app.asar"
    path.write_bytes(asar_bytes(index, b"abc"))
    assert read_file(path, read_index(path)["run.sh"]) == b"abc"


def test_reading_changes_nothing(tmp_path):
    root = tmp_path / "resources"
    path = make_asar(
        root / "app.asar",
        {"deploy/scenes/startup.txt": b"x", "lib/a.node": b"y"},
        unpacked=["lib/a.node"],
    )
    before = tree_snapshot(root)
    for entry in read_index(path).values():
        read_file(path, entry)
    assert tree_snapshot(root) == before


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"\x04\x00\x00\x00", "too short"),
        (b"\x05" + b"\x00" * 15, "not an asar archive"),
        (bytes.fromhex("0400000034000000300000002b000000"), "larger than the file"),
    ],
)
def test_bad_headers(tmp_path, raw, message):
    path = tmp_path / "app.asar"
    path.write_bytes(raw)
    with pytest.raises(AsarError, match=message):
        read_index(path)


@pytest.mark.parametrize(
    ("index", "data", "message"),
    [
        ({"nofiles": {}}, b"", "no 'files' object"),
        ([1, 2], b"", "no 'files' object"),
        ({"files": {"a": {"size": 5, "offset": "0"}}}, b"abc", "past the end"),
        ({"files": {"a": {"size": 1, "offset": "-1"}}}, b"abc", "no valid offset"),
        ({"files": {"a": {"size": 1, "offset": 0}}}, b"abc", "no valid offset"),
        ({"files": {"a": {"size": -1, "offset": "0"}}}, b"abc", "no valid size"),
        ({"files": {"a": {"size": True, "offset": "0"}}}, b"abc", "no valid size"),
        ({"files": {"..": {"size": 1, "offset": "0"}}}, b"abc", "invalid name"),
        ({"files": {"a/b": {"size": 1, "offset": "0"}}}, b"abc", "invalid name"),
        ({"files": {"d": {"files": []}}}, b"", "no 'files' object"),
        ({"files": {"a": "file"}}, b"", "not an object"),
    ],
)
def test_bad_indexes(tmp_path, index, data, message):
    path = tmp_path / "app.asar"
    path.write_bytes(asar_bytes(index, data))
    with pytest.raises(AsarError, match=message):
        read_index(path)


def test_index_that_is_not_json(tmp_path):
    raw = b"{not json}"
    pad = -len(raw) % 4
    payload = 4 + len(raw) + pad
    head = (4).to_bytes(4, "little") + (payload + 4).to_bytes(4, "little")
    head += payload.to_bytes(4, "little") + len(raw).to_bytes(4, "little")
    path = tmp_path / "app.asar"
    path.write_bytes(head + raw + b"\0" * pad)
    with pytest.raises(AsarError, match="not valid JSON"):
        read_index(path)


def test_missing_archive(tmp_path):
    with pytest.raises(AsarError, match="cannot read"):
        read_index(tmp_path / "app.asar")


def test_unpacked_file_missing_or_wrong_size(tmp_path):
    path = make_asar(tmp_path / "app.asar", {"a.txt": b"abc"}, unpacked=["a.txt"])
    entry = read_index(path)["a.txt"]
    (tmp_path / "app.asar.unpacked/a.txt").write_bytes(b"abcd")
    with pytest.raises(AsarError, match="differs from the index"):
        read_file(path, entry)
    (tmp_path / "app.asar.unpacked/a.txt").unlink()
    with pytest.raises(AsarError, match="cannot read unpacked file"):
        read_file(path, entry)


def test_unpacked_symlink_out_of_the_folder_is_refused(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"abc")
    path = make_asar(tmp_path / "app.asar", {"a.txt": b"abc"}, unpacked=["a.txt"])
    entry = read_index(path)["a.txt"]
    link = tmp_path / "app.asar.unpacked/a.txt"
    link.unlink()
    link.symlink_to(secret)
    with pytest.raises(AsarError, match="leads outside"):
        read_file(path, entry)


def test_utf8_names(tmp_path):
    path = make_asar(tmp_path / "app.asar", {"scenes/café.txt": "é".encode()})
    entries = read_index(path)
    assert read_file(path, entries["scenes/café.txt"]).decode() == "é"
