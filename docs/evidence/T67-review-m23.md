Evidence for T67 (Review M23 changes), v1.2

Date: 2026-12-13. Reviewed branch `m23-lords-of-infinity` from `main` (`44d76e1`) to `9bebc4d`. The review followed the order in structured-project-workflow-reference.md (Milestone review). T65 (Lords of Infinity config), T66 (In-game check: Lords edited stats) and this review ran in Claude Code (Opus). The review also covered three TODO.md commits made on the branch between those tasks (`4e94230`, `8644dd6`, `f328476`, which add D08 to D12 and M24). The fix commits are on the same branch.

The branch changes no application code: one config, its test, docs and TODO.md. After the fixes, 447 tests pass with warnings treated as errors, and `ruff check .` passes.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude.

| # | Finding | Outcome |
|---|---|---|
| 1 | D07, the README, the stats tool design doc and the T65 evidence blamed the summing on `*goto_scene startup` at `premade:405`. The report names only the first back jump. The scenes have 35: 32 from the chapters to the `savegame` checkpoint scene and 3 to `startup`. Skipping jumps to `startup` would change nothing for this game. | Fixed in `7f6c009`. All four name the checkpoint scene, and D07 is now "Checkpoint scene jumps sum every scene". The walk fix stays deferred as D07: the walk would have to treat `savegame` as a checkpoint, a medium-sized change to `scene_plan`, `scenes_before` and `next_scenes`. |
| 2 | The README and the stats tool design doc describe that gap in nearly the same words. | Kept both, as for the other gaps, because they have different readers. The README entry is now general and shorter. |
| 3 | The two-line A-to-Z order check was in three config tests. | Fixed in `006bb75`: one parametrized test, `test_grouped_config_lists_groups_and_labels_a_to_z`. |
| 4 | D08's reason ended "but v1.2 only adds Lords of Infinity", which no longer matches the plan since M24. | Fixed in `7f6c009`. |
| 5 | The T65 evidence's limits table repeats "The tool suggests 0 to 100", and three rows only point to the Config check. | Skipped. The table keeps one row per configured stat so each can be looked up. |
| 6 | The README checkpoint bullet is one game's note in a general section. | Skipped. Lords of Infinity is the only configured game with its own checkpoints. |
| 7 | The per-game config tests repeat the same header assertions and their config's stat list. | Skipped. No shared helper exists, and the new test follows the existing pattern. |
| 8 | `_expand_vars` reads `.env` again for each game when `STEAM_ACCOUNT_ID` is not set, so a fifth config adds one more read at startup. | Skipped. Existing code, and the cost cannot be measured with five games. |

The efficiency angle found nothing else: the config is data and adds no work to a hot path.

## /code-review high main

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | The README checkpoint bullet said the game loads its stat copies "after a bad ending". Only the bad ending's "Restart from the last checkpoint" option does; "Return to the beginning" goes to `startup` (`bad_ends:546-552`). The T65 evidence had the same wording. | Fixed in `9bebc4d`. |
| 2 | nit | No check had run with Lords of Infinity open, so the running check, which matches `/proc/<pid>/exe` with the configured executable, was not shown to work for this game. | No change needed. Checked in T67: with the game at its menu, `gamecheck.game_pids` found 5 processes of the configured executable and `restore.check_not_running` refused with "Lords of Infinity is running. Quit the game first; it cannot reload a save while open." With the game closed, it found none and allowed the restore. |

## /security-review

No findings. The new config's paths go through the same `abs_path()` expansion and absolute-path check as the other configs. The executable is only compared with running processes, never run. `file_prefix`, `main_save` and `edit_saves` are joined by concatenation and contain no `/` or `..`. Stat names, labels and groups are only JSON keys and display text. The diff has no account number, email address or home path: the config uses `$STEAM_ACCOUNT_ID`, and the evidence writes `userdata/<account>/`.
