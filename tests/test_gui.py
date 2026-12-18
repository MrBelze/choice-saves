"""Smoke tests that drive the real Tk window with synthetic saves. Skipped without a display."""

import gc
import os
import re
import select
import shutil
import subprocess
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import replace
from datetime import date, datetime
from tkinter import ttk

import pytest
from conftest import PREFIX, SCENES, page, run_game, snapshot

from choicesaves import backup_list, backups, config, current_page, gui, statcli, stats_window
from choicesaves.backups import BackupError, create_backup, scan_backups, verify_backup
from choicesaves.dialogs import ConfirmationDialog
from choicesaves.gui import App
from choicesaves.gui_common import chapter_description, chapter_text, descendants
from choicesaves.text_viewer import TextViewer


@pytest.fixture(scope="module", autouse=True)
def nested_display():
    """Run these tests in a nested X server (Xephyr) that has no window manager.

    On the desktop's own display, another window can take the focus at any moment. Tk then
    drops the keys a test sends and sends FocusOut, which saves a Label draft
    (docs/evidence/T105-focus-tests.md). Without Xephyr, or without a display to show its
    window on, the tests use $DISPLAY.
    """
    xephyr = shutil.which("Xephyr")
    if xephyr is None or not os.environ.get("DISPLAY"):
        yield
        return
    read, write = os.pipe()
    server = subprocess.Popen(
        [xephyr, "-displayfd", str(write), "-screen", "1280x800", "-noreset", "-nolisten", "tcp"],
        pass_fds=[write],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.close(write)
    try:
        with os.fdopen(read) as ready_pipe:
            # Xephyr writes its display number once it accepts clients.
            ready = select.select([ready_pipe], [], [], 10)[0]
            number = ready_pipe.readline().strip() if ready else ""
        if not number:
            pytest.fail(f"Xephyr did not start (exit status {server.poll()})")
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DISPLAY", f":{number}")
            yield
    finally:
        server.terminate()
        server.wait()


@pytest.fixture
def last_game_file(tmp_path):
    return tmp_path / "state/last-game"


@pytest.fixture
def make_app(env, tmp_path, last_game_file):
    """Build the window for a list of games (default: the test game), dialogs replaced."""
    try:
        root = tk.Tk()
    except tk.TclError as e:
        pytest.skip(f"no display: {e}")
    root.withdraw()
    proc = tmp_path / "proc"
    proc.mkdir()
    made = []

    def make(games=None):
        a = App(
            root,
            games or [env.game],
            backup_root=env.root,
            proc_root=proc,
            last_game_file=last_game_file,
            games_dir=tmp_path / "games",
        )
        a.calls = []
        a.answers = {"delete": True}
        a.confirm_restore = lambda backup, reason: (
            a.calls.append(("restore", backup, reason)) or a.answers.get("restore", False)
        )
        a.confirm_delete = lambda backup: a.calls.append(("delete", backup)) or a.answers["delete"]
        a.error = lambda title, msg: a.calls.append(("error", title, msg))
        a.open_path = lambda path: a.calls.append(("open", path))
        a.proc = proc
        made.append(a)
        return a

    yield make
    if root.tk.call("info", "commands", "."):  # a test may have closed the window
        for a in made:
            if a._poll_id:
                root.after_cancel(a._poll_id)
        root.destroy()


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def two_games(env):
    other = replace(
        env.game,
        id="other",
        name="Other Game",
        executable=env.exe.with_name("OtherGame"),
        save_dir=env.save_dir.with_name("other"),
    )
    shutil.copy2(env.exe, other.executable)
    shutil.copytree(env.save_dir, other.save_dir)
    return [env.game, other]


@pytest.fixture
def clipboard(monkeypatch):
    """What the app copies, kept from the desktop's clipboard."""
    copied = []
    monkeypatch.setattr(tk.Misc, "clipboard_clear", lambda self: copied.clear())
    monkeypatch.setattr(tk.Misc, "clipboard_append", lambda self, data: copied.append(data))
    return copied


def log_text(app):
    return app.log.text.get("1.0", "end-1c")


def rows(app):
    return [app.tree.item(i, "values") for i in app.tree.get_children()]


def toplevels(app):
    return [w for w in app.root.winfo_children() if isinstance(w, tk.Toplevel)]


@pytest.mark.parametrize("sizes", [[256, 64, 32], []], ids=["default-icons", "missing-icons"])
def test_main_starts_with_or_without_window_icons(env, tmp_path, monkeypatch, sizes):
    icon_calls = []
    roots = []

    class TestRoot(tk.Tk):
        def __init__(self, **kwargs):
            try:
                super().__init__(**kwargs)
            except tk.TclError as e:
                pytest.skip(f"no display: {e}")
            self.withdraw()

        def iconphoto(self, default, *images):
            super().iconphoto(default, *images)
            icon_calls.append((default, [image.width() for image in images]))

        def mainloop(self):
            roots.append(self)

    monkeypatch.setattr(tk, "Tk", TestRoot)
    # A failed start would otherwise wait for a click on its error box.
    monkeypatch.setattr(gui.messagebox, "showerror", lambda *args: pytest.fail(str(args)))
    if not sizes:
        monkeypatch.setattr(gui, "ICON_DIR", tmp_path)
    assert gui.main(["--games-dir", str(tmp_path / "games")]) == 0
    (root,) = roots
    try:
        assert icon_calls == ([(True, sizes)] if sizes else [])
        assert root.winfo_class() == "Choicesaves"
        (heading,) = (
            w for w in descendants(root) if isinstance(w, ttk.Label) and w.cget("text") == "Games"
        )
        image = heading.cget("image")
        if sizes:
            assert root.tk.call("image", "width", image[0]) == 32
        else:
            assert not image
    finally:
        for callback in root.tk.call("after", "info"):
            root.after_cancel(callback)
        root.destroy()


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("11", "11"),
        ("chaptereleven", "11"),
        ("chapseven", "7"),
        ("chap_1", "1"),
        ("chaptertwentyone", "21"),
        ("prologue", "prologue"),
        ("startup", "startup"),
        ("replay", "replay"),
        ("estate_management", "estate_management"),
        ("chapterhouse", "chapterhouse"),
    ],
)
def test_chapter_numbers_and_scene_names(env, raw, shown):
    backup = replace(create_backup(env.game, root=env.root), chapter=raw)
    assert chapter_text(backup) == shown
    assert chapter_description(backup) == (f"Chapter {shown}" if shown.isdigit() else shown)


def test_chapter_display_in_list_and_panel_leaves_raw_metadata_alone(env, app):
    for scene, display, description in (
        ("chaptereleven", "11", "Chapter 11"),
        ("estate_management", "estate_management", "estate_management"),
    ):
        b = create_backup(env.game, root=env.root, files=page(scene))
        app.refresh(select=b.id)
        assert app.tree.set(b.id, "chapter") == display
        assert f" · {description} · " in app.backup_info.cget("text")
        assert app.selected().chapter == scene


def test_backup_dates_roll_over_at_midnight_without_losing_seconds(env, app, monkeypatch):
    today = date(2025, 12, 31)

    class Calendar(date):
        @classmethod
        def today(cls):
            return today

    monkeypatch.setattr(backup_list, "date", Calendar)
    backup = create_backup(env.game, root=env.root, now=datetime(2025, 12, 31, 23, 59, 58))
    app.refresh(select=backup.id)
    assert app.tree.set(backup.id, "date") == "Today 23:59:58"
    today = date(2026, 1, 1)
    poll_once(app)
    assert app.tree.set(backup.id, "date") == "Yesterday 23:59:58"
    today = date(2026, 1, 2)
    poll_once(app)
    assert app.tree.set(backup.id, "date") == "2025-12-31 23:59:58"
    assert app.selected().when == "2025-12-31 23:59:58"


def test_lists_backups_newest_first_with_all_live_matches(env, app):
    create_backup(env.game, label="old", root=env.root, now=datetime(2026, 1, 1, 9, 0))
    create_backup(env.game, label="new", root=env.root, now=datetime(2026, 1, 2, 9, 0))
    app.refresh()
    assert rows(app) == [
        ("2026-01-02 09:00:00", "new", "2", "Manual", "Live"),
        ("2026-01-01 09:00:00", "old", "2", "Manual", "Live"),
    ]
    assert app.game_statuses[0].cget("text") == "Not running"


def poll_once(app):
    app.root.after_cancel(app._poll_id)
    app._poll()


def test_live_match_follows_restore_then_same_size_change(env, app):
    target = create_backup(env.game, root=env.root)
    path = env.save_dir / (PREFIX + "state")
    path.write_bytes(b"PStestgamePSstate\n{}")
    other = create_backup(env.game, root=env.root)
    app.refresh(select=target.id)
    assert app.tree.set(other.id, "live") == "Live"
    assert app.tree.set(target.id, "live") == ""

    app.on_restore()
    assert app.tree.set(target.id, "live") == "Live"
    assert app.tree.set(other.id, "live") == ""

    original = path.read_bytes()
    times = path.stat()
    path.write_bytes(b"X" + original[1:])
    os.utime(path, ns=(times.st_atime_ns, times.st_mtime_ns))
    poll_once(app)
    assert all(app.tree.set(i, "live") == "" for i in (other.id, target.id))
    assert app.tree.selection() == (target.id,)
    assert "Restored" in log_text(app)


@pytest.mark.parametrize("failure", ["missing", "unreadable"])
def test_live_match_recovers_after_save_folder_error(env, app, failure, monkeypatch):
    b = create_backup(env.game, root=env.root)
    app.refresh(select=b.id)
    assert app.tree.set(b.id, "live") == "Live"
    with monkeypatch.context() as patch:
        if failure == "missing":
            moved = env.save_dir.rename(env.save_dir.with_name("away"))
        else:

            def denied(game):
                raise PermissionError("not readable")

            patch.setattr(gui, "read_save_dir", denied)
        poll_once(app)
        assert app.tree.set(b.id, "live") == ""
        if failure == "missing":
            moved.rename(env.save_dir)
    poll_once(app)
    assert app.tree.set(b.id, "live") == "Live"
    assert app.calls == []


def start_game(env, app):
    run_game(app.proc, env.exe, 99)


def play_page(env, n):
    """Write the save the game writes after a choice on page n."""
    for name, (data, _) in page(n).items():
        (env.save_dir / name).write_bytes(data)


def auto_ids(env):
    return [b.id for b in scan_backups(env.game, env.root).backups if b.kind == "auto"]


@pytest.fixture
def clock(monkeypatch):
    """Give each auto backup its own minute, so tests do not depend on wall-clock time."""
    times = (datetime(2026, 1, 1, 9, minute) for minute in range(60))
    real = gui.create_auto_backup
    monkeypatch.setattr(gui, "create_auto_backup", lambda *a, **k: real(*a, now=next(times), **k))


def test_filter_counts_and_choice_follow_game_switches(env, make_app, two_games):
    first, other = two_games
    for day, kind in enumerate(("manual", "auto", "edited", "auto", "pre-restore"), 1):
        create_backup(first, kind=kind, root=env.root, now=datetime(2026, 1, day))
    create_backup(other, kind="auto", root=env.root)
    app = make_app(two_games)

    def counts():
        return [app.filter_buttons[k].cget("text") for k in ("All", "Kept", "Auto")]

    assert app.filter_var.get() == "All"
    assert counts() == ["All 5", "Kept 3", "Auto 2"]
    app.filter_buttons["Kept"].invoke()
    assert [r[3] for r in rows(app)] == ["Pre-restore", "Edited", "Manual"]
    app.game_buttons[1].invoke()
    assert app.filter_var.get() == "Kept"
    assert counts() == ["All 1", "Kept 0", "Auto 1"]
    assert rows(app) == []
    app.filter_buttons["Auto"].invoke()
    app.game_buttons[0].invoke()
    assert [r[3] for r in rows(app)] == ["Auto", "Auto"]
    app.filter_buttons["All"].invoke()
    assert len(rows(app)) == 5


def test_filter_hidden_live_copy_prevents_duplicate_and_ctrl_l_reveals_it(env, app, clock):
    play_page(env, 2)
    auto = create_backup(env.game, kind="auto", root=env.root)
    app.refresh()
    app.filter_buttons["Kept"].invoke()
    focus_widget(app.tree)
    start_game(env, app)
    play_page(env, 5)
    poll_once(app)
    play_page(env, 2)
    poll_once(app)
    poll_once(app)
    assert rows(app) == []
    assert auto_ids(env) == [auto.id]
    app.tree.event_generate("<Control-l>")
    app.root.update()
    assert app.filter_var.get() == "All"
    assert app.tree.selection() == (auto.id,)
    assert app.tree.set(auto.id, "live") == "Live"
    assert app.tree.bbox(auto.id)


def test_filter_ctrl_l_prefers_newest_visible_match_and_saves_label(env, app):
    old = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    recent = create_backup(env.game, root=env.root, now=datetime(2026, 1, 2))
    create_backup(env.game, kind="auto", root=env.root, now=datetime(2026, 1, 3))
    app.refresh(select=old.id)
    app.filter_buttons["Kept"].invoke()
    focus_widget(app.label_entry)
    app.label_var.set("before the duel")
    app.label_entry.event_generate("<Control-l>")
    app.root.update()
    assert app.filter_var.get() == "Kept"
    assert app.tree.selection() == (recent.id,)
    assert app.tree.set(old.id, "label") == "before the duel"
    assert app.label_entry.get() == ""


def test_filter_auto_live_style_follows_current_saves(env, app):
    auto = create_backup(env.game, kind="auto", root=env.root)
    app.refresh()
    app.filter_buttons["Auto"].invoke()
    assert set(app.tree.item(auto.id, "tags")) == {"auto", "live"}
    font = app.tree.tag_configure("live", "font")
    assert tkfont.Font(root=app.root, font=font).actual("weight") == "bold"
    red, green, blue = app.root.winfo_rgb(app.tree.tag_configure("auto", "foreground"))
    assert 0 < red == green == blue < 65535
    play_page(env, 8)
    poll_once(app)
    assert app.tree.set(auto.id, "live") == ""
    assert app.tree.item(auto.id, "tags") == ("auto",)


def test_filter_auto_reveals_manual_result_after_keep_and_backup(env, app):
    auto = create_backup(env.game, kind="auto", root=env.root)
    app.refresh(select=auto.id)
    app.filter_buttons["Auto"].invoke()
    app.keep_btn.invoke()
    assert app.filter_var.get() == "All"
    assert app.selected().id == auto.id and app.selected().kind == "manual"
    assert app.filter_buttons["Auto"].cget("text") == "Auto 0"
    app.filter_buttons["Auto"].invoke()
    assert app.selected() is None and app.label_entry.instate(["disabled"])
    app.backup_btn.invoke()
    assert app.filter_var.get() == "All"
    assert app.selected().id != auto.id and app.selected().kind == "manual"
    assert app.filter_buttons["Kept"].cget("text") == "Kept 2"


def test_filter_delete_selects_next_visible_then_previous_when_last(env, app):
    oldest, _, middle, newest = [
        create_backup(env.game, kind=kind, root=env.root, now=datetime(2026, 1, day))
        for day, kind in enumerate(("manual", "auto", "manual", "manual"), 1)
    ]
    app.refresh(select=middle.id)
    app.filter_buttons["Kept"].invoke()
    app.delete_btn.invoke()
    assert app.tree.selection() == (oldest.id,)
    app.delete_btn.invoke()
    assert app.tree.selection() == (newest.id,)
    app.delete_btn.invoke()
    assert app.selected() is None and rows(app) == []
    assert app.filter_var.get() == "Kept"
    assert app.filter_buttons["Auto"].cget("text") == "Auto 1"


def test_filter_refresh_and_auto_backup_keep_view_when_selection_is_offscreen(env, app, clock):
    for minute in range(30):
        create_backup(env.game, root=env.root, now=datetime(2025, 1, 1, 8, minute))
    app.refresh()
    focus_widget(app.tree)
    newest = app.tree.get_children()[0]
    app.tree.selection_set(newest)
    app.tree.yview_moveto(0.5)
    app.root.update()

    def first_visible():
        return next(i for i in app.tree.get_children() if app.tree.bbox(i))

    top = first_visible()
    assert top != newest
    app.refresh()
    app.root.update()
    assert first_visible() == top and app.tree.selection() == (newest,)
    start_game(env, app)
    play_page(env, 5)
    poll_once(app)
    poll_once(app)
    app.root.update()
    assert len(auto_ids(env)) == 1
    assert first_visible() == top and app.tree.selection() == (newest,)


def test_auto_backup_after_each_settled_change_keeps_newest_ten(env, app, clock):
    manual = create_backup(env.game, root=env.root, now=datetime(2025, 1, 1))
    start_game(env, app)
    app.refresh()
    poll_once(app)
    poll_once(app)
    assert auto_ids(env) == []  # the manual backup holds these files

    made = []
    for n in range(11):
        play_page(env, n)
        poll_once(app)  # changed since the last poll: the game may still be writing
        assert len(auto_ids(env)) == min(n, 10)
        poll_once(app)  # unchanged: back it up
        poll_once(app)  # still unchanged: nothing more
        made.insert(0, auto_ids(env)[0])
        assert auto_ids(env) == made[:10]
        assert app.tree.set(made[0], "live") == "Live"
        assert rows(app)[0][3] == "Auto"
    assert "Deleted 1 older auto backup" in log_text(app)
    assert not (env.root / "testgame" / made[-1]).exists()
    assert [b.id for b in scan_backups(env.game, env.root).backups] == made[:10] + [manual.id]
    assert app.calls == []


def test_keep_auto_backup_while_running_survives_pruning(env, app, clock):
    start_game(env, app)
    poll_once(app)
    poll_once(app)
    (first,) = auto_ids(env)
    assert app.keep_btn.instate(["disabled"])
    app.refresh(select=first)
    assert app.keep_btn.instate(["!disabled"])
    original = verify_backup(app.selected(), env.game)

    app.keep_btn.invoke()
    assert app.tree.selection() == (first,)
    assert app.tree.set(first, "kind") == "Manual"
    assert app.keep_btn.instate(["disabled"])

    for n in range(11):  # the eleventh triggers pruning even after Keep
        play_page(env, n)
        poll_once(app)
        poll_once(app)
    assert len(auto_ids(env)) == 10
    kept = scan_backups(env.game, env.root).backups[-1]
    assert (kept.id, kept.kind) == (first, "manual")
    assert verify_backup(kept, env.game) == original
    assert app.calls == []


def test_no_auto_backup_when_files_match_an_existing_backup(env, app, clock):
    start_game(env, app)
    poll_once(app)
    poll_once(app)
    (first,) = auto_ids(env)  # nothing held the files the game started with
    original = (env.save_dir / (PREFIX + "state")).read_bytes()
    play_page(env, 3)
    poll_once(app)
    poll_once(app)
    assert len(auto_ids(env)) == 2

    (env.save_dir / (PREFIX + "state")).write_bytes(original)
    poll_once(app)
    poll_once(app)
    assert len(auto_ids(env)) == 2
    assert app.tree.set(first, "live") == "Live"


def test_no_auto_backup_while_stopped_or_still_changing(env, app, clock):
    for n in range(3):
        play_page(env, n)
        poll_once(app)
    poll_once(app)
    assert auto_ids(env) == []

    start_game(env, app)
    for n in range(3, 6):
        play_page(env, n)
        poll_once(app)
    assert auto_ids(env) == []
    poll_once(app)
    (only,) = scan_backups(env.game, env.root).backups
    assert only.chapter == "5"


def stop_game(app):
    shutil.rmtree(app.proc / "99")


def test_auto_backup_when_game_quits_before_files_settle(env, app, clock):
    manual = create_backup(env.game, root=env.root, now=datetime(2025, 1, 1))
    start_game(env, app)
    app.refresh()
    poll_once(app)
    poll_once(app)
    play_page(env, 7)
    stop_game(app)  # before the next poll can see the files settle
    poll_once(app)
    assert app.game_statuses[0].cget("text") == "Not running"
    (auto,) = [b for b in scan_backups(env.game, env.root).backups if b.kind == "auto"]
    assert auto.chapter == "7"
    assert app.tree.set(auto.id, "live") == "Live"
    assert "Created auto backup" in log_text(app)
    poll_once(app)
    assert [b.id for b in scan_backups(env.game, env.root).backups] == [auto.id, manual.id]


@pytest.mark.parametrize("held_by", ["auto", "manual"])
def test_no_auto_backup_when_game_quits_with_files_a_backup_holds(env, app, clock, held_by):
    start_game(env, app)
    play_page(env, 3)
    if held_by == "manual":
        create_backup(env.game, root=env.root, now=datetime(2025, 1, 1))
        app.refresh()
    poll_once(app)
    poll_once(app)
    before = scan_backups(env.game, env.root).backups
    assert [b.kind for b in before] == [held_by]
    stop_game(app)
    poll_once(app)
    assert scan_backups(env.game, env.root).backups == before


def test_no_auto_backup_when_running_check_fails(env, app, clock):
    start_game(env, app)
    poll_once(app)
    play_page(env, 3)
    env.exe.unlink()  # the running check now fails, so the game may still be writing
    poll_once(app)
    assert app.game_state == "unknown"
    assert auto_ids(env) == []


def test_quit_backup_waits_for_a_readable_save_folder(env, app, clock, monkeypatch):
    def denied(game):
        raise PermissionError("not readable")

    start_game(env, app)
    poll_once(app)
    play_page(env, 7)
    stop_game(app)
    with monkeypatch.context() as patch:
        patch.setattr(gui, "read_save_dir", denied)
        poll_once(app)
    assert auto_ids(env) == []
    poll_once(app)
    (auto,) = scan_backups(env.game, env.root).backups
    assert (auto.kind, auto.chapter) == ("auto", "7")
    poll_once(app)
    assert len(scan_backups(env.game, env.root).backups) == 1


def test_quit_backup_after_a_failed_running_check(env, app, clock):
    start_game(env, app)
    poll_once(app)
    play_page(env, 7)
    exe = env.exe.read_bytes()
    env.exe.unlink()  # for example, while Steam replaces the game's files
    poll_once(app)
    assert app.game_state == "unknown"
    assert auto_ids(env) == []
    stop_game(app)
    env.exe.write_bytes(exe)
    poll_once(app)
    assert app.game_state == "stopped"
    (auto,) = scan_backups(env.game, env.root).backups
    assert (auto.kind, auto.chapter) == ("auto", "7")


def test_deleted_auto_backup_is_not_made_again_for_the_same_files(env, app, clock):
    start_game(env, app)
    play_page(env, 1)
    poll_once(app)
    poll_once(app)
    (first,) = auto_ids(env)
    app.refresh(select=first)
    app.on_delete()
    assert auto_ids(env) == []
    poll_once(app)
    poll_once(app)
    assert auto_ids(env) == []  # the folder has not changed since its backup
    stop_game(app)
    poll_once(app)
    assert auto_ids(env) == []

    start_game(env, app)
    play_page(env, 2)
    poll_once(app)
    poll_once(app)
    (second,) = scan_backups(env.game, env.root).backups
    assert (second.kind, second.chapter) == ("auto", "2")


def test_prune_failure_still_lists_the_new_auto_backup(env, app, clock, monkeypatch):
    start_game(env, app)
    for n in range(10):
        play_page(env, n)
        poll_once(app)
        poll_once(app)
    assert len(auto_ids(env)) == 10

    def stuck(*args, **kwargs):
        raise BackupError("cannot remove")

    monkeypatch.setattr(backups, "delete_backup", stuck)
    play_page(env, 10)
    poll_once(app)
    poll_once(app)
    newest = auto_ids(env)[0]
    assert len(auto_ids(env)) == 11
    assert app.tree.set(newest, "live") == "Live"
    status = log_text(app)
    assert "Created auto backup" in status and "could not delete" in status
    assert "failed" not in status
    poll_once(app)
    assert len(auto_ids(env)) == 11
    assert app.calls == []


def test_poll_error_does_not_stop_polling(env, app, monkeypatch):
    def broken():
        raise PermissionError("cannot list /proc")

    monkeypatch.setattr(app, "check_running", broken)
    with pytest.raises(PermissionError):
        poll_once(app)
    assert app._poll_id in app.root.tk.splitlist(app.root.tk.call("after", "info"))


def test_log_repeated_auto_backup_failure_and_recovery(env, app, monkeypatch):
    attempts = 0

    def full(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        raise OSError("disk full")

    start_game(env, app)
    poll_once(app)  # Wait for the save folder to settle.
    with monkeypatch.context() as patch:
        patch.setattr(gui, "create_auto_backup", full)
        for _ in range(3):
            poll_once(app)
    assert attempts == 3
    assert log_text(app).count("Error: Auto backup failed: disk full") == 1
    assert "Auto backups work again." not in log_text(app)
    assert app.log.text.tag_ranges("error")
    assert app.game_statuses[0].cget("text") == "⚠ Auto backup failed"
    assert app.root.title() == "⚠ Choice Saves – Test Game"
    assert app.calls == []

    poll_once(app)
    poll_once(app)
    assert len(auto_ids(env)) == 1
    assert app.game_statuses[0].cget("text") == "● Running"
    assert app.root.title() == "Choice Saves – Test Game"
    failure, recovery = log_text(app).splitlines()
    assert "Error: Auto backup failed: disk full" in failure
    assert "Auto backups work again." in recovery and "Created auto backup" in recovery
    # A new failure after recovery must be reported even with the same cause.
    monkeypatch.setattr(gui, "create_auto_backup", full)
    play_page(env, 5)
    poll_once(app)
    poll_once(app)
    assert log_text(app).count("Auto backup failed: disk full") == 2


def test_auto_backups_continue_for_a_running_game_the_window_stops_showing(
    env, make_app, two_games, clock
):
    first, other = two_games
    app = make_app(two_games)
    start_game(env, app)
    play_page(env, 3)
    poll_once(app)  # changed since the last poll: the game may still be writing
    app.game_buttons[1].invoke()
    poll_once(app)  # unchanged: back it up, though the window shows the other game
    assert len(auto_ids(env)) == 1
    assert app.game_statuses[0].cget("text") == "● Running · 1 new"
    play_page(env, 4)
    stop_game(app)  # quits while the window shows the other game
    poll_once(app)
    assert app.game_statuses[0].cget("text") == "Not running · 2 new"
    assert log_text(app).count(f"{first.name}  Created auto backup") == 2
    assert scan_backups(other, env.root).backups == []
    assert rows(app) == []

    app.game_buttons[0].invoke()
    assert app.game_statuses[0].cget("text") == "Not running"
    assert [(r[2], r[3], r[4]) for r in rows(app)] == [("4", "Auto", "Live"), ("3", "Auto", "")]
    poll_once(app)
    assert len(auto_ids(env)) == 2


def test_new_count_for_a_hidden_game_stops_at_the_auto_backups_kept(
    env, make_app, two_games, clock
):
    app = make_app(two_games)
    app.game_buttons[1].invoke()
    start_game(env, app)
    for n in range(12):
        play_page(env, n)
        poll_once(app)
        poll_once(app)
    assert len(auto_ids(env)) == 10
    assert app.game_statuses[0].cget("text") == "● Running · 10 new"


def test_auto_backup_when_game_quits_just_before_switching_away(env, make_app, two_games, clock):
    first, _ = two_games
    app = make_app(two_games)
    start_game(env, app)
    poll_once(app)
    poll_once(app)
    assert len(auto_ids(env)) == 1  # nothing held the files the game started with
    play_page(env, 6)
    stop_game(app)
    app.game_buttons[1].invoke()  # before a poll sees the game quit
    poll_once(app)
    latest = scan_backups(first, env.root).backups[0]
    assert (latest.kind, latest.chapter) == ("auto", "6")
    assert app.game_statuses[0].cget("text") == "Not running · 1 new"
    poll_once(app)
    assert len(auto_ids(env)) == 2


@pytest.mark.parametrize("recovery", ["new backup", "held files"])
def test_auto_backup_failure_flags_a_hidden_game_and_title_until_one_works(
    env, make_app, two_games, clock, monkeypatch, recovery
):
    first, _ = two_games
    app = make_app(two_games)
    app.game_buttons[1].invoke()

    def full(*args, **kwargs):
        raise OSError("disk full")

    start_game(env, app)
    play_page(env, 3)
    with monkeypatch.context() as patch:
        patch.setattr(gui, "create_auto_backup", full)
        for _ in range(3):
            poll_once(app)
    status = app.game_statuses[0]
    assert status.cget("text") == "⚠ Auto backup failed"
    assert str(status.cget("foreground")) == "firebrick"
    assert app.game_statuses[1].cget("text") == "Not running"
    assert app.root.title() == "⚠ Choice Saves – Other Game"
    assert f"{first.name}  Error: Auto backup failed: disk full" in log_text(app)

    if recovery == "held files":
        create_backup(first, root=env.root)
    poll_once(app)
    assert app.root.title() == "Choice Saves – Other Game"
    assert f"{first.name}  Auto backups work again." in log_text(app)
    if recovery == "held files":
        assert auto_ids(env) == []
        assert status.cget("text") == "● Running"
    else:
        assert len(auto_ids(env)) == 1
        assert status.cget("text") == "● Running · 1 new"
    assert str(status.cget("foreground")) == "darkgreen"
    assert app.calls == []


def test_auto_watch_reads_a_hidden_game_only_while_it_runs_with_a_save_folder(
    env, make_app, two_games, monkeypatch
):
    first, other = two_games
    app = make_app(two_games)
    read = []
    real = gui.read_save_dir
    monkeypatch.setattr(gui, "read_save_dir", lambda game: read.append(game.id) or real(game))
    poll_once(app)
    assert read == [first.id]
    run_game(app.proc, other.executable)
    read.clear()
    poll_once(app)
    assert read == [first.id, other.id]
    exe = other.executable.read_bytes()
    other.executable.unlink()  # a failed running check neither starts nor ends the game
    read.clear()
    poll_once(app)
    assert read == [first.id]
    other.executable.write_bytes(exe)
    shutil.rmtree(other.save_dir)
    read.clear()
    poll_once(app)
    poll_once(app)
    assert read == [first.id, first.id]
    assert "Cannot read current saves" not in log_text(app)


def test_shown_game_auto_backup_checks_the_backups_on_disk(env, app, clock):
    held = create_backup(env.game, root=env.root)
    app.refresh(select=held.id)
    start_game(env, app)
    poll_once(app)
    shutil.rmtree(held.path)  # deleted outside the app, so the list still marks it live
    poll_once(app)
    (auto,) = scan_backups(env.game, env.root).backups
    assert auto.kind == "auto"
    assert rows(app)[0][4] == "Live"


def test_log_repeated_backup_scan_error_then_recovery(env, app, monkeypatch):
    backup = create_backup(env.game, label="saved", root=env.root)
    app.refresh(select=backup.id)
    app.label_var.set("draft")

    def assert_draft_preserved():
        app.root.update()
        assert app.tree.selection() == (backup.id,)
        assert app.label_entry.get() == "draft"
        assert scan_backups(env.game, env.root).backups[0].label == "saved"

    def denied(*args, **kwargs):
        raise OSError("access denied")

    with monkeypatch.context() as patch:
        patch.setattr(gui, "scan_backups", denied)
        app.refresh()
        app.refresh()
        assert_draft_preserved()
    (failure,) = log_text(app).splitlines()
    assert "Error:" in failure and "access denied" in failure
    app.refresh()
    app.refresh()
    assert_draft_preserved()
    first, recovery = log_text(app).splitlines()
    assert first == failure
    assert "Backup folders can be read again." in recovery
    assert app.calls == []


def test_log_running_failures_and_recoveries_are_per_game(make_app, two_games, tmp_path):
    app = make_app(two_games)
    moved = {game.executable: tmp_path / game.executable.name for game in two_games}
    for executable, away in moved.items():
        executable.rename(away)
    poll_once(app)
    poll_once(app)
    lines = log_text(app).splitlines()
    for game in two_games:
        assert sum(game.name in line and "Error:" in line for line in lines) == 1

    restored = two_games[1].executable
    moved[restored].rename(restored)
    poll_once(app)
    poll_once(app)
    (recovery,) = log_text(app).splitlines()[len(lines) :]
    assert two_games[1].name in recovery and "Error:" not in recovery
    assert app.calls == []


def test_log_is_read_only_and_supports_copy_and_clear(app, clipboard):
    text = app.log.text
    focus_widget(text)
    app.log.write(app.game, "First result.")
    app.log.write(app.game, "Second result.")
    assert text.cget("state") == "disabled"
    assert text.cget("wrap") == "word"
    lines = log_text(app).splitlines()
    assert len(lines) == 2
    for line in lines:
        assert re.match(r"^\d{2}:\d{2}:\d{2}\s+Test Game", line)

    text.event_generate("<Control-a>")
    text.event_generate("<Control-c>")
    assert "".join(clipboard).splitlines() == lines

    text.tag_remove("sel", "1.0", "end")
    text.tag_add("sel", "1.0", "1.8")
    app.log.menu.invoke("Copy")
    assert clipboard == [lines[0][:8]]
    app.log.menu.invoke("Clear")
    assert log_text(app) == ""
    assert text.cget("state") == "disabled"


def test_log_follows_new_results_until_scrolled_up(app):
    text = app.log.text
    focus_widget(text)
    for i in range(30):
        app.log.write(app.game, f"Result {i}")
    app.root.update()
    assert text.yview()[0] > 0
    assert text.yview()[1] == 1
    text.yview_moveto(0)
    app.root.update()
    top = text.index("@0,0")
    app.log.write(app.game, "A new result while reading older entries")
    app.root.update()
    assert text.index("@0,0") == top
    assert "A new result" in log_text(app)


def answer_dialog(app, act, *, find=lambda window: True):
    """Run act(dialog) on the open dialog that `find` accepts, once it holds the grab and
    a widget in it has the focus, or after 3 seconds; then close it if it is still open.

    The dialog sets its focus before it is shown, but on X a widget in it has the focus
    only once the dialog is mapped and, under a window manager, the window manager gives
    it the focus. Escape goes to the widget with the focus.
    """
    deadline = time.monotonic() + 3

    def respond():
        (dialog,) = [w for w in toplevels(app) if find(w)]
        focused = str(dialog.tk.call("focus")).startswith(f"{dialog}.")
        if not (dialog.grab_current() and focused) and time.monotonic() < deadline:
            app.root.after(10, respond)
            return
        try:
            act(dialog)
        finally:
            # Release the modal wait even if a widget or binding is missing.
            if dialog.winfo_exists():
                dialog.destroy()

    app.root.after(10, respond)


def focus_widget(widget):
    root = widget.winfo_toplevel()
    root.deiconify()
    root.update()
    widget.focus_force()
    root.update()


def test_key_delete_and_enter_act_on_label_or_backup_according_to_focus(env, app):
    target = create_backup(env.game, label="dawn", root=env.root)
    app.refresh(select=target.id)
    app.answers.update(delete=False, restore=None)
    focus_widget(app.tree)
    app.tree.event_generate("<F2>")
    app.root.update()
    entry = app.label_entry
    assert app.root.focus_get() == entry
    entry.selection_clear()
    entry.icursor(1)
    entry.event_generate("<Delete>")
    entry.event_generate("<Return>")
    app.root.update()
    (renamed,) = scan_backups(env.game, env.root).backups
    assert renamed.label == "dwn"
    assert app.calls == []

    focus_widget(app.tree)
    app.tree.event_generate("<Delete>")
    app.tree.event_generate("<Return>")
    assert app.calls[0] == ("delete", renamed)
    assert app.calls[1][:2] == ("restore", renamed)
    assert target.path.exists()


def test_key_main_actions_from_other_widgets(env, app):
    focus_widget(app.log.text)
    app.log.text.event_generate("<Control-b>")
    app.root.update()
    (target,) = scan_backups(env.game, env.root).backups
    assert app.selected() == target
    assert app.root.focus_get() == app.label_entry

    app.answers["restore"] = None
    app.label_entry.event_generate("<Control-r>")
    assert app.calls[0][:2] == ("restore", target)
    focus_widget(app.folder_entry)
    app.folder_entry.event_generate("<Control-o>")
    assert app.calls[-1] == ("open", env.game.save_dir / env.game.main_file)

    another = create_backup(env.game, root=env.root)
    app.folder_entry.event_generate("<F5>")
    assert app.tree.exists(another.id)


def test_key_shortcuts_work_with_caps_lock(env, app):
    # With Caps Lock on, Tk reports the uppercase letter.
    focus_widget(app.tree)
    app.tree.event_generate("<Control-B>")
    app.root.update()
    assert len(scan_backups(env.game, env.root).backups) == 1
    app.log.write(app.game, "A result to copy")
    focus_widget(app.log.text)
    app.log.text.event_generate("<Control-A>")
    assert app.log.text.get("sel.first", "sel.last") == log_text(app)


def test_key_keep_and_stats_do_not_apply_entry_shortcuts_to_the_label(env, app):
    target = create_backup(env.game, kind="auto", root=env.root)
    app.refresh(select=target.id)
    focus_widget(app.label_entry)
    app.label_var.set("before the duel")
    app.label_entry.icursor(3)
    app.label_entry.event_generate("<Control-k>")
    app.root.update()
    assert app.selected().kind == "manual"
    assert app.selected().label == "before the duel"

    # A disabled Keep action must not run Tk's kill-to-end binding either.
    app.label_var.set("second draft")
    app.label_entry.icursor(3)
    app.label_entry.event_generate("<Control-k>")
    assert app.label_entry.get() == "second draft"
    assert app.calls == []
    add_scenes(env)
    start_stats(app, lambda: app.label_entry.event_generate("<Control-t>"))
    wait_for_stats(app)
    assert len(toplevels(app)) == 1
    assert app.label_entry.get() == "second draft"  # No Tk transpose.


def test_key_edit_stats_and_child_window_shortcut_isolation(env, app):
    target = create_backup(env.game, root=env.root)
    app.refresh(select=target.id)
    focus_widget(app.tree)
    app.tree.event_generate("<Control-e>")
    app.root.update()
    (editor,) = toplevels(app)
    assert "Edit stats" in editor.title()
    field = next(w for w in descendants(editor) if isinstance(w, ttk.Spinbox))
    focus_widget(field)
    field.event_generate("<Control-b>")
    assert scan_backups(env.game, env.root).backups == [target]
    field.event_generate("<Escape>")
    app.root.update()
    assert not editor.winfo_exists()


def test_key_game_numbers_select_only_available_games(make_app, two_games, last_game_file):
    app = make_app(two_games)
    focus_widget(app.tree)
    app.tree.event_generate("<Control-Key-2>")
    app.root.update()
    assert app.game == two_games[1]
    app.root.focus_get().event_generate("<Control-Key-5>")
    assert app.game == two_games[1]
    app.root.focus_get().event_generate("<Control-Key-1>")
    assert app.game == two_games[0]
    assert last_game_file.read_text() == two_games[0].id + "\n"


def test_key_game_numbers_reach_the_first_nine_games(env, make_app):
    games = [replace(env.game, id=f"game{n}", name=f"Game {n}") for n in range(1, 11)]
    app = make_app(games)
    focus_widget(app.tree)
    for n in (6, 9):
        app.root.focus_get().event_generate(f"<Control-Key-{n}>")
        assert app.game == games[n - 1]
    app.root.focus_get().event_generate("<Control-Key-0>")
    assert app.game == games[8]


def row_point(tree, iid):
    x, y, _, _ = tree.bbox(iid)
    return x + 5, y + 5


def below_rows(tree):
    """A point in the empty space under the last row."""
    return 10, tree.winfo_height() - 6


def capture_popup(menu, monkeypatch, record):
    """Replace the menu's popup with a list of record() at each opening."""
    opened = []
    monkeypatch.setattr(menu, "tk_popup", lambda *args: opened.append(record()))
    return opened


def double_click(tree, x, y):
    # Tk rejects Double in event_generate, so send two clicks at the same spot.
    for stamp in (1000, 1100):
        tree.event_generate("<ButtonPress-1>", x=x, y=y, time=stamp)
        tree.event_generate("<ButtonRelease-1>", x=x, y=y, time=stamp + 20)


def test_key_double_click_restores_only_the_clicked_row(env, app):
    first = create_backup(env.game, root=env.root)
    second = create_backup(env.game, root=env.root)
    app.refresh(select=first.id)
    app.answers["restore"] = None
    focus_widget(app.tree)
    double_click(app.tree, *below_rows(app.tree))
    assert app.calls == []
    double_click(app.tree, *row_point(app.tree, second.id))
    assert [call[:2] for call in app.calls] == [("restore", second)]


def test_key_restore_blocked_for_running_game_logs_each_attempt(env, app):
    target = create_backup(env.game, root=env.root)
    start_game(env, app)
    app.refresh(select=target.id)
    app.check_running()
    focus_widget(app.tree)
    app.tree.event_generate("<Return>")
    app.tree.event_generate("<Control-r>")
    double_click(app.tree, *row_point(app.tree, target.id))
    assert app.calls == []
    assert log_text(app).count("Restore blocked:") == 3


def test_row_menu_selects_clicked_backup_and_shows_shortcuts(env, app, monkeypatch):
    first = create_backup(env.game, root=env.root)
    second = create_backup(env.game, root=env.root, kind="auto")
    app.refresh(select=first.id)
    focus_widget(app.tree)
    menu = app.row_menu
    opened = capture_popup(menu, monkeypatch, app.selected)
    x, y = below_rows(app.tree)
    app.tree.event_generate("<Button-3>", x=x, y=y)
    assert opened == []
    x, y = row_point(app.tree, second.id)
    app.tree.event_generate("<Button-3>", x=x, y=y)
    assert opened == [second]
    for label, key in (
        ("Restore…", "Ctrl+R"),
        ("Keep", "Ctrl+K"),
        ("Edit label", "F2"),
        ("Edit stats…", "Ctrl+E"),
        ("Current page…", "Ctrl+P"),
        ("Delete…", "Delete"),
    ):
        assert menu.entrycget(label, "accelerator") == key
    assert menu.type(menu.index("Delete…") - 1) == "separator"
    assert menu.entrycget("Keep", "state") == "normal"
    app.answers["delete"] = False
    menu.invoke("Delete…")
    assert app.calls == [("delete", second)]


@pytest.mark.parametrize("running", [False, True])
@pytest.mark.parametrize("kind", ["auto", "manual"])
def test_row_menu_matches_panel_when_opened_on_another_backup(env, app, monkeypatch, kind, running):
    other = create_backup(env.game, root=env.root, kind="manual" if kind == "auto" else "auto")
    target = create_backup(env.game, root=env.root, kind=kind)
    if running:
        start_game(env, app)
    app.refresh(select=other.id)
    app.check_running()
    focus_widget(app.tree)
    menu = app.row_menu

    def states_at_popup():
        return {
            menu.entrycget(i, "label"): menu.entrycget(i, "state") == "normal"
            for i in range(menu.index("end") + 1)
            if menu.type(i) == "command"
        }

    opened = capture_popup(menu, monkeypatch, states_at_popup)
    x, y = row_point(app.tree, target.id)
    app.tree.event_generate("<Button-3>", x=x, y=y)
    assert app.selected() == target
    assert app.restore_btn.instate(["!disabled"]) == (not running)
    assert app.keep_btn.instate(["!disabled"]) == (kind == "auto")
    buttons = (app.restore_btn, app.keep_btn, app.edit_btn, app.page_btn, app.delete_btn)
    expected = {button.cget("text"): button.instate(["!disabled"]) for button in buttons}
    expected["Edit label"] = app.label_entry.instate(["!disabled"])
    expected["Stats for this backup…"] = True  # Menu only.
    assert opened == [expected]


@pytest.mark.parametrize("event", ["<Shift-F10>", "<Menu>"])
def test_row_menu_keyboard_uses_selection_and_respects_disabled_actions(
    env, app, monkeypatch, event
):
    target = create_backup(env.game, root=env.root)
    start_game(env, app)
    app.refresh(select=target.id)
    app.check_running()
    focus_widget(app.tree)
    opened = capture_popup(app.row_menu, monkeypatch, app.selected)
    app.tree.event_generate(event)
    assert opened == [target]
    assert app.row_menu.entrycget("Keep", "state") == "disabled"
    assert app.row_menu.entrycget("Restore…", "state") == "disabled"
    app.row_menu.invoke("Edit label")
    app.root.update()
    assert app.root.focus_get() == app.label_entry


def test_row_menu_key_reveals_offscreen_selection(env, app, monkeypatch):
    for minute in range(20):
        create_backup(env.game, root=env.root, now=datetime(2026, 1, 1, 9, minute))
    app.refresh()
    focus_widget(app.tree)
    target = app.tree.get_children()[0]
    app.tree.selection_set(target)
    app.tree.yview_moveto(1)
    app.root.update()
    assert not app.tree.bbox(target)
    opened = capture_popup(app.row_menu, monkeypatch, lambda: app.selected().id)
    app.tree.event_generate("<Menu>")
    app.root.update()
    assert opened == [target]
    assert app.tree.bbox(target)


def test_back_up_now_creates_unlabelled_backup_then_enter_saves_label(env, app):
    before = snapshot(env.save_dir)
    focus_widget(app.tree)
    assert app.label_entry.instate(["disabled"])
    assert app.label_entry.get() == ""
    app.backup_btn.invoke()
    app.root.update()
    (b,) = scan_backups(env.game, env.root).backups
    assert b.label == ""
    assert app.tree.selection() == (b.id,)
    assert "verified" in log_text(app)
    assert app.root.focus_get() == app.label_entry
    app.label_entry.insert(0, "my label")
    app.label_entry.event_generate("<Return>")
    app.root.update()
    assert app.calls == []
    assert scan_backups(env.game, env.root).backups[0].label == "my label"
    assert app.tree.set(b.id, "label") == "my label"
    assert app.selected().label == "my label"
    verify_backup(app.selected(), env.game)
    assert snapshot(env.save_dir) == before
    app.tree.selection_remove(b.id)
    app.root.update()
    assert app.label_entry.instate(["disabled"])
    assert app.label_entry.get() == ""
    assert app.backup_info.cget("text") == ""


def test_closing_window_saves_label_without_focus_out(env, app):
    b = create_backup(env.game, label="old", root=env.root)
    app.refresh(select=b.id)
    app.label_var.set("before closing")
    app.root.tk.call(app.root.protocol("WM_DELETE_WINDOW"))
    assert not app.root.tk.call("info", "commands", ".")
    assert scan_backups(env.game, env.root).backups[0].label == "before closing"


def test_label_escape_restores_saved_text_and_blank_focus_out_clears_it(env, app):
    b = create_backup(env.game, label="old", root=env.root)
    app.refresh(select=b.id)
    focus_widget(app.label_entry)
    before = snapshot(b.path)
    app.label_entry.insert("end", " draft")
    app.label_entry.event_generate("<Escape>")
    assert app.label_entry.get() == "old"
    assert snapshot(b.path) == before

    app.label_var.set("  ")
    app.tree.focus_set()
    app.root.update()
    assert app.label_entry.get() == ""
    assert app.tree.set(b.id, "label") == ""
    assert scan_backups(env.game, env.root).backups[0].label == ""


def test_label_saves_to_previous_backup_when_selection_changes_before_focus_out(env, app):
    first = create_backup(env.game, label="old", root=env.root, now=datetime(2026, 1, 1))
    other = create_backup(env.game, label="other", root=env.root, now=datetime(2026, 1, 2))
    app.refresh(select=first.id)
    focus_widget(app.label_entry)
    app.label_var.set("new")
    app.tree.selection_set(other.id)
    app.tree.focus_set()
    app.root.update()
    assert app.tree.selection() == (other.id,)
    assert app.label_entry.get() == "other"
    assert [r[1] for r in rows(app)] == ["other", "new"]
    assert [b.label for b in scan_backups(env.game, env.root).backups] == ["other", "new"]


def test_label_switching_games_with_matching_backup_ids_saves_only_original(
    env, make_app, two_games
):
    when = datetime(2026, 1, 1)
    first, other = two_games
    b = create_backup(first, label="old", root=env.root, now=when)
    second = create_backup(other, label="other", root=env.root, now=when)
    assert b.id == second.id
    app = make_app(two_games)
    app.refresh(select=b.id)
    focus_widget(app.label_entry)
    app.label_var.set("changed")
    app.game_buttons[1].invoke()
    app.root.update()
    assert scan_backups(first, env.root).backups[0].label == "changed"
    assert scan_backups(other, env.root).backups[0].label == "other"
    assert app.calls == []


def test_auto_backup_refresh_preserves_unsaved_label(env, app, clock):
    b = create_backup(env.game, label="old", root=env.root, now=datetime(2025, 1, 1))
    app.refresh(select=b.id)
    focus_widget(app.label_entry)
    app.label_var.set("draft")
    start_game(env, app)
    play_page(env, 7)
    poll_once(app)
    poll_once(app)
    app.root.update()
    assert len(auto_ids(env)) == 1
    assert app.tree.selection() == (b.id,)
    assert app.label_entry.get() == "draft"
    assert app.tree.set(b.id, "label") == "old"
    assert scan_backups(env.game, env.root).backups[-1].label == "old"
    app.label_entry.event_generate("<Return>")
    assert scan_backups(env.game, env.root).backups[-1].label == "draft"


def test_label_draft_survives_refresh_but_cannot_overwrite_an_external_rename(env, app):
    b = create_backup(env.game, label="old", root=env.root)
    app.refresh(select=b.id)
    focus_widget(app.label_entry)
    app.label_var.set("draft")
    backups.rename_backup(env.game, b, "external", root=env.root)
    app.refresh()
    app.root.update()
    assert app.label_entry.get() == "draft"
    app.label_entry.event_generate("<Return>")
    app.root.update()
    ((kind, _, message),) = app.calls
    assert kind == "error" and "has changed" in message
    assert scan_backups(env.game, env.root).backups[0].label == "external"
    assert app.label_entry.get() == "external"


def test_label_failure_reports_error_and_leaves_backup_unchanged(env, app, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("disk full")

    b = create_backup(env.game, label="old", root=env.root)
    app.refresh(select=b.id)
    focus_widget(app.label_entry)
    monkeypatch.setattr(gui, "rename_backup", fail)
    app.label_var.set("new")
    app.label_entry.event_generate("<Return>")
    app.root.update()
    ((kind, _, message),) = app.calls
    assert kind == "error" and "disk full" in message
    assert app.tree.set(b.id, "label") == "old"
    assert scan_backups(env.game, env.root).backups[0].label == "old"


def test_auto_retention_hint_counts_only_newer_auto_backups_and_updates_on_keep(env, app):
    oldest = create_backup(env.game, kind="auto", root=env.root, now=datetime(2026, 1, 1))
    create_backup(env.game, root=env.root, now=datetime(2026, 1, 2))
    newest = create_backup(env.game, kind="auto", root=env.root, now=datetime(2026, 1, 3))
    app.refresh(select=newest.id)
    assert "10 more auto backups" in app.backup_info.cget("text")
    app.refresh(select=oldest.id)
    info = app.backup_info.cget("text")
    assert oldest.when in info and "Chapter 2" in info and "Auto" in info
    assert "9 more auto backups unless you keep it" in info
    for day in range(4, 12):
        create_backup(env.game, kind="auto", root=env.root, now=datetime(2026, 1, day))
    app.refresh()
    assert "1 more auto backup unless you keep it" in app.backup_info.cget("text")
    app.keep_btn.invoke()
    assert "Manual" in app.backup_info.cget("text")
    assert "deleted" not in app.backup_info.cget("text")


def test_restore_hint_tracks_live_changes_and_running_check_failures(env, app):
    b = create_backup(env.game, root=env.root)
    app.refresh(select=b.id)
    assert "This backup is live" in app.restore_hint.cget("text")
    play_page(env, 7)
    poll_once(app)
    assert "Restore replaces the saves" in app.restore_hint.cget("text")
    start_game(env, app)
    poll_once(app)
    assert "Blocked: Test Game is running" in app.restore_hint.cget("text")
    assert app.restore_btn.instate(["disabled"])
    env.exe.unlink()
    poll_once(app)
    hint = app.restore_hint.cget("text")
    assert "cannot tell whether Test Game is running" in hint
    assert str(env.exe) in hint
    assert app.restore_btn.instate(["disabled"])


@pytest.mark.parametrize(("focus", "pressed"), [("Back", "Proceed"), ("Proceed", "Back")])
def test_confirmation_dialog_without_backup_focuses_named_button_and_returns_pressed_button(
    app, focus, pressed
):
    focus_widget(app.tree)
    seen = {}

    def respond(dialog):
        seen["focus"] = dialog.focus_get().cget("text")
        widgets_by_text(dialog, ttk.Button)[pressed].invoke()

    answer_dialog(app, respond)
    dialog = ConfirmationDialog(
        app.root,
        title="Preview",
        question="Show the preview?",
        explanation="You can go back at any time.",
        buttons=("Proceed", "Back"),
        focus=focus,
    )
    assert seen["focus"] == focus
    assert dialog.result == pressed


@pytest.mark.parametrize(
    ("action", "choice"),
    [
        ("Restore", "Restore"),
        ("Restore", "Escape"),
        ("Restore", "KP_Enter"),
        ("Delete", "Delete"),
        ("Delete", "Cancel"),
    ],
)
def test_restore_and_delete_dialogs_show_backup_and_focus_safe_choice(env, app, action, choice):
    target = create_backup(env.game, label="Before the duel", root=env.root)
    focus_widget(app.tree)
    seen = {}

    def respond(dialog):
        widgets = list(descendants(dialog))
        seen["text"] = " ".join(w.cget("text") for w in widgets if isinstance(w, ttk.Label))
        seen["focus"] = dialog.focus_lastfor().cget("text")
        buttons = widgets_by_text(dialog, ttk.Button)
        seen["buttons"] = set(buttons)
        if action == "Restore":
            (box,) = [w for w in widgets if isinstance(w, ttk.Checkbutton)]
            seen["checked"] = box.instate(["selected"])
            box.invoke()
        if choice in ("Escape", "KP_Enter"):
            dialog.focus_get().event_generate(f"<{choice}>")
        else:
            buttons[choice].invoke()
        seen["closed"] = not dialog.winfo_exists()

    answer_dialog(app, respond)
    if action == "Restore":
        result = App.confirm_restore(app, target, "Current save status")
        # The box starts unticked, and the test ticks it before answering.
        assert seen["checked"] is False
        assert result is (True if choice in ("Restore", "KP_Enter") else None)
        assert "Current save status" in seen["text"]
        assert env.game.name in seen["text"] and app.folder_entry.get() in seen["text"]
    else:
        result = App.confirm_delete(app, target)
        assert result is (choice == "Delete")
        assert "cannot be undone" in seen["text"]
    assert seen["closed"]
    assert seen["buttons"] == {action, "Cancel"}
    assert seen["focus"] == ("Restore" if action == "Restore" else "Cancel")
    assert target.describe() in seen["text"]


@pytest.mark.parametrize("kind", ["manual", "edited", "pre-restore"])
def test_restore_names_kept_match_even_with_newer_auto(env, app, kind):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play_page(env, 5)
    app.refresh(select=target.id)
    # Both backups appear after the last refresh.
    kept = create_backup(env.game, root=env.root, now=datetime(2026, 1, 2), kind=kind, label="kept")
    create_backup(env.game, root=env.root, now=datetime(2026, 1, 3), kind="auto")
    app.on_restore()
    _, _, reason = app.calls[0]
    assert "kept backup" in reason and kept.describe() in reason
    assert len(scan_backups(env.game, env.root).backups) == 3


def test_restore_names_auto_match_with_expiry_count(env, app):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play_page(env, 6)
    auto = create_backup(env.game, root=env.root, now=datetime(2026, 1, 2), kind="auto")
    play_page(env, 7)
    create_backup(env.game, root=env.root, now=datetime(2026, 1, 3), kind="auto")
    app.refresh(select=target.id)
    play_page(env, 6)  # The latest poll still points at the newer Auto.
    app.answers["restore"] = None
    app.on_restore()
    _, _, reason = app.calls[0]
    assert auto.when in reason and "9 more auto backups" in reason


def test_restore_does_not_rely_on_damaged_kept_match(env, app):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    play_page(env, 6)
    kept = create_backup(env.game, root=env.root, now=datetime(2026, 1, 2))
    app.refresh(select=target.id)
    (kept.files_dir / env.game.main_file).write_bytes(b"damaged")
    app.answers["restore"] = None
    app.on_restore()
    _, _, reason = app.calls[0]
    assert "not in any backup" in reason and kept.describe() not in reason


def test_restore_explains_unreadable_saves(env, app):
    target = create_backup(env.game, root=env.root)
    app.refresh(select=target.id)
    env.save_dir.rename(env.save_dir.with_name("away"))
    app.answers["restore"] = None
    app.on_restore()
    _, _, reason = app.calls[0]
    assert "Cannot read the current saves" in reason and str(env.save_dir) in reason


def test_restore_refused_if_game_starts_during_confirmation(env, app):
    target = create_backup(env.game, root=env.root)
    play_page(env, 7)
    before = snapshot(env.save_dir)
    app.refresh(select=target.id)

    def start_during_confirmation(backup, reason):
        start_game(env, app)
        return True

    app.confirm_restore = start_during_confirmation
    app.on_restore()
    ((kind, _, message),) = app.calls
    assert kind == "error" and "running" in message
    assert "Error: Restore failed" in log_text(app) and message in log_text(app)
    assert snapshot(env.save_dir) == before
    assert scan_backups(env.game, env.root).backups == [target]


def test_restore_logs_file_counts_after_confirmation(env, app):
    target = create_backup(env.game, label="target", root=env.root, now=datetime(2026, 1, 1))
    (env.save_dir / (PREFIX + "state")).write_bytes(b"PStestgamePSstate\n{}")
    app.refresh(select=target.id)
    assert not app.restore_btn.instate(["disabled"])
    app.on_restore()  # The pre-restore box stays unticked.
    kinds = [c[0] for c in app.calls]
    assert kinds == ["restore"], app.calls
    result = log_text(app).lower()
    assert "restored" in result and target.describe() in log_text(app)
    assert "written: 1" in result and "removed: 0" in result
    assert f"already identical: {len(target.files) - 1}" in result
    assert app.calls[0][1] == target
    assert "not in any backup" in app.calls[0][2]
    files = verify_backup(target)
    assert {p.name: p.read_bytes() for p in env.save_dir.iterdir()} == {
        n: d for n, (d, _) in files.items()
    }
    assert [r[3] for r in rows(app)] == ["Manual"]


def test_restore_with_pre_restore_backup(env, app):
    target = create_backup(env.game, label="target", root=env.root, now=datetime(2026, 1, 1))
    (env.save_dir / (PREFIX + "state")).write_bytes(b"PStestgamePSstate\n{}")
    app.refresh(select=target.id)
    app.answers["restore"] = True  # Tick the pre-restore box.
    app.on_restore()
    pre = scan_backups(env.game, env.root).backups[0]
    assert pre.describe() in log_text(app)
    assert app.tree.set(target.id, "live") == "Live"
    assert [r[3] for r in rows(app)] == ["Pre-restore", "Manual"]


def test_restore_into_empty_folder_with_pre_restore_ticked(env, app):
    target = create_backup(env.game, label="target", root=env.root, now=datetime(2026, 1, 1))
    for p in env.save_dir.iterdir():
        p.unlink()
    app.refresh(select=target.id)
    app.answers["restore"] = True
    app.on_restore()
    assert [c[0] for c in app.calls] == ["restore"], app.calls
    assert "save folder has no Test Game saves" in app.calls[0][2]
    assert "save folder had no Test Game saves" in log_text(app)
    assert [r[3] for r in rows(app)] == ["Manual"]


def test_restore_declined_changes_nothing(env, app):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    (env.save_dir / (PREFIX + "state")).write_bytes(b"PStestgamePSstate\n{}")
    before = snapshot(env.save_dir)
    app.refresh(select=target.id)
    app.answers["restore"] = None
    app.on_restore()
    assert snapshot(env.save_dir) == before
    assert len(scan_backups(env.game, env.root).backups) == 1


def test_restore_disabled_while_game_runs(env, app):
    target = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    start_game(env, app)
    app.refresh(select=target.id)
    app.check_running()
    assert app.restore_btn.instate(["disabled"])
    assert app.game_statuses[0].cget("text") == "● Running"
    before = snapshot(env.save_dir)
    app.on_restore()
    assert app.calls == []
    assert "Restore blocked" in log_text(app)
    assert snapshot(env.save_dir) == before


def test_restore_logs_and_warns_when_game_starts_before_running_check(env, app):
    target = create_backup(env.game, root=env.root)
    app.refresh(select=target.id)
    assert app.restore_btn.instate(["!disabled"])
    start_game(env, app)
    app.restore_btn.invoke()
    ((kind, title, message),) = app.calls
    assert (kind, title) == ("error", "Restore blocked")
    assert "running" in message and message in log_text(app)


def test_delete_with_confirmation(env, app):
    b = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=b.id)
    app.answers["delete"] = False
    app.on_delete()
    assert b.path.exists()
    app.answers["delete"] = True
    app.on_delete()
    assert not b.path.exists()
    assert rows(app) == []
    assert app.calls == [("delete", b), ("delete", b)]


def test_delete_of_a_backup_pruned_behind_the_dialog_says_it_is_gone(env, app):
    b = create_backup(env.game, kind="auto", root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=b.id)
    # A poll can prune the backup while the confirmation is open.
    app.confirm_delete = lambda backup: shutil.rmtree(backup.path) or True
    app.on_delete()
    ((kind, title, message),) = app.calls
    assert (kind, title) == ("error", "Delete failed")
    assert "no longer exists" in message
    assert "Error: Delete failed" in log_text(app) and message in log_text(app)
    assert rows(app) == []


def test_edit_dialog_logs_edited_backup_and_changes(env, app):
    from choicesaves.savefile import parse_state

    source = create_backup(env.game, label="src", root=env.root, now=datetime(2026, 1, 1))
    before = snapshot(env.save_dir)
    app.refresh(select=source.id)
    assert not app.edit_btn.instate(["disabled"])
    dialog = app.on_edit()
    assert dialog.top.winfo_class() == "Choicesaves"
    assert dialog.vars["mystical"].get() == "35"
    dialog.vars["forceful"].set("77")
    dialog.label_var.set("check3")
    new = dialog.save()
    assert new is not None and new.label == "check3" and new.kind == "edited"
    name = PREFIX + "state"
    assert parse_state(verify_backup(new)[name][0], name).stats["forceful"] == "77"
    assert app.tree.selection() == (new.id,)
    assert "Restore this backup to use the edited stats" in app.restore_hint.cget("text")
    assert not app.calls
    assert new.describe() in log_text(app) and "Forceful: 20 → 77" in log_text(app)
    assert snapshot(env.save_dir) == before


def spinboxes(dialog):
    return [w for w in descendants(dialog.top) if isinstance(w, ttk.Spinbox)]


def widgets_by_text(parent, cls):
    """The widgets of one class inside parent, by their text."""
    return {w.cget("text"): w for w in descendants(parent) if isinstance(w, cls)}


def open_long_editor(env, make_app, monkeypatch, game_id, height):
    from choicesaves.savefile import StateSave

    monkeypatch.setenv("STEAM_ACCOUNT_ID", "1")
    monkeypatch.setattr(tk.Misc, "winfo_screenheight", lambda self: height)
    game = config.load_game(config.config_path(game_id))
    stats = {s.name: s.min for s in game.stats}
    files = {}
    for suffix in game.edit_saves:
        name = game.file_name(suffix)
        files[name] = (StateSave(name.encode(), {"stats": stats}).to_bytes(), 0o600)
    return open_mapped_editor(make_app, game, create_backup(game, files=files, root=env.root))


def open_mapped_editor(make_app, game, source):
    app = make_app([game])
    app.refresh(select=source.id)
    dialog = app.on_edit()
    top = dialog.top
    top.transient("")  # Map only the editor, since the test app's root is hidden.
    top.deiconify()
    top.update()
    return dialog


def assert_in_view(canvas, widget):
    x = widget.winfo_rootx() - canvas.winfo_rootx()
    y = widget.winfo_rooty() - canvas.winfo_rooty()
    assert 0 <= x and x + widget.winfo_width() <= canvas.winfo_width()
    assert 0 <= y and y + widget.winfo_height() <= canvas.winfo_height()


@pytest.mark.parametrize("height", [720, 1080, 1440])
@pytest.mark.parametrize("game_id", ["lordsofinfinity", "wayhaven3"])
def test_long_editor_keeps_save_visible_and_edits_last_stat(
    env, make_app, monkeypatch, game_id, height
):
    from choicesaves.savefile import parse_state

    dialog = open_long_editor(env, make_app, monkeypatch, game_id, height)
    original = verify_backup(dialog.backup)
    game = dialog.app.game
    top = dialog.top
    assert top.winfo_height() <= int(height * 0.8)
    boxes = spinboxes(dialog)
    assert len(boxes) == len(game.stats)
    stats = {s.name: s.min for s in game.stats}
    assert list(dialog.vars) == list(stats)
    buttons = widgets_by_text(top, ttk.Button)
    save = buttons["Save as new backup"]
    footer_y = save.winfo_rooty()
    entry = next(w for w in descendants(dialog.footer) if isinstance(w, ttk.Entry))
    bottom = top.winfo_rooty() + top.winfo_height()
    for widget in (entry, save, buttons["Cancel"]):
        assert widget.winfo_viewable()
        assert widget.winfo_rooty() + widget.winfo_height() <= bottom

    last = boxes[-1]
    last.event_generate("<FocusIn>")
    top.update()
    assert_in_view(dialog.canvas, last)
    assert save.winfo_rooty() == footer_y

    stat = game.stats[-1]
    last.set(str(stat.max))
    entry.insert(0, "last stat")
    save.invoke()
    new = dialog.app.selected()
    assert new.kind == "edited" and new.label == "last stat"
    assert new.changes == {stat.name: [stat.min, stat.max]}
    for name, (data, _) in verify_backup(new).items():
        assert parse_state(data, name).stats == {**stats, stat.name: stat.max}
    assert verify_backup(dialog.backup) == original


def test_edit_columns_keep_short_groups_whole_and_repeat_long_headings(env, make_app, monkeypatch):
    dialog = open_long_editor(env, make_app, monkeypatch, "lordsofinfinity", 600)
    boxes = spinboxes(dialog)
    assert len(boxes) == 43
    columns = list(dict.fromkeys(box.master for box in boxes))
    assert len(columns) > 1
    assert [c.winfo_x() for c in columns] == sorted(c.winfo_x() for c in columns)
    groups = {}
    for spec, box in zip(dialog.game.stats, boxes, strict=True):
        column = box.master
        row = box.grid_info()["row"]
        (name,) = column.grid_slaves(row=row, column=0)
        assert name.cget("text") == spec.label
        groups.setdefault(spec.group, set()).add(column)
    assert [group for group, cols in groups.items() if len(cols) > 1] == ["Relations"]
    headings = [
        w.cget("text")
        for w in descendants(dialog.rows_frame)
        if isinstance(w, ttk.Label) and str(w.cget("style")) == "Heading.TLabel"
    ]
    assert headings.count("Relations (cont.)") == len(groups["Relations"]) - 1
    assert [h for h in headings if not h.endswith("(cont.)")] == list(groups)


def test_edit_ungrouped_stats_fit_one_column_without_temp_legend(env, make_app, monkeypatch):
    dialog = open_long_editor(env, make_app, monkeypatch, "bloodmoney", 1080)
    assert len({box.master for box in spinboxes(dialog)}) == 1
    assert not any("temp:" in text for text in widgets_by_text(dialog.top, ttk.Label))


def test_edit_wheel_and_scrollbar_scroll_without_changing_stats(env, make_app, monkeypatch):
    dialog = open_long_editor(env, make_app, monkeypatch, "lordsofinfinity", 720)
    dialog.top.geometry("640x350")
    dialog.top.update()
    assert dialog.canvas.yview()[1] < 1 and dialog.canvas.xview()[1] < 1
    first = spinboxes(dialog)[0]
    first.event_generate("<Button-5>")
    dialog.top.update()
    assert dialog.canvas.yview()[0] > 0
    first.event_generate("<MouseWheel>", delta=120)
    dialog.top.update()
    assert dialog.canvas.yview()[0] == 0
    bar = dialog.scrollbar
    bar.tk.call(bar.cget("command"), "moveto", 1)
    dialog.top.update()
    assert dialog.canvas.yview()[1] == 1
    last = spinboxes(dialog)[-1]
    focus_widget(last)
    assert dialog.canvas.xview()[0] > 0
    assert_in_view(dialog.canvas, last)
    assert dialog.changed_values() == {}
    last.set("10")
    dialog.top.update()
    dialog.canvas.xview_moveto(1)
    dialog.top.update()
    (note,) = last.master.grid_slaves(row=last.grid_info()["row"], column=2)
    assert note.cget("text") == "was 0"
    assert_in_view(dialog.canvas, note)


def test_edit_focus_scrolls_a_hidden_column_into_view(env, make_app, monkeypatch):
    monkeypatch.setattr(tk.Misc, "winfo_screenwidth", lambda self: 500)
    dialog = open_long_editor(env, make_app, monkeypatch, "lordsofinfinity", 720)
    canvas = dialog.canvas
    first, *_, last = spinboxes(dialog)
    assert last.winfo_rootx() - canvas.winfo_rootx() > canvas.winfo_width()
    for box in (last, first):
        box.event_generate("<FocusIn>")
        dialog.top.update()
        assert_in_view(canvas, box)

    top = canvas.yview()
    first.event_generate("<Shift-Button-5>")
    assert canvas.xview()[0] > 0 and canvas.yview() == top
    first.event_generate("<Shift-Button-4>")
    assert canvas.xview()[0] == 0


def test_edit_shows_original_value_count_range_and_reset(env, make_app):
    dialog = open_mapped_editor(make_app, env.game, create_backup(env.game, root=env.root))
    box = spinboxes(dialog)[2]
    focus_widget(box)
    assert dialog.info.cget("text") == "Mystical: 0 to 100"
    labels = widgets_by_text(dialog.top, ttk.Label)
    assert any("temp:" in text for text in labels)
    name, note = labels["Mystical"], labels["temp 41"]
    box.set("035")
    assert dialog.change_count.cget("text") == "0 changed"
    assert note.cget("text") == "temp 41"
    box.set("65")
    dialog.top.update()
    assert note.cget("text") == "was 35"
    assert tkfont.Font(root=dialog.top, font=name.cget("font")).actual("weight") == "bold"
    assert dialog.change_count.cget("text") == "1 changed"
    dialog.vars["health"].set("60")
    assert dialog.change_count.cget("text") == "2 changed"
    widgets_by_text(dialog.footer, ttk.Button)["Reset"].invoke()
    assert dialog.changed_values() == {}
    assert dialog.change_count.cget("text") == "0 changed"
    assert box.get() == "35" and note.cget("text") == "temp 41"


def test_edit_disabled_stat_lists_reason_without_focus(env, make_app):
    stat = replace(env.game.stats[0], name="seen_intro", title="Intro")
    game = replace(env.game, stats=(stat,))
    dialog = open_mapped_editor(make_app, game, create_backup(game, root=env.root))
    (box,) = spinboxes(dialog)
    assert box.instate(["disabled"])
    labels = list(widgets_by_text(dialog.top, ttk.Label))
    assert "not editable" in labels
    assert any("Intro" in text and "boolean" in text for text in labels)


@pytest.mark.parametrize("event", ["<Control-Return>", "<Control-KP_Enter>"])
def test_edit_ctrl_enter_saves_focused_field(env, make_app, event):
    dialog = open_mapped_editor(make_app, env.game, create_backup(env.game, root=env.root))
    box = spinboxes(dialog)[0]
    focus_widget(box)
    box.set("150")
    box.event_generate(event)
    dialog.app.root.update()
    assert not dialog.top.winfo_exists()
    assert dialog.app.selected().changes == {"forceful": ["20", "100"]}


def test_edit_escape_asks_before_discarding_changes(env, make_app, monkeypatch):
    dialog = open_mapped_editor(make_app, env.game, create_backup(env.game, root=env.root))
    box = spinboxes(dialog)[0]
    focus_widget(box)
    box.set("70")
    answers = iter([False, True])
    monkeypatch.setattr(dialog, "confirm_discard", lambda: next(answers))
    box.event_generate("<Escape>")
    assert dialog.top.winfo_exists() and box.get() == "70"
    box.event_generate("<Escape>")
    assert not dialog.top.winfo_exists()
    assert scan_backups(env.game, env.root).backups == [dialog.backup]


@pytest.mark.parametrize(
    ("event", "typed", "expected"),
    [
        ("<FocusOut>", "150", "87"),
        ("<Return>", "-10", "-4"),
        ("<Return>", "52", "52"),
    ],
)
def test_edit_dialog_clamps_typed_values_on_field_exit_or_enter(
    env, make_app, event, typed, expected
):
    stat = replace(env.game.stat("forceful"), min=-4, max=87)
    game = replace(env.game, stats=(stat,))
    dialog = open_mapped_editor(make_app, game, create_backup(game, root=env.root))
    (box,) = spinboxes(dialog)
    box.focus_force()
    dialog.top.update()
    box.delete(0, tk.END)
    box.insert(0, typed)
    assert box.get() == typed
    box.event_generate(event)
    dialog.top.update()
    assert box.get() == expected


def test_edit_dialog_clamps_on_save_and_preserves_untouched_outlier(env, make_app):
    from choicesaves.savefile import parse_state

    # A lower cap puts the existing "devious" value above the new limit.
    stats = tuple(replace(s, max=10) if s.name == "devious" else s for s in env.game.stats)
    game = replace(env.game, stats=stats)
    source = create_backup(game, root=env.root)
    original = verify_backup(source)
    dialog = open_mapped_editor(make_app, game, source)
    boxes = spinboxes(dialog)
    boxes[1].focus_force()
    dialog.top.update()
    boxes[0].focus_set()
    dialog.top.update()
    assert dialog.vars["devious"].get() == "20"
    dialog.vars["forceful"].set("150")
    dialog.vars["health"].set("-10")
    new = dialog.save()
    assert new is not None, dialog.app.calls
    assert new.changes == {"forceful": ["20", "100"], "health": [54, 0]}
    files = verify_backup(new)
    for suffix in game.edit_saves:
        name = game.file_name(suffix)
        saved = parse_state(files[name][0], name).stats
        assert (saved["forceful"], saved["health"], saved["devious"]) == ("100", 0, "20")
    assert verify_backup(source) == original


def test_edit_value_clamped_back_to_the_old_value_is_not_a_change(env, make_app):
    stat = replace(env.game.stat("forceful"), max=20)  # the save holds "20"
    game = replace(env.game, stats=(stat,))
    dialog = open_mapped_editor(make_app, game, create_backup(game, root=env.root))
    (box,) = spinboxes(dialog)
    box.focus_force()
    dialog.top.update()
    dialog.vars["forceful"].set("150")
    assert dialog.change_count.cget("text") == "1 changed"
    box.event_generate("<Return>")
    assert box.get() == "20"
    assert dialog.change_count.cget("text") == "0 changed"
    assert dialog.save() is None
    assert "no stat was changed" in dialog.error_label.cget("text")


def test_edit_dialog_keeps_its_game_after_the_window_switches(env, make_app, two_games):
    app = make_app(two_games)
    source = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=source.id)
    dialog = app.on_edit()
    app.select_game(1)  # possible when the dialog's grab fails
    dialog.vars["forceful"].set("150")
    new = dialog.save()
    assert new is not None, app.calls
    assert (new.game, new.changes) == (env.game.id, {"forceful": ["20", "100"]})
    assert env.game.name in log_text(app) and two_games[1].name not in log_text(app)


def test_edit_dialog_rejects_bad_text(env, app):
    source = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=source.id)
    dialog = app.on_edit()
    dialog.vars["forceful"].set("abc")
    assert dialog.save() is None
    assert not app.calls
    assert "not a whole number" in dialog.error_label.cget("text")
    assert "not a whole number" in log_text(app)
    assert dialog.vars["forceful"].get() == "abc"
    dialog.top.destroy()
    assert len(scan_backups(env.game, env.root).backups) == 1


def test_edit_dialog_without_changes(env, app):
    source = create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=source.id)
    dialog = app.on_edit()
    assert dialog.save() is None
    assert not app.calls
    assert "no stat was changed" in dialog.error_label.cget("text")
    assert "no stat was changed" in log_text(app)
    dialog.top.destroy()


def add_scenes(env):
    shutil.copytree(SCENES, env.exe.parent / "scenes")


def answer_spoiler(app, trigger, key, *, skip=False):
    """Answer the real warning and check no page was visible behind it."""
    focus_widget(app.tree)
    seen = {}

    def respond(dialog):
        seen["windows"] = [w.title() for w in toplevels(app)]
        seen["focus"] = dialog.focus_get().cget("text")
        seen["warning"] = " ".join(widgets_by_text(dialog, ttk.Label))
        box = widgets_by_text(dialog, ttk.Checkbutton)["Don't ask again until Choice Saves closes"]
        seen["checked"] = box.instate(["selected"])
        if skip:
            box.invoke()
        dialog.focus_get().event_generate(f"<{key}>")
        seen["closed"] = not dialog.winfo_exists()

    gc.collect()
    answer_dialog(app, respond, find=lambda w: isinstance(w, ConfirmationDialog))
    trigger()
    warning = seen.pop("warning")
    assert "what each option on this save's page changes" in warning
    assert "options the game hides from you" in warning
    assert seen == {
        "windows": ["Spoiler warning"],
        "focus": "Show the page",
        "checked": False,
        "closed": True,
    }


def wait_for_page(window, expected):
    deadline = time.monotonic() + 5
    text = window.viewer.text
    while expected not in text.get("1.0", "end-1c"):
        if time.monotonic() >= deadline:
            pytest.fail(f"Expected {expected!r} in {text.get('1.0', 'end-1c')!r}")
        window.update()
        time.sleep(0.005)
    return text


def test_page_warning_then_selected_backup_code_and_values(env, app):
    add_scenes(env)
    assert app.page_btn.instate(["disabled"])
    backup = create_backup(env.game, root=env.root)
    (env.save_dir / env.game.main_file).write_bytes(b"not the backup")
    app.refresh(select=backup.id)
    answer_spoiler(app, app.page_btn.invoke, "Escape", skip=True)
    assert not toplevels(app)
    answer_spoiler(app, lambda: app.tree.event_generate("<Control-p>"), "Return")
    (window,) = toplevels(app)
    text = wait_for_page(window, "*finish")
    assert window.title() == "Current page – Test Game"
    assert window.winfo_class() == "Choicesaves"
    assert "Scene 2-test, line 2" in window.scene.cget("text")
    assert "No choice: line 9 asks for a number" in window.choice.cget("text")
    assert not window.options.get_children()
    assert text.cget("state") == "disabled"
    assert "start" in text.tag_names("1.0")
    lines = text.get("1.0", "end-1c").splitlines()
    assert lines[0].split() == ["2", "*set", "mystical", "%+10"]
    assert lines[-1].split() == ["16", "*finish"]
    table = window.variables
    items = table.get_children()
    values = [table.item(i, "values") for i in items]
    assert values[:2] == [("mystical", "35", "2"), ("health", "54", "3")]
    chapter = next(i for i in items if table.item(i, "values")[0] == "chapter")
    assert table.item(chapter, "values")[2] == "7 8"
    table.selection_set(chapter)
    window.update()
    for row in (6, 7):  # The first displayed line is scene line 2.
        use = text.search("chapter", f"{row}.0", f"{row}.end")
        assert "variable" in text.tag_names(use)
    assert "variable" not in text.tag_names(text.search("gold", "1.0"))
    x, y, _, _ = text.bbox("2.0")
    text.event_generate("<Button-1>", x=x, y=y)
    text.event_generate("<ButtonRelease-1>", x=x, y=y)
    window.update()
    assert window.uses.cget("text") == "Line 3 uses: health 54"
    focus_widget(text)
    text.event_generate("<Escape>")
    assert not toplevels(app)
    answer_spoiler(app, app.page_btn.invoke, "Escape")
    assert not toplevels(app)


def test_page_lists_each_option_and_its_changes_up_to_the_next_input(env, app):
    from choicesaves.gamefiles import load_scenes
    from choicesaves.option_effects import read_effects
    from choicesaves.savefile import parse_state

    add_scenes(env)
    path = env.save_dir / env.game.main_file
    save = parse_state(path.read_bytes(), path.name)
    save.stats["sceneName"] = "1-intro"
    save.data["lineNum"] = 0
    path.write_bytes(save.to_bytes())
    effects = read_effects(load_scenes(SCENES).scenes, save.data)
    app.on_backup()
    answer_spoiler(app, app.on_page, "Return")
    (window,) = toplevels(app)
    text = wait_for_page(window, "#Push through.")
    summary = window.choice.cget("text")
    assert "Choice at line 6, on this page." in summary
    assert "Before it: chapter 2 → 1 (line 1)" in summary
    assert "gold (temp) - → 5 (line 4)" in summary
    table = window.options
    parents = table.get_children()
    assert len(parents) == 3
    for parent, option in zip(parents, effects.options, strict=True):
        assert table.tk.getboolean(table.item(parent, "open"))
        assert table.item(parent, "text") == option.text
        assert table.item(parent, "values") == ("", "", str(option.place.line), option.shown)
        *changes, then = table.get_children(parent)
        assert table.item(then, "text") == effects.then_text(option.walk.stop)
        for item, change in zip(changes, option.walk.changes, strict=True):
            line = str(change.place.line)
            if change.place.scene != effects.scene:
                line = f"{change.place.scene}:{line}"
            assert table.item(item, "text") == change.name
            assert table.item(item, "values") == (
                statcli.value_text({change.name: change.before}, change.name),
                statcli.value_text({change.name: change.after}, change.name),
                line,
                "",
            )

    table.selection_set(parents[0])
    window.update()
    assert "line" in text.tag_names("7.0")
    push = {table.item(i, "text"): i for i in table.get_children(parents[0])}
    table.selection_set(push["trust"])
    window.update()
    assert "line" not in text.tag_names("7.0")
    assert "line" in text.tag_names("21.0")
    assert text.dlineinfo("21.0")
    assert window.uses.cget("text").startswith("Line 21 uses: trust")
    position = text.yview()
    table.selection_set(push["chapter"])  # Line 1 of another scene.
    window.update()
    assert text.yview() == position
    assert "line" in text.tag_names("21.0")


def test_page_hidden_option_with_unknown_temp_and_unchanged_option(env, app):
    add_scenes(env)
    (env.exe.parent / "scenes/2-test.txt").write_text(
        "*label start\n"
        "*choice\n"
        "  *if (health < 0) #Risk it.\n"
        "    *temp roll 0\n"
        "    *rand roll 1 6\n"
        "    *if roll = 1\n"
        "      *ending\n"
        "    *goto start\n"
        "  #Wait.\n"
        "    *goto start\n"
    )
    app.on_backup()
    answer_spoiler(app, app.on_page, "Return")
    (window,) = toplevels(app)
    text = wait_for_page(window, "#Risk it.")
    assert "Nothing changes before it." in window.choice.cget("text")
    table = window.options
    risk, wait = table.get_children()
    assert table.item(risk, "values") == ("", "", "3", "no: needs health < 0")
    roll, stop = table.get_children(risk)
    assert table.item(roll, "text") == "roll (temp)"
    assert table.item(roll, "values") == ("-", "?", "5", "")
    assert table.item(stop, "text") == "stops at line 6: needs roll, which is random (line 5)"
    (then,) = table.get_children(wait)
    assert table.item(then, "text") == "then this choice again"
    table.selection_set(then)
    window.update()
    assert "line" in text.tag_names("1.0")  # Code starts at scene line 2.


def test_page_long_summary_and_option_leave_room_for_the_list_and_code(env, app):
    add_scenes(env)
    temps = "".join(f"*temp counter{i} 1\n" for i in range(80))
    option = "Keep walking " * 80 + "until sunset."
    (env.exe.parent / "scenes/2-test.txt").write_text(
        f"*label start\n{temps}*choice\n  *if (health < 0) #{option}\n    *ending\n"
        "  #Rest.\n    *ending\n"
    )
    app.on_backup()
    answer_spoiler(app, app.on_page, "Return")
    (window,) = toplevels(app)
    window.geometry("900x600")
    text = wait_for_page(window, "#Rest.")
    assert "counter79 (temp)" in window.choice.cget("text")
    table = window.options
    walk, rest = table.get_children()
    assert not window._full_text.winfo_ismapped()
    table.selection_set(walk)
    window.update()
    assert window._full_text.winfo_ismapped()
    assert option in window._full_text.cget("text")
    x, _, width, _ = table.bbox(walk, "Shown")
    assert x + width <= table.winfo_width()
    assert text.dlineinfo("82.0")  # The selected option after 80 temps and *choice.
    table.selection_set(rest)
    window.update()
    assert not window._full_text.winfo_ismapped()


def test_page_choice_after_a_page_break_above_the_displayed_code(env, app):
    from choicesaves.savefile import parse_state

    add_scenes(env)
    scene = env.exe.parent / "scenes/2-test.txt"
    scene.write_text(
        "*label start\n*choice\n  #Wait.\n    *goto again\n"
        "*label again\nYou wait.\n*page_break\n" + "More text.\n" * 40 + "*goto start\n"
    )
    path = env.save_dir / env.game.main_file
    save = parse_state(path.read_bytes(), path.name)
    save.data["lineNum"] = 4
    path.write_bytes(save.to_bytes())
    app.on_backup()
    answer_spoiler(app, app.on_page, "Return")
    (window,) = toplevels(app)
    text = wait_for_page(window, "You wait.")
    assert "Choice at line 2, 1 page on." in window.choice.cget("text")
    text.yview_moveto(1)
    position = text.yview()
    (wait,) = window.options.get_children()
    window.options.selection_set(wait)
    window.update()
    assert text.yview() == position
    assert not text.tag_ranges("line")
    assert not window.uses.cget("text")


def test_page_opt_out_opens_separate_windows_for_jump_and_bad_line(env, app, monkeypatch):
    from choicesaves.savefile import parse_state

    add_scenes(env)
    path = env.save_dir / env.game.main_file
    save = parse_state(path.read_bytes(), path.name)
    save.stats["sceneName"] = "1-intro"
    save.data["lineNum"] = 32
    path.write_bytes(save.to_bytes())
    app.on_backup()
    answer_spoiler(app, lambda: app.row_menu.invoke("Current page…"), "Return", skip=True)
    (first,) = toplevels(app)
    wait_for_page(first, "*set chapter 2")
    assert "Scene 2-test, line 1" in first.scene.cget("text")
    assert "after *goto_scene 2-test at 1-intro line 33" in first.scene.cget("text")

    save.data["lineNum"] = 999
    path.write_bytes(save.to_bytes())
    app.on_backup()
    monkeypatch.setattr(gui, "ConfirmationDialog", lambda *a, **k: pytest.fail("Asked again"))
    gc.collect()  # Finalize the closed dialog's Tk variables before the next worker runs.
    app.on_page()
    original, second = toplevels(app)
    assert original is first
    wait_for_page(second, "line 1000 is past the end")
    assert not second.variables.get_children()


def test_page_follows_new_and_existing_backups_only_when_opened_live(
    env, make_app, two_games, clock, monkeypatch
):
    from choicesaves.savefile import parse_state

    add_scenes(env)
    app = make_app(two_games)
    path = env.save_dir / env.game.main_file
    initial = path.read_bytes()
    save = parse_state(initial, path.name)
    save.stats["sceneName"] = "bonus"
    path.write_bytes(save.to_bytes())
    older = create_backup(env.game, root=env.root, label="Older")
    path.write_bytes(initial)
    live = create_backup(env.game, root=env.root, label="Original")
    app.refresh(select=live.id)
    answer_spoiler(app, app.on_page, "Return")
    (following,) = toplevels(app)
    live_text = wait_for_page(following, "*set mystical")
    assert "Following game" in following.backup_line.cget("text")
    app.refresh(select=older.id)
    monkeypatch.setattr(app, "confirm_page", lambda: True)
    app.on_page()
    _, pinned = toplevels(app)
    pinned_text = wait_for_page(pinned, "*set bonus_points")
    assert "Following game" not in pinned.backup_line.cget("text")
    monkeypatch.setattr(app, "confirm_page", lambda: pytest.fail("Asked again"))

    start_game(env, app)
    save.stats["sceneName"] = "1-intro"
    save.stats["forceful"] = 42
    path.write_bytes(save.to_bytes())
    poll_once(app)
    assert not auto_ids(env)
    assert "*set mystical" in live_text.get("1.0", "end")
    poll_once(app)
    wait_for_page(following, "#Push through.")
    assert "Choice at line 6" in following.choice.cget("text")
    options = following.options
    push = options.get_children()[0]
    assert options.item(push, "text") == "Push through."
    assert options.item(options.get_children(push)[0], "values")[0] == "42"
    assert not pinned.options.get_children()
    auto = app.backups[auto_ids(env)[0]]
    assert f"{auto.describe()} · Auto" in following.backup_line.cget("text")
    table = following.variables
    assert ("forceful", "42", "8") in [table.item(i, "values") for i in table.get_children()]
    assert "*set bonus_points" in pinned_text.get("1.0", "end")

    app.game_buttons[1].invoke()
    path.write_bytes(initial)
    poll_once(app)
    poll_once(app)
    wait_for_page(following, "*set mystical")
    assert not options.get_children()
    assert "No choice" in following.choice.cget("text")
    assert f"{live.describe()} · Manual" in following.backup_line.cget("text")
    assert auto_ids(env) == [auto.id]
    assert "*set bonus_points" in pinned_text.get("1.0", "end")
    assert toplevels(app) == [following, pinned]


def test_page_follows_save_that_settles_during_spoiler_warning(env, app, clock, monkeypatch):
    from choicesaves.savefile import parse_state

    add_scenes(env)
    app.on_backup()
    start_game(env, app)

    def confirm_after_save():
        path = env.save_dir / env.game.main_file
        save = parse_state(path.read_bytes(), path.name)
        save.stats["sceneName"] = "1-intro"
        path.write_bytes(save.to_bytes())
        poll_once(app)
        poll_once(app)
        return True

    monkeypatch.setattr(app, "confirm_page", confirm_after_save)
    app.on_page()
    (window,) = toplevels(app)
    wait_for_page(window, "#Push through.")
    assert "Following game" in window.backup_line.cget("text")


def test_page_following_game_shows_a_restored_backup(env, app, monkeypatch):
    from choicesaves.savefile import parse_state

    add_scenes(env)
    path = env.save_dir / env.game.main_file
    initial = path.read_bytes()
    save = parse_state(initial, path.name)
    save.stats["sceneName"] = "bonus"
    path.write_bytes(save.to_bytes())
    older = create_backup(env.game, root=env.root, label="Older")
    path.write_bytes(initial)
    live = create_backup(env.game, root=env.root, label="Original")
    app.refresh(select=live.id)
    monkeypatch.setattr(app, "confirm_page", lambda: True)
    app.on_page()
    (window,) = toplevels(app)
    wait_for_page(window, "*set mystical")
    app.refresh(select=older.id)
    app.on_restore()
    wait_for_page(window, "*set bonus_points")
    assert window.backup_line.cget("text").endswith(f"{older.describe()} · Manual · Following game")


def test_page_columns_fit_the_widest_cell(app):
    from choicesaves.page_window import _CELL_PAD, _column_widths

    font = tkfont.nametofont("TkDefaultFont")
    long = "a long saved text value"
    rows = [("x", "-", str(n)) for n in range(20)] + [("x", "12345", long)]
    widths = _column_widths(rows, (125, 1, 50))
    assert widths == [125, font.measure("12345") + _CELL_PAD, font.measure(long) + _CELL_PAD]


def test_page_clears_old_details_after_read_error_and_recovers(env, app, clock):
    add_scenes(env)
    scene = env.exe.parent / "scenes/2-test.txt"
    before_input = scene.read_text().split("*input_number")[0]
    scene.write_text(before_input + "*choice\n  #End.\n    *ending\n")
    app.on_backup()
    answer_spoiler(app, app.on_page, "Return", skip=True)
    (window,) = toplevels(app)
    text = wait_for_page(window, "*set mystical")
    assert window.options.get_children()
    x, y, _, _ = text.bbox("2.0")
    text.event_generate("<Button-1>", x=x, y=y)
    text.event_generate("<ButtonRelease-1>", x=x, y=y)
    assert window.uses.cget("text") == "Line 3 uses: health 54"
    start_game(env, app)
    path = env.save_dir / env.game.main_file
    initial = path.read_bytes()
    play_page(env, 3)  # A save without a scene name.
    poll_once(app)
    poll_once(app)
    wait_for_page(window, "save names no scene")
    assert not window.choice.cget("text")
    assert not window.options.get_children()
    assert not window.scene.cget("text")
    assert not window.uses.cget("text")
    assert not window.variables.get_children()
    path.write_bytes(initial)
    poll_once(app)
    poll_once(app)
    wait_for_page(window, "*set mystical")
    assert window.variables.get_children()
    assert window.options.get_children()


def test_page_late_read_cannot_replace_newer_save(env, app, clock, monkeypatch):
    add_scenes(env)
    app.on_backup()
    release = threading.Event()
    started = threading.Event()
    workers = []
    read = current_page.read_page

    def slow_initial_read(scenes, save):
        if "sceneName" in save["stats"]:
            workers.append(threading.current_thread())
            started.set()
            if not release.wait(5):
                raise TimeoutError("First page was never released")
        return read(scenes, save)

    monkeypatch.setattr(current_page, "read_page", slow_initial_read)
    try:
        answer_spoiler(app, app.on_page, "Return", skip=True)
        assert started.wait(2)
        (window,) = toplevels(app)
        start_game(env, app)
        play_page(env, 3)
        poll_once(app)
        poll_once(app)
        text = wait_for_page(window, "save names no scene")
    finally:
        release.set()
    workers[0].join(timeout=2)
    assert not workers[0].is_alive()
    app.root.after(100)  # Allow a pending result check to run.
    app.root.update()
    assert "save names no scene" in text.get("1.0", "end")


def test_page_missing_state_never_falls_back_to_live_saves(env, app):
    add_scenes(env)
    files = backups.read_save_dir(env.game)
    del files[env.game.main_file]
    backup = create_backup(env.game, files=files, root=env.root)
    app.refresh(select=backup.id)
    answer_spoiler(app, app.page_btn.invoke, "Return")
    (window,) = toplevels(app)
    wait_for_page(window, "has no 'state' save")
    assert not window.variables.get_children()


def start_stats(app, trigger):
    # Finalize previous tests' Tk variables on this thread before starting a worker.
    gc.collect()
    trigger()


def invoke_stats(app):
    start_stats(app, app.stats_btn.invoke)


def finished_stats(app):
    log = log_text(app)
    return log.count("Stats report ready.") + log.count("Cannot show stats for ")


def wait_for_stats(app, reports=1):
    """Wait until the log shows this many finished reports in all."""
    deadline = time.monotonic() + 5
    while finished_stats(app) < reports:
        if time.monotonic() >= deadline:
            pytest.fail(f"Stats did not finish: {log_text(app)}")
        app.root.update()
        time.sleep(0.005)


def rebuild(app, action):
    """Run action and wait until one more report has finished."""
    reports = finished_stats(app) + 1
    action()
    wait_for_stats(app, reports)


def open_stats(app):
    """Open the Stats window from the main window and wait for its report."""
    invoke_stats(app)
    wait_for_stats(app)
    (window,) = toplevels(app)
    return window


def cli_stats(app, capsys, *options):
    assert statcli.main([app.game.id, "--games-dir", str(app.games_dir), *options]) == 0
    return capsys.readouterr().out.removesuffix("\n")


def test_stats_window_shows_selected_games_cli_report(env, make_app, two_games, capsys):
    add_scenes(env)
    app = make_app(two_games[::-1])
    app.game_buttons[1].invoke()
    expected = cli_stats(app, capsys)

    window = open_stats(app)
    assert not app.calls
    assert window.winfo_class() == "Choicesaves"
    viewer = window.viewer
    assert "Stat table" in viewer.jump.cget("values")
    text = viewer.text
    assert text.get("1.0", "end-1c") == expected
    assert text.cget("state") == "disabled"
    assert tkfont.Font(root=app.root, font=text.cget("font")).metrics("fixed")
    assert text.cget("yscrollcommand") and text.cget("xscrollcommand")
    window.geometry("400x200")
    window.update_idletasks()
    text.yview_moveto(1)
    text.xview_moveto(1)
    assert text.yview()[0] > 0
    assert text.xview()[0] > 0


def test_stats_reads_hidden_backup_and_toggles_all_like_cli(env, app, capsys):
    add_scenes(env)
    backup = create_backup(env.game, root=env.root, label="Dawn", kind="auto")
    play_page(env, 7)
    create_backup(env.game, root=env.root, label="Evening")
    app.refresh()
    app.filter_buttons["Kept"].invoke()
    assert not app.tree.exists(backup.id)
    before = snapshot(backup.files_dir)

    window = open_stats(app)
    source = window.source
    assert source.get() == "Live saves"
    assert source.instate(["readonly"])
    assert "Read from (--save-dir)" in widgets_by_text(window, ttk.Label)
    assert window.show_all.cget("text") == "Show text and true/false (--all)"
    gc.collect()  # a check box whose variable is collected falls back to half-ticked
    for box in (window.show_all, window.viewer.match_case):
        assert box.instate(["!alternate", "!selected"])  # drawn clear, not half-ticked
    labels = source.cget("values")
    assert len(labels) == 3
    target = next(i for i, label in enumerate(labels) if "Dawn" in label)
    assert backup.when in labels[target] and "Auto" in labels[target]

    source.current(target)
    rebuild(app, lambda: source.event_generate("<<ComboboxSelected>>"))
    text = window.viewer.text
    options = ["--save-dir", str(backup.files_dir)]
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, *options)
    rebuild(app, window.show_all.invoke)
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, *options, "--all")
    assert "Ana Ló" in text.get("1.0", "end-1c")
    assert snapshot(backup.files_dir) == before

    source.current(0)
    rebuild(app, lambda: source.event_generate("<<ComboboxSelected>>"))
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, "--all")
    play_page(env, 9)
    focus_widget(window.viewer.find)
    rebuild(app, lambda: window.viewer.find.event_generate("<F5>"))
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, "--all")


def test_stats_row_menu_distinguishes_identical_backup_names_after_refresh(env, app, capsys):
    add_scenes(env)
    now = datetime(2026, 1, 1)
    target = create_backup(env.game, root=env.root, label="Duel", now=now)
    create_backup(env.game, root=env.root, label="Duel", now=now)
    app.refresh(select=target.id)
    start_stats(app, lambda: app.row_menu.invoke("Stats for this backup…"))
    wait_for_stats(app)
    (window,) = toplevels(app)
    live, first, second = window.source.cget("values")
    assert live == "Live saves" and first != second
    assert "Duel" in window.source.get()
    text = window.viewer.text
    options = ["--save-dir", str(target.files_dir)]
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, *options)

    # A backup can disappear while its Stats window is open.
    app.on_delete()
    assert not target.path.exists()
    focus_widget(text)
    rebuild(app, lambda: text.event_generate("<F5>"))
    assert "save folder not found" in text.get("1.0", "end-1c")
    assert text.get("1.0", "end-1c") == cli_stats(app, capsys, *options)


def test_stats_source_list_logs_a_lasting_scan_failure_once(env, app, monkeypatch):
    create_backup(env.game, root=env.root, label="Dawn")
    app.refresh()
    monkeypatch.setattr(statcli, "report_text", lambda inputs, *, show_all: "Report")
    window = open_stats(app)
    labels = window.source.cget("values")

    def denied(game, root):
        raise PermissionError("denied")

    monkeypatch.setattr(stats_window, "scan_backups", denied)
    for _ in range(2):  # Tk runs this each time the list opens.
        window.tk.call(window.source.cget("postcommand"))
    assert log_text(app).count("Cannot list backups: denied") == 1
    assert window.source.cget("values") == labels

    monkeypatch.setattr(stats_window, "scan_backups", scan_backups)
    window.tk.call(window.source.cget("postcommand"))
    window.tk.call(window.source.cget("postcommand"))
    assert log_text(app).count("Backups can be listed again.") == 1


def test_stats_late_report_cannot_overwrite_new_options(app, monkeypatch):
    release = threading.Event()
    started = threading.Event()
    workers = []

    def report(inputs, *, show_all):
        if show_all:
            return "All stats"
        workers.append(threading.current_thread())
        started.set()
        if not release.wait(5):
            raise TimeoutError("First report was never released")
        return "Numeric only"

    monkeypatch.setattr(statcli, "report_text", report)
    try:
        invoke_stats(app)
        assert started.wait(2)
        (window,) = toplevels(app)
        window.show_all.invoke()
        wait_for_stats(app)
        assert window.viewer.text.get("1.0", "end-1c") == "All stats"
        assert log_text(app).count("Building stats…") == 1  # one build, then its replacement
    finally:
        release.set()
    workers[0].join(timeout=2)
    assert not workers[0].is_alive()
    # Allow the next poll to handle any queued result from the superseded build.
    app.root.after(stats_window.STATS_POLL_MS + 1)
    app.root.update()
    assert window.viewer.text.get("1.0", "end-1c") == "All stats"


def test_stats_build_keeps_tk_responsive_and_reports_original_game(
    env, make_app, two_games, monkeypatch
):
    app = make_app(two_games)
    started = threading.Event()
    release = threading.Event()
    report = "Magic magic\n\nWarnings\n  Check MAGIC"

    def blocked_build(inputs, *, show_all):
        started.set()
        if not release.wait(5):
            raise TimeoutError("Tk did not release the report build")
        return report

    monkeypatch.setattr(statcli, "report_text", blocked_build)
    try:
        invoke_stats(app)
        assert started.wait(2)
        app.root.after(0, app.select_game, 1)
        app.root.update()
        assert app.game.id == "other"
        assert env.game.name in log_text(app)
        (window,) = toplevels(app)
        assert window.winfo_ismapped()
        assert env.game.name in window.title()
        viewer = window.viewer
        assert viewer.text.get("1.0", "end-1c") == f"Building stats for {env.game.name}…"
        viewer.find.insert(0, "magic")
    finally:
        release.set()
        wait_for_stats(app)

    assert not app.calls
    assert toplevels(app) == [window]
    assert viewer.text.get("1.0", "end-1c") == report
    assert viewer.count.cget("text") == "1 of 3"
    assert len(viewer.text.tag_ranges("match")) == 6


def test_stats_closing_slow_window_leaves_second_report_alone(make_app, two_games, monkeypatch):
    app = make_app(two_games)
    release = threading.Event()

    def report(inputs, *, show_all):
        if inputs.config == two_games[0] and not release.wait(5):
            raise TimeoutError("First report was never released")
        return inputs.title

    monkeypatch.setattr(statcli, "report_text", report)
    try:
        invoke_stats(app)
        (slow,) = toplevels(app)
        app.select_game(1)
        invoke_stats(app)
        wait_for_stats(app)
        _, fast = toplevels(app)
        text = fast.viewer.text
        assert text.get("1.0", "end-1c") == "Other Game (other)"
        find = slow.viewer.find
        focus_widget(find)
        find.event_generate("<Escape>")
        assert not slow.winfo_exists()
    finally:
        release.set()
    wait_for_stats(app, reports=2)
    assert toplevels(app) == [fast]
    assert text.get("1.0", "end-1c") == "Other Game (other)"


def test_stats_find_navigation_case_and_copy(app, monkeypatch, clipboard):
    report = "a.b axb A.B a.b"
    monkeypatch.setattr(statcli, "report_text", lambda inputs, *, show_all: report)
    window = open_stats(app)
    viewer = window.viewer
    text = viewer.text
    focus_widget(text)
    text.event_generate("<Control-a>")
    text.event_generate("<Control-c>")
    assert clipboard == [report]

    text.event_generate("<Control-f>")
    window.update()
    assert window.focus_get() == viewer.find
    viewer.find.insert(0, "a.b")
    assert viewer.count.cget("text") == "1 of 3"
    viewer.find.event_generate("<Return>")
    assert viewer.count.cget("text") == "2 of 3"
    assert text.get("current.first", "current.last") == "A.B"
    viewer.find.event_generate("<Shift-Return>")
    viewer.find.event_generate("<Shift-Return>")
    assert viewer.count.cget("text") == "3 of 3"
    viewer.match_case.invoke()
    assert viewer.count.cget("text") == "1 of 2"
    viewer.find.insert("end", "z")
    assert viewer.count.cget("text") == "0 of 0"
    assert not text.tag_ranges("current")
    viewer.find.delete(0, "end")
    assert viewer.count.cget("text") == ""
    assert not text.tag_ranges("match")
    viewer.find.insert(0, "axb")
    assert viewer.count.cget("text") == "1 of 1"


def test_stats_jump_to_sections_ignores_indented_lines(app, monkeypatch):
    report = (
        "Title\n\n  notes\n\nWarnings\n"
        + "  warning\n" * 100
        + "\nConfig check (a.json)\n\nScenes used: a, b"
    )
    monkeypatch.setattr(statcli, "report_text", lambda inputs, *, show_all: report)
    window = open_stats(app)
    viewer = window.viewer
    jump = viewer.jump
    assert tuple(jump.cget("values")) == ("Warnings", "Config check (a.json)", "Scenes used")
    target = viewer.text.search("Config check", "1.0")
    assert not viewer.text.bbox(target)
    jump.current(1)
    jump.event_generate("<<ComboboxSelected>>")
    window.update()
    assert viewer.text.bbox(target)


def test_stats_missing_scenes_shows_error_on_main_thread(app, monkeypatch):
    threads = []
    set_text = TextViewer.set_text

    def record_thread(viewer, content, sections=()):
        threads.append(threading.current_thread())
        set_text(viewer, content, sections)

    monkeypatch.setattr(TextViewer, "set_text", record_thread)
    viewer = open_stats(app).viewer
    message = viewer.text.get("1.0", "end-1c")
    assert threads[-1] is threading.main_thread()
    assert "no ChoiceScript scenes found" in message
    assert "Traceback" not in message
    assert viewer.jump.instate(["disabled"])  # error text has no sections
    assert "no ChoiceScript scenes found" in log_text(app)
    assert not app.calls


def test_stats_bug_shows_its_traceback(env, app, monkeypatch, capsys):
    add_scenes(env)

    def broken(inputs):
        raise ZeroDivisionError("a bug")

    monkeypatch.setattr(statcli, "build_report", broken)
    window = open_stats(app)
    assert not app.calls
    assert env.game.name in window.title()
    text = window.viewer.text
    message = text.get("1.0", "end-1c")
    assert "Traceback" in message and "ZeroDivisionError: a bug" in message
    assert "ZeroDivisionError: a bug" in capsys.readouterr().err
    assert "ZeroDivisionError: a bug" in log_text(app)


def test_stats_worker_that_ends_without_a_result_shows_error(env, app, monkeypatch):
    monkeypatch.setattr(stats_window, "_build_stats", lambda inputs, show_all, results: None)
    window = open_stats(app)
    assert not app.calls
    text = window.viewer.text
    assert "The report stopped without a result." in text.get("1.0", "end-1c")
    assert "The report stopped without a result." in log_text(app)


def test_open_save_file(env, app):
    before = snapshot(env.save_dir)
    app.on_open_save()
    assert app.calls == [("open", env.save_dir / (PREFIX + "state"))]
    assert "Opened" in log_text(app)
    assert snapshot(env.save_dir) == before


def test_log_records_repeated_user_errors_alongside_dialogs(env, app):
    (env.save_dir / (PREFIX + "state")).unlink()
    app.on_open_save()
    app.on_open_save()
    assert [c[0] for c in app.calls] == ["error", "error"]
    assert "not found" in app.calls[0][2]
    assert log_text(app).count("Error: Cannot open save file") == 2
    assert str(env.save_dir / (PREFIX + "state")) in log_text(app)


def test_open_save_file_without_xdg_open(env, app):
    def missing(path):
        raise FileNotFoundError("xdg-open")

    app.open_path = missing
    app.on_open_save()
    assert [c[0] for c in app.calls] == ["error"]
    assert "xdg-open" in app.calls[0][2]


def test_sidebar_tracks_each_game_and_switches_backups(env, make_app, two_games):
    first, other = two_games
    target = create_backup(first, label="first", root=env.root)
    second = create_backup(other, label="second", root=env.root)
    app = make_app(two_games)
    assert [button.cget("text") for button in app.game_buttons] == ["Test Game", "Other Game"]
    app.refresh(select=target.id)
    run_game(app.proc, other.executable)
    poll_once(app)
    assert [label.cget("text") for label in app.game_statuses] == ["Not running", "● Running"]
    assert app.restore_btn.instate(["!disabled"])
    assert [row[1] for row in rows(app)] == ["first"]

    app.game_buttons[1].invoke()
    assert [row[1] for row in rows(app)] == ["second"]
    assert app.root.title() == "Choice Saves – Other Game"
    assert app.game_title.cget("text") == "Other Game"
    assert app.folder_entry.get().startswith("~/")
    assert os.path.expanduser(app.folder_entry.get()) == str(other.save_dir)
    app.tree.selection_set(second.id)
    app.root.update()
    assert app.restore_btn.instate(["disabled"])


def test_unreadable_process_list_marks_every_game_unknown(make_app, two_games, tmp_path):
    app = make_app(two_games)
    app.proc.rename(tmp_path / "proc-gone")
    poll_once(app)
    assert app.game_state == "unknown"
    assert [s.cget("text") for s in app.game_statuses] == ["⚠ Cannot tell if running"] * 2
    lines = log_text(app).splitlines()
    for game in two_games:
        assert sum(game.name in line and "Error:" in line for line in lines) == 1


def test_sidebar_failed_check_blocks_only_that_game(env, make_app, two_games):
    target = create_backup(env.game, root=env.root)
    other = create_backup(two_games[1], root=env.root)
    app = make_app(two_games)
    app.refresh(select=target.id)
    env.exe.unlink()
    poll_once(app)
    assert app.game_statuses[0].cget("text") == "⚠ Cannot tell if running"
    assert app.game_statuses[1].cget("text") == "Not running"
    assert app.restore_btn.instate(["disabled"])
    app.on_restore()
    assert not app.calls
    assert "Restore blocked" in log_text(app) and str(env.exe) in log_text(app)
    app.game_buttons[1].invoke()
    app.refresh(select=other.id)
    assert app.restore_btn.instate(["!disabled"])


def test_sidebar_scrolls_with_the_mouse_wheel(env, make_app):
    games = [replace(env.game, id=f"game{i}", name=f"Game {i}") for i in range(12)]
    app = make_app(games)
    app.root.geometry("760x440")
    app.root.deiconify()
    app.root.update()
    canvas = app.sidebar_canvas
    assert canvas.yview()[1] < 1
    app.game_statuses[0].event_generate("<Button-5>")
    app.root.update()
    assert canvas.yview()[0] > 0
    app.game_buttons[0].event_generate("<MouseWheel>", delta=120)
    app.root.update()
    assert canvas.yview()[0] == 0
    assert app.game == games[0]


def test_sidebar_arrow_keys_change_game_and_remember_selection(make_app, two_games, last_game_file):
    app = make_app(two_games)
    focus_widget(app.game_buttons[0])
    app.game_buttons[0].event_generate("<Down>")
    app.root.update()
    assert app.game == two_games[1]
    assert last_game_file.read_text() == "other\n"
    app.root.focus_get().event_generate("<Up>")
    app.root.update()
    assert app.game == two_games[0]
    assert last_game_file.read_text() == "testgame\n"


def test_sidebar_layout_keeps_game_actions_above_backup_list(app):
    app.root.geometry("760x440")
    app.root.deiconify()
    app.root.update()
    assert ttk.Style(app.root).theme_use() == "clam"
    assert app.root.minsize() == (760, 440)
    assert app.folder_entry.instate(["readonly"])
    assert app.game_buttons[0].winfo_rootx() < app.tree.winfo_rootx()
    for button in (app.backup_btn, app.stats_btn):
        assert button.winfo_rooty() < app.folder_entry.winfo_rooty()
    for widget in (app.folder_entry, app.open_btn, app.refresh_btn):
        assert widget.winfo_rooty() < app.tree.winfo_rooty()
    assert app.restore_btn.winfo_ismapped()
    assert app.delete_btn.winfo_width() >= app.delete_btn.winfo_reqwidth()
    (scrollbar,) = [w for w in app.tree.master.winfo_children() if isinstance(w, ttk.Scrollbar)]
    assert str(scrollbar.cget("orient")) == "vertical"
    assert scrollbar.winfo_ismapped()


def test_opens_on_last_game(make_app, two_games, last_game_file):
    last_game_file.parent.mkdir()
    last_game_file.write_text("other\n")
    app = make_app(two_games)
    assert app.game_buttons[1].instate(["selected"])
    assert app.game.id == "other"
    assert app.game_statuses[1].cget("text") == "Not running"


def test_unknown_last_game_opens_the_first(make_app, two_games, last_game_file):
    last_game_file.parent.mkdir()
    last_game_file.write_text("uninstalled\n")
    app = make_app(two_games)
    assert app.game_buttons[0].instate(["selected"])


def test_picking_a_game_remembers_it_as_last_game(make_app, two_games, last_game_file):
    app = make_app(two_games)
    assert not last_game_file.exists()  # nothing is written at startup
    app.game_buttons[1].invoke()
    assert app.game.id == "other"
    assert last_game_file.read_text() == "other\n"
    assert make_app(two_games).game.id == "other"


def test_last_game_write_failure_shows_in_log(make_app, two_games, last_game_file):
    last_game_file.mkdir(parents=True)  # a folder where the file should be
    app = make_app(two_games)
    assert app.game_buttons[0].instate(["selected"])
    app.game_buttons[1].invoke()
    assert app.game.id == "other"
    assert "Could not remember the selected game" in log_text(app)
    assert app.calls == []


def test_log_keeps_folder_errors_across_game_changes_and_records_recovery(env, make_app, two_games):
    create_backup(env.game, root=env.root, now=datetime(2026, 1, 1))
    junk = env.root / "testgame" / "junk"
    junk.mkdir()
    app = make_app(two_games)
    error = log_text(app)
    assert "could not be read" in error and env.game.name in error
    app.game_buttons[1].invoke()
    app.game_buttons[0].invoke()
    assert log_text(app) == error
    junk.rmdir()
    app.refresh()
    app.refresh()
    (recovery,) = log_text(app).splitlines()[len(error.splitlines()) :]
    assert env.game.name in recovery and "Error:" not in recovery


def test_edit_dialog_shows_group_headings(env, app):
    groups = {"forceful": "Body", "devious": "Body", "mystical": "Mind", "health": "Mind"}
    stats = tuple(replace(s, group=groups.get(s.name)) for s in env.game.stats)
    app.games[0] = replace(env.game, stats=stats)
    source = create_backup(app.game, root=env.root, now=datetime(2026, 1, 1))
    app.refresh(select=source.id)
    dialog = app.on_edit()
    frame = spinboxes(dialog)[0].master
    labels = sorted(
        (w for w in frame.grid_slaves(column=0) if isinstance(w, ttk.Label)),
        key=lambda w: int(w.grid_info()["row"]),
    )
    assert [w.cget("text") for w in labels] == [
        "Body",
        "Forceful",
        "Devious",
        "Mind",
        "Mystical",
        "Health",
        "Otavia",
    ]
    headings = [w.cget("text") for w in labels if str(w.cget("style")) == "Heading.TLabel"]
    assert headings == ["Body", "Mind"]
    assert set(dialog.vars) == set(groups) | {"otavia"}
    dialog.top.destroy()
