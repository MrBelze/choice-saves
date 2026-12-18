Evidence for T119 (Review M32 changes), v1.4

Date: 2026-12-18. Reviewed branch `m32-shared-save-folders` from `main` (`6511b4c`) to `f2635df`, 3 commits, which hold the v1.4 plan, T117 (Touch only the game's own files) and T118 (Shortcuts for nine games). The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus), which also wrote the code. The fix commits are on the same branch, `dedfcc0` and `7a2f7d3`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`.

After the fixes, 903 tests pass (891 before M32), `ruff check .` and `ruff format --check .` pass, and TODO.md validates.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once.

| # | Finding | Outcome |
|---|---|---|
| 1 | Reuse, simplification and altitude: `restore` repeated the prefix rule of `read_save_dir` in two calls of `read_flat_dir`. The prefix has a default, so a call that forgot it would have deleted the other game's saves. | Fixed in `dedfcc0`: `restore` reads the save folder only through `read_save_dir`. |
| 2 | Altitude: nothing checked that games sharing a save folder have separate prefixes, so a copied or too short `file_prefix` would let a restore of one game delete the other's saves. | Fixed in `dedfcc0`: `load_games` refuses such configs. |
| 3 | Altitude: only `restore` filtered an older whole-folder backup, so Edit stats and the Current page window still used all its files. | Fixed in `dedfcc0`: `verify_backup` returns only the game's own files when it is given the game. |
| 4 | Altitude: `matching_backup_ids` compares every file in a backup, so an older backup that also holds another program's files is not marked Live after a restore. | Skipped. None of the 161 backups here holds such a file, and the effect is a missing mark and one extra auto backup. |
| 5 | Simplification: a test helper had one caller, a test ran twice for one extra check, and a test repeated the prefix rule. | Fixed in `dedfcc0`. |
| 6 | Simplification: the README said in two neighbouring table rows that other games' files are ignored. | Fixed in `dedfcc0`. |
| 7 | Efficiency: nothing to change. The filter runs before a file is opened, so the app no longer reads or hashes the other game's files. | No change needed. |

## /code-review high main

The repository has no CLAUDE.md or AGENTS.md. This table lists findings graded important.

| # | Finding | Outcome |
|---|---|---|
| 1 | The check from /simplify finding 2 compared `save_dir` as written. Steam links `~/.steam/steam` to `~/.local/share/Steam`, so two configs could name one folder in two ways and pass. | Fixed in `7a2f7d3`: the check compares the real folders, with a test on a linked folder. |

The review also read Guns of Infinity's `util.js`. The game writes only under its own name and only reads Sabres of Infinity's saves, so playing Guns should not change Sabres' files. This comes from reading the code, not from a running game.

## /security-review

No findings. Restore writes and removes only names read from the two folders themselves, never names from `backup.json`. An entry without the game's prefix is skipped before it is opened, so a link there is not followed, and an entry with the prefix must still be a plain file. `verify_backup` still checks every file in a backup before it filters them.

## Other checks

- **Real saves, read only:** for each of the five configured games, `read_save_dir` returns the same files as reading the whole folder, and all 161 backups pass `verify_backup` and hold only their game's files. In folder `446310`, the prefixes split Sabres of Infinity's four files from Guns of Infinity's four.
- **Tests catch the bug:** with the prefix filter taken out of a copy of the code, six of the new tests fail.
- **Not checked in a game:** T127 (In-game check: shared save folder) restores Guns of Infinity and then opens Sabres of Infinity.
