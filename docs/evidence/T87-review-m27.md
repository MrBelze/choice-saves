Evidence for T87 (Review M27 changes), v1.3

Date: 2026-12-17. Reviewed branch `m27-current-page` from `main` (`50e302c`) to `b734fad`, 18 commits. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). T86, T102, T103, T107 and T114 were made in OpenAI Codex; the other M27 tasks were made in Claude Code (Opus). The fix commits are on the same branch, `1fe2505` and `2052a09`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`. `/security-review` compares with `origin/HEAD`, which is `origin/main` (`9fcfc5d`), one commit behind `main`. That extra commit, `50e302c`, changes only TODO.md.

After the fixes, 889 tests pass with warnings treated as errors (882 before the review), `ruff check .` and `ruff format --check .` pass, and TODO.md validates.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once.

| # | Finding | Outcome |
|---|---|---|
| 1 | Reuse, simplification and altitude: `current_page.py` and `option_effects.py` each split a scene into lines themselves, and `choicescript.parse_lines` had a fourth copy. The page window maps a walk's line numbers onto the page reader's, so the copies had to stay the same. | Fixed in `1fe2505`: `choicescript.scene_lines` is the one splitter. |
| 2 | Reuse, simplification and efficiency: both modules built the map from a scene to the scene `*finish` goes to, and `current_page._jump` parsed startup again for each `*finish`. | Fixed in `1fe2505`: `choicescript.finish_targets`, built once per read. `statlimits.next_scenes` starts from an already parsed `Game`, so it keeps its own. |
| 3 | Reuse and simplification: the game's bracket matching was written three times, in `expression.closing_curly`, inside `expression._multireplace` and in `option_effects._match_bracket`, which returned -1 instead of None. | Fixed in `1fe2505`: `expression.closing_bracket` with the bracket pair as an argument. |
| 4 | Reuse and altitude: `current_page` had its own copy of the game's expression tokens to find variable names. The altitude agent's example of drift, `not (brave) and x`, gives the same names in both. A real difference: the copy listed `round` as a variable when JavaScript white space such as U+00A0 came before the parenthesis. | Fixed in `1fe2505`: `expression.variable_names` reads names with the game's tokens and does not raise. Test: `test_variable_names_reads_on_where_tokenize_stops`. |
| 5 | Simplification and altitude: an option's status was a display string, and the walk decided "No selectable options", duplicate option names and `_choiceEnds` entries with `startswith("no:")` and similar checks. `_check_name` also took a `context` argument that added nothing. | Fixed in `1fe2505`: `_Status` holds a kind and a reason, and the window gets its text unchanged. |
| 6 | Simplification: `_option` took `if_lines` only to repeat an append that `_scan_options` also made. | Fixed in `1fe2505`. |
| 7 | Simplification: the map from `*hide_reuse`, `*disable_reuse` and `*allow_reuse` to a reuse mode was written in `_modifiers` and again in `_HANDLERS`. | Fixed in `1fe2505`: `_REUSE_MODES`. |
| 8 | Simplification: `Effects.then_text` and `page_window._choice_text` both built the ", N pages on" suffix. | Fixed in `1fe2505`: `Stop.pages_after`. |
| 9 | Efficiency and simplification: the page window measured every table cell with Tk's font measure, about 0.68 ms per call here, so a large page blocked the window for up to half a second, and again on each followed save. The two tables copied the column-fitting code. | Fixed in `1fe2505`: `_column_widths` measures the 5 longest cells of each column by characters. A shorter text in wide letters can now come out a few pixels narrower than before. |
| 10 | Altitude: `GameWatch.latest` kept a second record of which backup holds the live saves, only so `on_page` could notice a save that settled while the spoiler warning was open. | Fixed in `1fe2505`: `on_page` takes the newest backup in `_live_matches` when the chosen one is no longer live. `test_page_follows_save_that_settles_during_spoiler_warning` still passes. |
| 11 | Reuse in tests: three tests repeated the loop that waits for a dialog to hold the grab and the focus, one built its own button lookup, and three read the fixture save with the same line. | Fixed in `1fe2505`: `answer_dialog` in tests/test_gui.py and `fixture_save` in tests/conftest.py. Skipped: merging `wait_for_page` with `wait_for_stats`, and the three builders of synthetic saves, which differ in their conditions and default temps. |
| 12 | Reuse: `PageWindow` copies the Stats window's background worker and polling. | Skipped. A shared helper would change choicesaves/stats_window.py, which M27 did not touch, and there are only two copies. |
| 13 | Reuse: `page_window._load_page` repeats `editor.load_for_edit`'s check that a backup has the main save. | Skipped. It is three lines, and the two raise different errors with different text. |
| 14 | Reuse: `option_effects._tree` nests lines by indent like `choicescript.block_tree`. | Skipped. They return different shapes. |
| 15 | Simplification: no code calls the `and` and `or` lambdas in `expression._OPERATORS`, and `_apply` takes an operator it could look up. | Skipped. The table also defines which tokens are operators, and passing the operator avoids a second lookup. |
| 16 | Efficiency: each option walk tokenizes the same lines again. | Skipped. Tokenizing takes about 43 ms of the worst real page's read, on the worker thread. It matters only for a walk near `MAX_LINES`. |
| 17 | Efficiency: a following window loads the game's scenes again for each save (2 to 10 ms), and each option walk deep-copies the stats twice (about 5 ms a read). | Skipped. Both run on the worker thread, and a game update can change the scene files while the window is open. |
| 18 | Altitude: two engines decide which scene the page is in. `read_page` follows a save's line into another scene only past "quiet" lines, while the walk runs every line. In scene `a`, the lines `*goto x`, `*label x`, `*goto_scene b` give a page in `a` while the choice and its options are in `b`, so no option row moves the code. | Deferred as D25. The fix builds the page from the scene entries of the page walk and is a redesign of `read_page`. None of the 161 real backups is affected. |
| 19 | Altitude: `_idle_branch` scans a branch itself instead of sharing `_skip_branch`'s logic, and the agent reported that achievement names with capitals make the walk stop. | Skipped. `_skip_branch` moves the walk and raises the game's errors; `_idle_branch` must do neither. The capitals case cannot occur: the game's `*achievement` accepts only names matching `^[a-z][a-z0-9_]+$`, and `*achieve` lowercases the name. A walk passing over an `*achieve` for an undeclared name is the known gap in docs/evidence/T116-achievement-checks.md. |
| 20 | Altitude: `ConfirmationDialog` sets `self.box = None` after it closes, so that a page reader thread never finalizes the check box's Tk variable. The agent called it a test-only problem fixed in production code. | Skipped. Only production code runs between closing the warning and starting the worker, and the line is cheap. |
| 21 | Altitude: `Effects.then_text` and `page_window._choice_text` word stops in two places. | Skipped. The two texts differ on purpose (the Then row and the heading), and tests check both. Finding 8 shares the part they have in common. |

## /code-review high main

No CLAUDE.md or AGENTS.md exists in the repository, so the conventions angle had nothing to check. Before reporting, the review ran the page reader on all 161 real backups and on about 2,000 saves with odd values in their stats, temps and top-level fields. No exception other than the reader's own errors escaped.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | After a Restore, a Current page window that follows the game kept showing the page from before, under "Following game", until the game ran again. | Fixed in `2052a09`: a Restore shows the restored backup in this game's following windows, and the README says so. Test: `test_page_following_game_shows_a_restored_backup`, which failed on the code before the fix. |
| 2 | nit | Nothing tested how the page window sizes its columns, which `1fe2505` changed. | Fixed in `2052a09`. Test: `test_page_columns_fit_the_widest_cell`. |

## /security-review

No findings. Save and scene contents never reach Python's `eval`, `exec` or `getattr`: functions and commands go through the fixed tables `_FUNCTIONS` and `_HANDLERS`. Scene names and labels from a save are only keys of the in-memory scenes dict and never become file paths. `gamefiles.load_scenes` reads only the configured install folder. Text from saves and scenes reaches Tk only as option values and Text content, never as a Tcl script. In the new code, every `after`, `bind` and `-command` takes a Python callable, and Text indices are built from integers. The branch adds no subprocess call, deserialization other than JSON, network access or file write.

## Test runs

After the fixes, `tests/test_gui.py` alone passed 20 of 20 runs in a row on the branch, 160 tests each, with warnings treated as errors. Xephyr is installed here, so the runs used the nested X server that T105 (Fix the flaky focus tests) added.

The page reader and the option walk give byte-for-byte the same pages and effects on all 161 real backups before the fixes (`b734fad`) and after them.

## Not checked in a game

`1fe2505` changes how the page reader finds variable names, how the walk keeps option statuses, how the window sizes its columns, and how the spoiler warning picks the backup to follow. `2052a09` makes a Restore update a following window. GUI and unit tests cover each change. None of the changes was tried beside a running game.
