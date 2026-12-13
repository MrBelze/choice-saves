Evidence for T63 (Review M21 changes), v1.1

Date: 2026-12-13. Reviewed branch `m21-stats-window` from `main` (`432fea4`) to `c7566ff`, which is T62 (Build the report without freezing the window). The review followed the order in structured-project-workflow-reference.md (Milestone review). T61 (Stats report window) and T62 were written in OpenAI Codex. This review ran in Claude Code (Opus). The fix commits are on the same branch.

After the fixes, 443 tests pass with warnings treated as errors. The four configured games' `choice-saves stats` reports and drafts are the same as on `main`.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. The fixes are in `71c7b2b` (refactor(gui): share the report and its errors with the command).

| # | Finding | Outcome |
|---|---|---|
| 1 | The window and the command each built the report themselves, and only the command knew which errors are expected. The worker caught every exception and showed only its message, so a bug looked like an ordinary error and lost its traceback. | Fixed. `statcli.report_text` and `statcli.REPORT_ERRORS` are shared. A bug shows its traceback and prints it to stderr. Covered by `test_stats_bug_shows_its_traceback`. |
| 2 | The worker queued exception objects, whose tracebacks kept the parsed scenes alive. | Fixed. It queues `(ok, text)`. |
| 3 | `game_inputs` wrote the games/<id>.json rule a second time. | Fixed. `config.config_file` holds the rule, and `config_path` and `game_inputs` both use it. |
| 4 | `Path(args.games_dir)` repeated a conversion the parser already does. | Fixed. |
| 5 | A fourth copy of the button enable/disable expression, written the other way round. | Fixed. An `_enable` helper. |
| 6 | An untested guard around starting the thread, which only matters when threads run out. | Fixed. Removed. |
| 7 | The tests repeated the scene setup and the Toplevel lookup. | Fixed. `add_scenes` and `stats_windows` helpers. |
| 8 | The thread and queue code serves only the stats report; a general "run in the background" helper could serve later slow actions. | Skipped. Stats is the only slow action today. |
| 9 | The status line is joined from a stats part and the other text. | Skipped. T62 puts the message on the status line, and a refresh during the build must not erase it. |
| 10 | Every click parses the scenes again. | Skipped. The build runs on the worker thread, so the window stays responsive. |
| 11 | A worker stuck on a stalled drive keeps polling. | Skipped. A stuck read cannot be cancelled. A worker that ends without a result is handled, see /code-review #1. |
| 12 | The window shows command-line hints such as `--save-dir` and `--all`. | Deferred: D06 (Command-line hints in the Stats window). |
| 13 | The report code lives in the command module. | Skipped. Moving it changes no behavior and can wait. |
| 14 | The stats tests call `gc.collect()` before each build. | Skipped. Test-only Tk cleanup, explained in the helper's comment. |

## /code-review high main

The fixes are in `9bc74a7` (fix(gui): free the Stats button when the report ends without a result).

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | A worker that ended with nothing queued, for example because printing the traceback failed, left Stats… disabled and the poll running for good. | Fixed. The error is queued before it is printed, and the poll stops with "The report stopped without a result." once the worker has ended. Covered by `test_stats_worker_that_ends_without_a_result_frees_the_button`. |
| 2 | nit | The README feature line no longer said the command checks a config. | Fixed. |
| 3 | nit | The README's Stats report section did not mention the Stats… button. | Fixed. |

## /security-review

No findings. Report text, window titles and error messages reach Tk as plain string arguments, so Tcl never treats them as code. The change adds no subprocess call. No new file path comes from game data, because config ids are already checked against `^[a-z0-9][a-z0-9_-]*$`. Tracebacks show only the local user's own paths and files, in a local message box and on stderr.
