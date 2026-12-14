import os
import sys
from pathlib import Path

import pytest

from choicesaves.gamecheck import GameCheckError, game_pids, is_running, running_executables


@pytest.fixture
def proc(tmp_path, env):
    """A fake /proc with a mix of processes."""
    root = tmp_path / "proc"
    other = tmp_path / "bin/other"
    other.parent.mkdir()
    other.write_bytes(b"other")

    def pid(n, exe=None, cmdline=b""):
        d = root / str(n)
        d.mkdir(parents=True)
        (d / "cmdline").write_bytes(cmdline)
        if exe is not None:
            os.symlink(exe, d / "exe")

    pid(1, other)
    pid(300, other, b"grep\0BloodMoney\0")  # mentions the game, is not the game
    pid(400)  # kernel thread: no exe link
    pid(500, tmp_path / "gone")  # dangling link: unreadable
    (root / "self").mkdir()
    return root, pid


def test_not_running(env, proc):
    root, _ = proc
    assert game_pids(env.exe, root) == []
    assert not is_running(env.exe, root)


def test_running_by_inode(env, proc, tmp_path):
    root, pid = proc
    # A hard link has another path but the same inode, like a bind mount in a container.
    alias = tmp_path / "container-view"
    os.link(env.exe, alias)
    pid(1234, alias)
    pid(1240, env.exe)
    assert game_pids(env.exe, root) == [1234, 1240]
    assert is_running(env.exe, root)


def test_running_after_update_deleted_exe(env, proc):
    root, pid = proc
    pid(777, Path(f"{env.exe} (deleted)"))
    assert game_pids(env.exe, root) == [777]


def test_missing_executable_is_an_error(env, proc):
    root, _ = proc
    with pytest.raises(GameCheckError, match="not found"):
        is_running(env.exe.parent / "nope", root)


def test_running_executables_checks_each_game_in_one_scan(env, proc, tmp_path):
    root, pid = proc
    stopped = tmp_path / "bin/stopped"
    stopped.write_bytes(b"stopped")
    missing = tmp_path / "bin/missing"
    pid(1240, env.exe)
    running, errors = running_executables([env.exe, stopped, missing], root)
    assert running == {env.exe}
    assert list(errors) == [missing] and "not found" in str(errors[missing])


def test_real_proc_finds_this_python():
    exe = Path(os.path.realpath(sys.executable))
    assert os.getpid() in game_pids(exe)
