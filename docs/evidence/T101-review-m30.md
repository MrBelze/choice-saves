Evidence for T101 (Review M30 changes), v1.3

Date: 2026-12-15. Reviewed branch `codex/m30-stats-windows` from `main` (`54df04a`) to `eccd655`. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). The M30 tasks were implemented with OpenAI Codex (T97 to T99) and Claude Code (T104, T100). The fix commits are on the same branch, up to `b8e3624`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`, which compares with `origin/HEAD`, here `origin/main` (`628e04a`). Local `main` is one commit ahead of `origin/main` with a TODO.md-only change (`54df04a`), so the security review also saw that change. The review covered T97, T98, T99, T104 and T100 and the TODO.md, README and design-doc changes made with them.

After the fixes, 572 tests pass with warnings treated as errors (569 before the review), `ruff check .` and `ruff format --check .` pass, and TODO.md validates. Three more runs of `tests/test_gui.py` alone passed.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once.

| # | Finding | Outcome |
|---|---|---|
| 1 | Reuse: Edit stats copied `gui_common.reveal` for the x axis to bring a hidden column into view. | Fixed in `4a0e1cd`: `reveal` takes an axis. Test: `test_edit_focus_scrolls_a_hidden_column_into_view`, which no earlier test covered. |
| 2 | Reuse: `EditDialog._save_key` and the Stats window's F5 handler repeated `shortcuts._shortcut`. | Fixed in `4a0e1cd`: `gui_common.shortcut` serves all three. |
| 3 | Reuse: the Stats window logged a failed backup scan each time its Read from list opened, although `ActivityLog.problem` already logs a lasting failure once. | Fixed in `4a0e1cd`: it uses `problem` and `success`. Test: `test_stats_source_list_logs_a_lasting_scan_failure_once`, which logged the failure twice on the code before the fix. |
| 4 | Reuse and altitude: `ReadOnlyText` was new, but the activity log and the viewer still switched its state to normal and back around each change. | Fixed in `4a0e1cd`: `ReadOnlyText.set_text` and `append`. `dialogs._detail` keeps its own `tk.Text`, because `ReadOnlyText` takes focus and would add a Tab stop to the Restore and Delete dialogs (also skipped in docs/evidence/T96-review-m29.md, finding 16). |
| 5 | Reuse and altitude: the fix for ttk check boxes drawn half-ticked was copied into the Stats window and the viewer with the same comment, and the code then read the box's state instead of its variable. | Fixed in `4a0e1cd`: `gui_common.CheckBox` keeps its variable and has `checked`. The Restore dialog's box uses it too. |
| 6 | Reuse: Edit stats and the viewer each added a variable trace and removed it on the widget's `<Destroy>`. | Fixed in `4a0e1cd`: `gui_common.on_write`. |
| 7 | Altitude: the generic viewer found Jump to sections by reading the stats report's layout, including the table header rule, and also scanned error text and tracebacks. | Fixed in `4a0e1cd`: `TextViewer.set_text` takes the sections, the Stats window gets them from `statcli.report_sections` beside `format_report`, and error text has none. Having `format_report` record its headings as it writes them was skipped: they are written in eight places, two of them in helper functions, and the command does not need them. |
| 8 | Altitude: Edit stats walked two levels of widgets by hand to bind the mouse wheel, so a deeper frame would lose wheel scrolling. The agent proposed a `ScrolledFrame` helper that also keeps the scroll region current. | Wheel binding fixed in `4a0e1cd`: it uses `gui_common.descendants`, which the GUI tests now import instead of their own copy. The `ScrolledFrame` class was skipped: the sidebar and Edit stats are its only users, and Edit stats reserves its column widths so the columns stay still while the user types. |
| 9 | Altitude and simplification: whether a stat was saved depended on a set that a variable trace kept, and `_stat_value` read that set again after `var.set` had run the trace. | Fixed in `4a0e1cd`: `_differs` compares the typed text with the stat's value each time, and `initial` and `_changed` are gone. Test: `test_edit_value_clamped_back_to_the_old_value_is_not_a_change`. |
| 10 | Simplification: the width reserved for a stat's notes was worked out from other strings than the notes shown (`fmt(value)` against the shown text), so rewording one would let columns shift while typing. | Fixed in `4a0e1cd`: `_hints` gives both. |
| 11 | Simplification and altitude: `BackupDialog`'s `pre_restore: bool | None` was only ever `False` or `None` after T104. | Fixed in `4a0e1cd`: an `offer_pre_restore` flag. T103 (Dialog helper without a backup) still replaces the dialog. |
| 12 | Simplification: the Stats window kept a list of IDs next to the list of backups and appended to both. | Fixed in `4a0e1cd`. |
| 13 | Simplification: `App.on_stats` took a backup only for `on_backup_stats`. | Fixed in `4a0e1cd`. |
| 14 | Efficiency: each change of Read from or `--all` runs the whole build again: loading and parsing scenes, suggestions and imports. Measured on the installed games: 0.28 s (Wayhaven Book One), 0.31 s (Lords of Infinity), 1.2 s (Blood Money), 2.75 s (Wayhaven Book Three). Reading the saves costs about nothing and formatting 2 to 5 ms. | Deferred as D20 (Stats rebuilds the whole game for each option). The fix splits `statcli.build_report`, outside the reviewed diff, and changes the design's rule that each option change builds again in the background. |
| 15 | Efficiency: a build that a newer one replaces keeps running and competes for the GIL. Blood Money took 1.18 s alone and 2.10 s with one replaced build running. | Deferred as D20, which removes most replaced builds. |
| 16 | Efficiency: a closed window's poll and worker keep running until the build ends, and its result is still logged. | Skipped. Logging that result is intended and tested (`test_stats_closing_slow_window_leaves_second_report_alone`), and the poll stops with the worker. |
| 17 | Efficiency: Find searches and tags the whole report on every key press: 38 ms for `e` and 150 ms for a single space on a 2,207-line report. | Skipped. Queries of two letters or more take 17 ms or less. |
| 18 | Reuse in tests: `stats_viewer` searched the window for the viewer that `window.viewer` holds. | Fixed in `4a0e1cd`. |
| 19 | Reuse in tests: six tests repeated opening Stats, waiting and taking the window. | Fixed in `4a0e1cd`: `open_stats`. |
| 20 | Simplification in tests: `wait_for_stats` callers passed running totals, so adding a step meant renumbering. | Fixed in `4a0e1cd`: `rebuild` waits for one more report. |
| 21 | Reuse in tests: two tests repeated the `gc.collect` that `invoke_stats` does before starting a worker. | Fixed in `4a0e1cd`: `start_stats`. |
| 22 | Reuse in tests: two tests patched the clipboard the same way. | Fixed in `4a0e1cd`: a `clipboard` fixture. |
| 23 | Reuse in tests: five lookups of widgets by their text were written inline. | Fixed in `4a0e1cd`: `widgets_by_text`. |
| 24 | Reuse in tests: three tests each define a report stub that waits for an event. | Skipped. Each holds a different request and returns different text, so a shared factory would need an option for each. |

The efficiency angle found no closure that keeps a large scope alive, and measured the Read from scan at 1 to 1.6 ms for 29 to 41 backups.

While applying the fixes, `ReadOnlyText.replace` turned out to override `tk.Text.replace` with another signature; it was renamed `set_text` before `4a0e1cd`.

## /code-review high main

No repository CLAUDE.md or AGENTS.md exists, so the conventions angle had nothing to check.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | Holding Ctrl+T opens one Stats window and one build per key repeat, since the Stats button is no longer disabled during a build. | Skipped. docs/planning/gui-redesign.md (Stats window) says each Stats… opens a new window; the old disabled button guarded the one shared report. |
| 2 | nit | A build that replaced a running one logged its own "Building stats…", so the log showed starts without a result. | Fixed in `b8e3624`. Test: `test_stats_late_report_cannot_overwrite_new_options` counts one start line. |
| 3 | nit | Jump to listed the whole wrapped line "Scenes used for limits, best path in order: …" as a section title. | Fixed in `b8e3624`: a title stops before its colon. docs/planning/gui-redesign.md (Stats window) says so. Test: `test_stats_jump_to_sections_ignores_indented_lines`. |
| 4 | nit | Shift with the mouse wheel scrolled Edit stats up and down, although its columns can now be wider than the dialog. | Fixed in `b8e3624`: Shift scrolls sideways. Test: `test_edit_focus_scrolls_a_hidden_column_into_view`. |
| 5 | pre_existing | The spinbox arrows might step a fractional value to another fraction that saving rejects. | No change needed. With Tk 8.6.14 a ttk spinbox steps 2.5 to 4, a whole number. |

The three new assertions in `b8e3624` failed against the code before it.

## /security-review

No findings. The Find query reaches Tk's `search` as one argument after `--`, without `-regexp`, and the match positions are only used as text indices. Backup labels, IDs and kinds reach the Read from list as a Python list, which tkinter quotes as a Tcl list, and the selection is read by position. Report text, error text and log lines go in through `Text.insert`. Every new binding, timer and trace uses a Python callable. The Stats window reads a backup's `remote/` folder from the scanned backup's own path, not from `backup.json`, and only reads it. Edit stats still saves through `create_edited_backup`, and Restore still opens its dialog and goes through `restore()`.

## Not checked in a game

The fixes change how Edit stats decides that a stat changed, how the Restore dialog builds its check box, and how the Stats window logs and names sections. GUI tests cover each of these. They were not tried beside a running game after T100 (Try the new window with the user). No fix touches auto backups or the restore itself.

## Branch name

The branch is `codex/m30-stats-windows`, not `m30-stats-windows` as structured-project-workflow-reference.md (Git workflow) names milestone branches. The merge to `main` is a fast-forward either way.
