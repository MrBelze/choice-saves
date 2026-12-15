Evidence for T83 (Review M26 changes), v1.3

Date: 2026-12-15. Reviewed branch `m26-auto-backups` from `main` (`300f873`, the same commit as `origin/main`) to `0789bd8`. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). T81 (Watch every game for auto backups) and T82 (In-game check: auto backups for another game) were also done in Claude Code (Opus). The fix commits are on the same branch, up to `6dbb88c`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`, which compares with `origin/HEAD`, also `origin/main`. The review covered T81 and the README, design-doc, evidence and TODO.md changes made with T81 and T82.

After the fixes, 579 tests pass with warnings treated as errors (577 before the review), `ruff check .` and `ruff format --check .` pass, and TODO.md validates. Further runs of `tests/test_gui.py` alone failed now and then, which is deferred as D21 (see Test runs).

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once. The reuse angle found nothing to change in `choicesaves/gui.py`.

| # | Finding | Outcome |
|---|---|---|
| 1 | Altitude: the shown game decided that a backup already held its files from the list on screen (`_live_matches`), while hidden games asked `create_auto_backup`, which scans the disk. If a backup was deleted outside the app while the list still showed it, the shown game skipped its auto backup and treated the files as done. | Fixed in `b9a883e`: every game goes through `create_auto_backup`. Test: `test_shown_game_auto_backup_checks_the_backups_on_disk`, which failed on the code before the fix. |
| 2 | Simplification, altitude and efficiency: a hidden game's "· N new" showed at once only because `_set_failed(index, False)` also redrew its status line. `App` set the failure flag beside each return of `_auto_backup`, although `GameWatch.poll` already saw the result. While a backup kept failing, `_set_failed(index, True)` set the window title again on every poll. | Fixed in `b9a883e`: `GameWatch.poll` sets `failed` from the backup's result, and `_show_statuses` draws every status line and the title after each poll. It sets the title only when the text changes. `check_running` still draws the status lines for its other callers, so a poll draws them twice. |
| 3 | Simplification: `_auto_backup` set `new`, `deleted` and `prune_error` up front, tested `new` twice, and its `PruneError` branch relied on the `deleted` set up front. | Fixed in `b9a883e`. |
| 4 | Simplification and altitude: `_poll` read the folder in two branches and skipped a hidden game's poll with `continue`. That left the hidden game's `previous` files in place, so a folder that could not be read for a while and then came back unchanged counted as settled at once. | Fixed in `b9a883e`: every game's watch polls on each tick, with `None` for a folder it did not read. |
| 5 | Efficiency: a hidden game that had run and whose running check then failed had its save folder read on every poll, and the poll ignored the files. | Fixed in `b9a883e`: `GameWatch.uses_files` replaces `busy`. Test: `test_auto_watch_reads_a_hidden_game_only_while_it_runs_with_a_save_folder` now covers it and failed on the code before the fix. |
| 6 | Altitude: `game_state` came from the shown game's watch, but `restore_block_reason` was a copy that `check_running` set only for the shown game. | Fixed in `b9a883e`: each `GameWatch` keeps its reason in `blocked`, read through `App.watch`. |
| 7 | Simplification: `_show_status` worked out the running text and colour, then replaced both when a backup had failed. | Fixed in `b9a883e`: `STATES` has a `failed` entry. |
| 8 | Efficiency: a hidden game whose quit backup cannot be made, because its folder cannot be read or the disk is full, is tried again on every poll for the rest of the session. The agent proposed a backoff. | Skipped. The shown game already retried this way, and retrying on every poll is how the failure flag clears once the cause goes away. |
| 9 | Altitude: the `is_dir()` check for hidden games makes a missing save folder an error for the shown game but silent for a hidden one. The agent proposed removing it. | Skipped. T81 kept a game that runs before its first save out of the log. Finding 4 fixed the skipped poll, which was the part that changed behavior. |
| 10 | Reuse in tests: three tests define a stub that raises `OSError("disk full")`. | Skipped. One counts attempts, and one is in a test outside M26. |
| 11 | Reuse in tests: a `statuses(app)` helper could read the sidebar text. | Skipped. Seventeen reads in older tests use the same form, so the helper would only help if applied to all of them. |
| 12 | Simplification: `@dataclass(eq=False)` changes nothing for the current uses of `GameWatch`. | Skipped. It is harmless. |

## /code-review high main

No repository CLAUDE.md or AGENTS.md exists, so the conventions angle had nothing to check.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | An exception that `_poll` does not catch in one game's poll would skip the polls of the games after it for that tick. Before M26 only one game was polled. | Skipped. No known code path raises there, and the next tick runs every poll again. |
| 2 | nit | "⚠ Auto backup failed" can stay after nothing is left to back up, if the folder returns to the files last backed up. | No change needed. The README says the flag lasts until an auto backup of that game works again. |
| 3 | nit | A hidden game's "· N new" could pass 10, although pruning keeps only the newest 10 auto backups. | Fixed in `6dbb88c`: the count stops at `AUTO_KEEP`, and the README and docs/planning/gui-redesign.md (Games sidebar) say so. Test: `test_new_count_for_a_hidden_game_stops_at_the_auto_backups_kept`, which read "· 12 new" on the code before the fix. |

## /security-review

No findings. A hidden game's save folder is read with `read_save_dir`, which refuses symlinks and entries that are not regular files, as for the shown game. Pruning a hidden game's auto backups goes through `delete_backup`, whose `_own_folder` check confines it to that game's backup folder. `partial(self._auto_backup, index)` takes the game from `self.games[index]`, and the games, watches and status labels are zipped with `strict=True`, so one game's files cannot be backed up or pruned under another. Game names, errors and counts reach Tk as plain arguments, not Tcl scripts. The diff adds no subprocess call, deserialization or network access.

## Test runs

After the fixes, `tests/test_gui.py` alone failed in 3 of 49 runs on the branch, each time with one test failing. Two of the failures were caught: `test_key_keep_and_stats_do_not_apply_entry_shortcuts_to_the_label`, where Ctrl+K did not reach the Label field, and `test_restore_and_delete_dialogs_show_backup_and_focus_safe_choice[Restore-Escape]`, which waits up to 3 seconds for the window manager to focus the dialog. Both tests were added in M29 and depend on keyboard focus.

`main` (`300f873`) passed 50 of 50 runs, 20 of them alternating with 20 branch runs, one of which failed. No M26 change touches focus, the Label field or the dialogs, and 3 failures against none in about 50 runs each could be chance. The review did not count this as an M26 finding and deferred it as D21 (Focus tests fail now and then).

## Not checked in a game

T82 (In-game check: auto backups for another game) ran before the fixes. `b9a883e` changes how the shown game decides that a backup already holds its files, and when the sidebar and title are drawn. `6dbb88c` caps the new count. GUI tests cover each change. None of them was tried beside a running game.
