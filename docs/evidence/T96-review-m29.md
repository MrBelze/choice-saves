Evidence for T96 (Review M29 changes), v1.3

Date: 2026-12-14. Reviewed branch `codex/m29-main-window` from `main` (`166eedb`, the same commit as `origin/main`) to `05223cd`. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). The M29 tasks were implemented with OpenAI Codex. The fix commits are on the same branch, up to `c07fc24`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`, which compares with `origin/HEAD`, also `origin/main`. The review covered T89 to T95 and the TODO.md changes made with them.

After the fixes, 557 tests pass with warnings treated as errors (552 before the review), `ruff check .` and `ruff format --check .` pass, and TODO.md validates. Three more runs of `tests/test_gui.py` alone passed.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once.

| # | Finding | Outcome |
|---|---|---|
| 1 | Efficiency: `App.check_running` called `is_running` once per installed game at every poll, and each call scanned all of `/proc`. With five games this took about 6.8 ms on the Tk thread every two seconds, against about 1.4 ms for one scan. | Fixed in `37c0560`: `gamecheck.running_executables` checks every game in one pass and returns each game's error separately. Tests: `test_running_executables_checks_each_game_in_one_scan` and `test_unreadable_process_list_marks_every_game_unknown`. On the real `/proc` it gave the same answer as `is_running` for the five installed games and this Python. |
| 2 | Reuse: the games sidebar copied the Edit stats dialog's scrolling canvas and its scroll-into-view arithmetic. | Fixed in `37c0560`: both use `scroll_canvas` and `reveal` in `choicesaves/gui_common.py`. The sidebar's missing wheel scrolling is /code-review finding 3. |
| 3 | Reuse: the Edit stats dialog made its own bold font, although the window now has the `Heading.TLabel` style. | Fixed in `37c0560`: the group headings use the style. |
| 4 | Reuse: `App.select_game` shortened the save folder to `~/…` with its own code. | Fixed in `37c0560`: it calls `statcli.short`. |
| 5 | Simplification: the rule "Kept means not Auto" was in the filter counts and in the filter itself, and the live matches were worked out twice with different checks for an empty save folder. | Fixed in `37c0560`: one `FILTERS` table and one `App._live_ids`. |
| 6 | Simplification: `check_running` built the "cannot tell whether … is running" text twice and worked out the restore block reason in a second branch, and `restore_block_reason` was first set outside `__init__`. | Fixed in `37c0560`. |
| 7 | Efficiency: each list rebuild inserted every row and then made two more Tk calls for its tags and Live text. | Fixed in `37c0560`: `BackupList.show_backups` sets them when it inserts the row. |
| 8 | Altitude: `rename_backup` returned nothing, so the window built the renamed backup itself. That copy is what the next metadata change compares with the file on disk, so a back end that cleaned labels differently would make the next change fail with "has changed". | Fixed in `37c0560`: `rename_backup` and `keep_backup` return the backup as written, and the window stores it. `test_metadata_change_touches_only_its_field` checks the return value. |
| 9 | Reuse in tests: two tests listed the window's child windows inline next to the `stats_windows` helper. | Fixed in `37c0560`: one `toplevels` helper. |
| 10 | Reuse in tests: the sidebar arrow-key test repeated the body of `focus_widget`. | Fixed in `37c0560`. |
| 11 | Reuse in tests: the window-closing test built its own window because the `make_app` fixture failed on a closed window. | Fixed in `37c0560`: the fixture skips cleanup of a closed window, and the test uses it. |
| 12 | Reuse in tests: the chapter display test built a state save by hand. | Fixed in `37c0560`: it uses `conftest.page`, which now takes a scene name. |
| 13 | Reuse in tests: the row menu tests repeated the popup capture and the click points. | Fixed in `37c0560`: `capture_popup`, `row_point` and `below_rows`. |
| 14 | Altitude: the Restore and Delete dialog test answered the dialog as soon as it had its grab. On X a widget in the dialog gets the focus only when the window manager focuses the dialog, so the test sometimes read the dialog window as the focused widget or sent Escape to the main window. The old test failed once in 100 runs with the display to itself. | Fixed in `3942bb3`: the test waits until a widget in the dialog has the focus. It then passed 125 runs in a row. |
| 15 | Reuse: the panel, the confirmation dialogs and the Edit stats dialog describe a backup in three different formats. | Skipped. Changing them changes what each window shows, which is a design choice, not a cleanup. |
| 16 | Reuse: the activity log, the long-text rows in the dialogs and the Stats window each build a read-only `tk.Text` with a scrollbar. | Skipped. The three differ in font, wrapping, size and bindings, so a helper would take most of them as options. |
| 17 | Reuse: `ActivityLog._copy` does what Tk's `<<Copy>>` already does. | Skipped. It is a few lines, and the menu entry and Ctrl+C share it. |
| 18 | Efficiency: `restore_advice` scans every backup and reads the save folder again for each Restore click, although the window already holds both. | Skipped. It reads fresh data on purpose, and `test_restore_defaults_off_for_kept_match_even_with_newer_auto` makes backups after the last refresh. It costs about 9 ms at 300 backups, once per click. |
| 19 | Altitude: each backup action is wired separately as a button, a shortcut and a row menu item, and `BackupMenu._show` copies only Restore's and Keep's enabled state, by button caption. | Deferred as D16 (One table for backup actions), because T86 adds Current page… in all three places. |
| 20 | Efficiency: Ctrl+L rebuilds the whole list even when the Live row is visible. | Skipped. It costs about 2.4 ms at 300 backups per key press. |
| 21 | Simplification and altitude: `BackupDialog` tells Restore from Delete by three different signals, one of them the caption Delete, and needs a `Backup`. | Deferred as D17 (Dialog helper without a backup), because docs/planning/gui-redesign.md (Tkinter notes) gives the spoiler warning the same helper and T86 builds it. |
| 22 | Simplification: `BackupMenu` holds the F2 label action and the double-click handler, and calls the private `App._update_panel`. | Skipped. `choicesaves/shortcuts.py` holds the window's key and mouse input, and D16's table would replace the call. |
| 23 | Altitude: `App._update_panel` saves the label when the selection changes, so it can write to disk and open an error box from any caller, and `App.refresh` returns early to keep a draft. | Skipped. Saving to the backup the field showed when the selection changes before the field loses focus is the design's rule (docs/planning/gui-redesign.md, Tkinter notes), and GUI tests cover those orders of events. The early return's cost is /code-review finding 5. |
| 24 | Altitude: `App._save_label` renames through the current game and updates the row by ID, so each game switch, filter change and action saves the label first, in that order. | Skipped. Those saves are needed anyway so a draft is written before the field shows another backup, and `_own_folder` refuses a write to another game's folder. |
| 25 | Altitude: shortcuts are bound on four named widgets instead of one shared bind tag. | Skipped. The four cover every text widget in the main window. |

The efficiency angle found no long-lived closure that holds a large scope.

## /code-review high main

No repository CLAUDE.md or AGENTS.md exists, so the conventions angle had nothing to check.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | important | With Caps Lock on, every Ctrl shortcut did nothing, because Tk then reports the uppercase letter and only `<Control-b>` and the like were bound. Ctrl+A and Ctrl+C in the activity log had the same gap. | Fixed in `c07fc24`: `gui_common.with_caps_lock` binds both forms. Ctrl+Shift+letter now also runs the shortcut, which conflicts with nothing. Test: `test_key_shortcuts_work_with_caps_lock`. |
| 2 | nit | Keypad Enter opened the Restore dialog from the backup list but could not confirm it. | Fixed in `c07fc24`: the dialog buttons take keypad Enter. Test: the `Restore-KP_Enter-False` case of `test_restore_and_delete_dialogs_show_backup_and_focus_safe_choice`. |
| 3 | nit | The games sidebar scrolls when it overflows but did not respond to the mouse wheel. | Fixed in `c07fc24`: `gui_common.wheel_scrolls`, now shared with the Edit stats dialog. Test: `test_sidebar_scrolls_with_the_mouse_wheel`. |
| 4 | nit | The README's module table described `choicesaves/gui_common.py` as text helpers only, after `37c0560` added the scrolling helpers. | Fixed in `c07fc24`. |
| 5 | nit | When a scan reads some backups but not the one whose label the user is still typing, `App.refresh` keeps the old list, so new auto backups, counts and Live marks wait until the draft is saved or undone. | Deferred as D18 (Stale list while a label draft's backup is unreadable). Keeping only the draft's backup would empty the list when the whole scan fails, which is the common case of a failed scan. |

The three new tests failed against the code before `c07fc24`.

## /security-review

No findings. Backup labels, `backup.json` fields, folder names and error text reach Tk only as separate arguments: Treeview item IDs and values, widget text, `Text.insert` and the window title. Every new binding uses a Python callable, and menu entries are looked up only by fixed labels. Rename, keep and delete from the new Label field, menu and shortcuts still go through `_own_folder`. Every Restore and Delete path still opens a confirmation dialog, and `restore()` checks the running state again. The new `/proc` scan only reads `/proc/<pid>/exe`, and `xdg-open` is unchanged.

The review noted one interaction that is not a security problem: holding Enter on the backup list can open Restore and confirm it by key repeat. The design keeps that recoverable, because the pre-restore box is unticked only when a verified kept backup already holds the current saves.

## Not checked in a game

`37c0560` changed how the running check reads `/proc`, not what it decides. It was checked with a fake `/proc` in GUI tests and against the real `/proc` with no game running, not with a game open. No other fix touches auto backups.

## Branch name

The branch is `codex/m29-main-window`, not `m29-main-window` as structured-project-workflow-reference.md (Git workflow) names milestone branches. The merge to `main` is a fast-forward either way.
