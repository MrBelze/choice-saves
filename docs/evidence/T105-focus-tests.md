Evidence for T105 (Fix the flaky focus tests), v1.3

Date: 2026-12-15. Branch `m27-current-page` from `main` (`50e302c`). Done in Claude Code (Opus). The desktop is Ubuntu 24.04 with GNOME Shell 46 on Wayland, and until this fix `tests/test_gui.py` ran on its XWayland display `:0`. Tk 8.6, Xephyr from `xserver-xephyr` 2:21.1.12.

## Cause

Tk sends a key event, including one a test makes with `event_generate`, to the widget that has the keyboard focus. When no window of the app has the focus, Tk drops the key. On the desktop's display the window manager can give the focus to another window at any moment, for example when a window opens or the user clicks one. Tk then also sends FocusOut to the widget that had the focus.

A test fails when the focus leaves its window after the test sets the focus and before it presses a key or checks the result. Two kinds of failure follow:

- The key never arrives. This is what happened to Ctrl+K in the Label field and to Escape in the Restore dialog in the M26 review (docs/evidence/T83-review-m26.md, Test runs).
- The FocusOut runs app code at the wrong moment. For example, the Label field saves its draft on FocusOut, so `test_label_draft_survives_refresh_but_cannot_overwrite_an_external_rename` saw the external rename win.

The failures depend on what else happens on the desktop during a run, not on the code under test. That is why the rate varies: the M26 review saw 3 failures in 49 runs, and this task's baseline saw none in 100.

## How the cause was found

1. 100 runs of `tests/test_gui.py` on the branch before any change, with no other window opened by this task, had no failures.
2. A small Tk app that forced the focus onto an Entry kept the focus when it ran alone. When a second process opened a window at the same time, the app got FocusOut 3 ms after forcing its focus, and Tk's `focus` stayed empty until the second window closed 3 seconds later.
3. A pytest plugin logged Tk's FocusIn and FocusOut events and the keys each test sent. A second process took the desktop focus with `focus_force` every 10 to 100 ms. Each of the 39 failed tests in the 20 runs under "Failure counts" logged a FocusOut that left the app without the focus before it failed.

## Fix

`tests/test_gui.py` gets a module-scoped fixture, `nested_display`, that starts Xephyr, a nested X server with no window manager, and points `DISPLAY` at it for the GUI tests. Only the tests' own windows live on that server, so nothing else can take the focus. Xephyr picks a free display number and reports it with `-displayfd`. The fixture stops Xephyr after the module.

Without Xephyr, the tests run on the desktop's display as before, and without a display they are skipped as before. If Xephyr is installed but does not report a display within 10 seconds, every GUI test errors at setup with "Xephyr did not start", so a broken setup does not fall back to the desktop unnoticed. A stand-in `Xephyr` that exits at once gave 141 such errors, and a run without `DISPLAY` skipped the 131 tests that open a window. The README lists `xserver-xephyr` under Prerequisites and explains this under Tests.

All 141 GUI tests passed in Xephyr without other changes. A run takes about 9 seconds instead of 13, and the desktop gets one Xephyr window instead of a window for each test.

## Failure counts

Each run is `python3 -m pytest tests/test_gui.py -q -p no:cacheprovider -W error` (141 tests). "Focus stealing" means a second process took the desktop focus every 10 to 100 ms during the runs, the stand-in for another window opening or the user clicking elsewhere.

| Code | Conditions | Runs | Runs failed | Tests failed |
|---|---|---|---|---|
| M26 branch, M26 review | not recorded | 49 | 3 | 3 |
| Before the fix | no stealer | 100 | 0 | 0 |
| Before the fix | focus stealing, 3,715 steals | 20 | 11 | 39, in 17 different tests |
| After the fix | focus stealing, 3,628 steals | 20 | 0 | 0 |
| After the fix | no stealer | 100 | 0 | 0 |

The 100 runs after the fix ran in a row, which meets T105's done condition. They ran before one comment in `test_restore_and_delete_dialogs_show_backup_and_focus_safe_choice` was reworded to cover a server without a window manager; no code changed after them, and the full suite passed again afterwards (579 tests).

Before the fix, the tests that failed most under focus stealing were `test_back_up_now_creates_unlabelled_backup_then_enter_saves_label` (6 runs), `test_auto_backup_refresh_preserves_unsaved_label` (5), `test_sidebar_arrow_keys_change_game_and_remember_selection` (4) and `test_key_game_numbers_select_only_available_games` (4). Both tests the M26 review caught failed too.

## Not covered

- The GUI tests no longer run under the desktop's window manager, so they cannot catch a problem that only GNOME's focus handling causes. None of the current tests checks such behavior on purpose.
- Xephyr starts without `-auth`, so it accepts a local client that has no X cookie, which `XAUTHORITY=/dev/null xdpyinfo` confirmed. Only the tests' windows, with synthetic saves in temp folders, are on it, and only while the tests run.
