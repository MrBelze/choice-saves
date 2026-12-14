Evidence for T72 (Review M24 changes), v1.2

Date: 2026-12-14. Reviewed branch `codex/m24-backup-list` from `origin/main` (`a540fb2`) to `2ddd879`. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). The fix commits are on the same branch, up to `7b6f37c`.

The range starts at `origin/main`, not `main`, because T73 (Keep stat editing controls visible) was committed on local `main` as `f129de7`, one commit ahead of `origin/main`, and the branch starts there. `main...HEAD` would have left T73 out. So the three commands ran as `/simplify origin/main...HEAD`, `/code-review high origin/main` and `/security-review`, which compares with `origin/HEAD`, also `origin/main`.

The review covered T73, T74, T68, T69, T70, T71, T75 and T76, and the TODO.md and evidence commits made between them. After the fixes, 495 tests pass with warnings treated as errors (483 before the review), `ruff check .` and `ruff format --check .` pass, and TODO.md validates.

## /simplify origin/main...HEAD

Four review angles: reuse, simplification, efficiency and altitude.

| # | Finding | Outcome |
|---|---|---|
| 1 | Altitude: the auto backup trigger `running and files == previous` was true at every poll while the game sat on a page, and only the Live match stopped a new backup. After the user deleted the auto backup of the current files, the next poll made it again, which contradicts the README's "changes and then stays the same". | Fixed in `ce0ef5c`. `App._auto_done` remembers the folder last backed up or found held, and each settled folder is handled once. A failed attempt is still tried at the next poll. |
| 2 | Reuse and altitude: `_update_metadata` and `delete_backup` had separate checks that a folder is the game's own backup. `delete_backup` resolved the path first, so a link in the game's backup folder made it delete the link's target, and auto pruning now calls it without asking. | Fixed in `d1e4598`: one check, `_own_folder`, used by delete, rename and keep. It refuses a folder of another game, a hidden name, a linked folder or `backup.json`, and a folder outside the game's backup folder. |
| 3 | `App._poll` read the save folder only when `running or game_quit or self.backups`, which saved one small read only while the game was stopped with no backups. | Fixed in `1c71baa`: it always reads. |
| 4 | The rule that only auto backups can be kept was in `on_keep`, `_update_buttons` and `keep_backup`. | Fixed in `1c71baa` by removing the `on_keep` copy. The button state and `keep_backup` keep it: one shows the rule, the other enforces it. |
| 5 | `_update_buttons` worked out "a backup is selected" twice. | Fixed in `1c71baa`. |
| 6 | Test helpers repeated each other: `start_game` copied `run_game` from `tests/test_restore.py` and was also written out inline, `play_page` and `page` built the same save, the keep and rename tests were near copies in two pairs, and the spinbox search was written four times. | Fixed in `1c71baa`: `page` and `run_game` are in `tests/conftest.py`, the keep and rename tests are two parametrized tests, and `spinboxes()` finds the spinboxes. |
| 7 | `App._live_matches` holds what the Live column already shows. | Skipped. It lets each poll update only the rows that change, and gives `_auto_backup` a held check without a rescan. |
| 8 | `on_keep`, `on_rename` and `on_delete` repeat the same try, refresh, error and status steps. | Skipped. They follow the shape of the existing `on_delete` and `on_restore`, and a shared helper would need callables to save a few lines. |
| 9 | The GUI tests repeat `poll_once(app)` in pairs, and one test filters auto backups inline instead of calling `auto_ids`. | Skipped. Each explicit pair shows the settle rule that the test relies on. The inline filter needs `Backup` objects, and `auto_ids` returns IDs. |
| 10 | `open_long_editor` loads bundled configs differently from the `account` fixture and `bundled()` in `tests/test_config.py`. | Skipped. It loads one config file directly and needs no Steam account folder. |
| 11 | `make_app` does not stub `ask_rename`. | Skipped. The rename tests patch `simpledialog.askstring` on purpose to check that the dialog starts with the current label. |
| 12 | Efficiency: `create_auto_backup` reads every `backup.json` twice, the refresh after an auto backup reads them a third time, and the live files are hashed four times per auto backup. | Skipped. It costs about 10 to 30 ms at 300 backups, once per page turn. |
| 13 | Efficiency: each auto backup makes about 16 fsyncs on the Tk thread through `create_backup` and `atomic_write`. | Skipped. They are the existing durability rules of `create_backup`, and cost about 15 to 80 ms on an SSD while the user is in the game. |
| 14 | Efficiency: a failing auto backup is tried again every 2 seconds. | No change needed. The retry is deliberate, so a passing failure such as a full disk does not lose the page. |
| 15 | Altitude: the README rule that untouched out-of-range stats stay as they are is kept only by the dialog's text comparison, because `create_edited_backup` checks limits before it checks for a change. | Skipped. The editor code predates M24, and the dialog never passes an unchanged value. |

The efficiency angle found no long-lived closure that holds a large scope.

## /code-review high origin/main

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | important | `App._poll` scheduled its next run on its last line, so one error in a poll, such as an unreadable backup folder during the refresh after an auto backup, stopped auto backups, quit backups and the Live column for the rest of the session without telling the user. | Fixed in `82e4ece`: the poll schedules its next run first. Test: `test_poll_error_does_not_stop_polling`. |
| 2 | important | Pruning kept the newest auto backups by recorded time, so after a clock change the new backup could sort last and be deleted in the same call that made it. | Fixed in `27d91c4`: the new backup is never pruned. Test: `test_auto_backup_survives_pruning_when_older_autos_have_later_times`. |
| 3 | important | The quit backup ran only in the one poll that saw the game stop. A failed read of the save folder in that poll skipped it for good, and a later restore without a pre-restore backup lost the page. | Fixed in `1772e21`: `App._game_ran` keeps the quit backup pending until a poll reads the folder and backs it up or finds it held. Test: `test_quit_backup_waits_for_a_readable_save_folder`. |
| 4 | important | The window watches only the game it shows. Switching games while one runs, or just after it quits, drops that game's pending auto backup. | Documented in `7b6f37c`: the README tells users to switch only after the last auto backup shows. Watching every game is deferred as D15 (Auto backups for games the window does not show), because it needs running and settle state per game. |
| 5 | nit | A failed running check between running and stopped (state `unknown`) made the poll miss the quit, so the last page got no auto backup. | Fixed in `1772e21`: a failed check neither starts nor ends a game. Test: `test_quit_backup_after_a_failed_running_check`. |
| 6 | nit | When the new auto backup was made but an older one could not be deleted, the status said the auto backup failed and the list did not show the new one. | Fixed in `6a05b2f`: `PruneError` lets the window list the new backup and say only the delete failed. Test: `test_prune_failure_still_lists_the_new_auto_backup`. |
| 7 | nit | `EditDialog` read the window's current game when it clamped and saved. If its grab failed and the user switched games, clamping used the other game's limits or raised `KeyError`, and saving refused the backup. The grab succeeded in a check on this desktop. | Fixed in `6d2c2be`: the dialog stores its game when it opens. Test: `test_edit_dialog_keeps_its_game_after_the_window_switches`. |
| 8 | nit | Dialogs run Tk's event loop, so a poll can prune the auto backup that an open Delete, Rename or Keep dialog is about to change. The action then failed with "is not a backup of the game". Nothing was damaged. | Fixed in `7d545d5`: the error says the backup no longer exists. Tests: `test_change_of_a_removed_backup_says_it_no_longer_exists` and `test_delete_of_a_backup_pruned_behind_the_dialog_says_it_is_gone`. |

No repository CLAUDE.md applies, so the conventions angle had nothing to check.

## /security-review

No findings. Deletes, renames and keeps go through `_own_folder`, which refuses links and folders outside the game's backup folder, and `shutil.rmtree` does not follow links inside the folder it removes. Pruning deletes only backups recorded as `auto`. `backup.json` is rewritten with `json.dumps` through `atomic_write`, which replaces a link instead of writing through it. The new code runs no subprocess, `eval` or pickle, and labels show in Tk as plain text. `docs/evidence/T71-auto-backups.md` holds the public Steam app and build IDs and save hashes, but no home path or account ID.

## Not checked in a game

The fixes for /simplify finding 1 and /code-review findings 3 and 5 change when auto backups are made. They were checked only in GUI tests with a fake `/proc`. T71 checked auto backups in Lords of Infinity at `028f76d`, before these changes.
