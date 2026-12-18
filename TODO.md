# TODO.md

<!--
House style:
- Keep section headers exactly as written.
- Keep one task per `### TNN` block and one milestone per `### MNN` block.
- Use explicit fields for any state that scripts or agents must act on.
- Use ISO dates: YYYY-MM-DD.
- Do not hide blocker state only in notes.
- Keep field order stable across tasks.
- Markdown uses the literal `none` for nullable fields; converters must map `none` to JSON null before schema validation.
- An ID names the same item for the project's lifetime and is never reused for another item. New blocks in a new project version's plan continue after the previous version's highest M, T and D IDs; they do not restart at 01 (`todo_ids.py --rev <archive tag>` prints the next free IDs). Blocks carried into the new plan keep their IDs.
- Each earlier version keeps one ORDERING_NOTES line, copied verbatim into every later plan, for example:
  `* history: T01-T172, M01-M18, D01-D71 belong to v1.0; read with git show v1.0-archive:TODO.md`
- A plan that carries blocks from earlier versions lists their IDs in one ORDERING_NOTES line, rewritten at each version, for example:
  `* carried: T164-T167, M18, D01-D17, D19`
- Outside this file (commits, evidence files, session logs), cite an ID together with its title, for example `T173 (Retry failed scans)`.
- Coding agents read this file at the start of every session. Say each thing once, in plain words:
  - goal, deliverable, done_when, verify, outcome, blocked_reason, reason and revisit_after are one sentence each, at most about 250 characters, and none repeats another field.
  - goal is the problem or need, not the fix. deliverable is what changes, not how. done_when is one observable condition; if it needs more, split the task. verify lists this task's own checks, not the gates the project's agent instructions require for every task.
  - recommended_model names a tool with a model family or Codex effort, never a model version. A first serious test review (Phase 6a) says in done_when that the reviewer is not the model that implemented the code. The Phase 6b task that writes those tests lists that review in depends_on.
  - Each milestone that changes code ends with a task titled `Review M<NN> changes` (structured-project-workflow-reference.md, Milestone review). It depends on every other task in its milestone, and the next milestone's first task depends on it.
  - Detail that does not fit (test inputs, design reasoning, rejected alternatives, exact formats) goes in a planning subdoc, ADR or evidence file, and notes links to it.
  - notes holds at most two sentences of context no field carries, plus links. Rewrite it instead of appending dated updates; git keeps the old text. The tool or model that did the work belongs in the evidence file.
  - PLAN_METADATA notes is one sentence about the plan, not an execution log.
  - No filler such as "as needed", "where appropriate" or "ensure that".
-->

## PLAN_METADATA
* workflow_version: 2
* plan_version: v1
* plan_status: active
* project_status: in_progress
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: shared_save_folders_then_game_configs_then_in_game_checks_then_release
* updated_on: 2026-12-18
* source_docs: [README.md, docs/planning/stat-tool.md, docs/planning/v1.4-games.md]
* notes: v1.4 adds seven games, after making the app touch only a game's own files, because Guns of Infinity and Sabres of Infinity share one save folder.

## FIELD_RULES
* date_format: YYYY-MM-DD
* task_status_vocab: [pending, in_progress, blocked, done, deferred, cancelled]
* milestone_selection_rule: current milestone is the first milestone whose task_ids are not all done
* null_literal: none
* null_conversion_rule: convert the markdown literal `none` to JSON null before schema validation
* completed_on_required_when: status=done
* blocked_reason_required_when: status=blocked
* consistency_rule: each task `milestone` must match the milestone whose `task_ids` list includes that task, and vice versa
* uniqueness_rule: milestone IDs, task IDs, and deferred-item IDs must be unique by ID value
* notes_rule: notes may add context, but must not be the only place where machine-critical state appears

## MILESTONES
### M32 — Shared save folders
* outcome: Two games can share one save folder without a backup or restore of one touching the other's saves, and Ctrl+1 to Ctrl+9 select games.
* task_ids: [T117, T118, T119]
* notes: none

### M33 — New games
* outcome: The app backs up, restores and edits saves of Sabres of Infinity, Guns of Infinity, A Study in Steampunk, The War for the West, The Vampire Regent, An Unexpectedly Green Journey and Hunter: The Reckoning — Day For Night.
* task_ids: [T120, T121, T122, T123, T124, T125, T126, T127, T128, T129]
* notes: Config values and the rule for choosing stats are in docs/planning/v1.4-games.md.

### M34 — Release v1.4
* outcome: People who download from GitHub get v1.4 and can read what changed since v1.3.
* task_ids: [T130]
* notes: none

## TASKS
### T117 — Touch only the game's own files
* milestone: M32
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-18
* blocked_reason: none
* updated_on: 2026-12-18
* goal: Steam keeps Guns of Infinity's saves in Sabres of Infinity's folder, and the app copies and restores whole folders, so restoring one game would overwrite or delete the other's saves.
* deliverable: Backups, auto backups, Live marks and restores that use only the files whose names start with the game's `file_prefix`, and README text that says so.
* done_when: In a test with two games in one save folder, backing up, auto backing up and restoring one game leaves every file of the other byte-identical.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_restore.py -k shared`
* notes: All 161 backups on this PC hold only files with their game's prefix, so they restore as before. A restore refuses a backup that holds none of the game's own files, because it would only delete saves.

### T118 — Shortcuts for nine games
* milestone: M32
* recommended_model: Claude Code / Opus
* depends_on: [T117]
* status: done
* completed_on: 2026-12-18
* blocked_reason: none
* updated_on: 2026-12-18
* goal: Ctrl+1 to Ctrl+5 reach only the first five games, and the sidebar will list twelve.
* deliverable: Ctrl+1 to Ctrl+9 for the first nine games in sidebar order, and the README's shortcut table.
* done_when: In a GUI test with ten fake games, Ctrl+9 shows the ninth game.
* verify: `python3 -m pytest -q tests/test_gui.py -k key`
* notes: The sidebar already scrolls, and Up and Down reach every game.

### T119 — Review M32 changes
* milestone: M32
* recommended_model: Claude Code / Opus
* depends_on: [T117, T118]
* status: done
* completed_on: 2026-12-18
* blocked_reason: none
* updated_on: 2026-12-18
* goal: M32's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M32 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M32 branch or recorded as a deferred item.
* verify: `docs/evidence/T119-review-m32.md` gives each finding with its fix commit or its D## ID.
* notes: The fixes are dedfcc0 and 7a2f7d3; see docs/evidence/T119-review-m32.md.

### T120 — Sabres of Infinity config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T119]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit Sabres of Infinity saves, and Guns of Infinity needs its config to allow imported characters.
* deliverable: games/sabresofinfinity.json, a config test, the README's game list and docs/evidence/T120-sabresofinfinity.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured Sabres of Infinity stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats sabresofinfinity`, whose Config check lists only differences the evidence file explains.
* notes: none

### T121 — Guns of Infinity config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T120]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit Guns of Infinity saves, and their Lords of Infinity wealth is already above that game's 100,000 limit.
* deliverable: games/gunsofinfinity.json with `imports_from` set to `sabresofinfinity`, a 1,000,000 wealth limit in games/lordsofinfinity.json, a config test, the README's game list and docs/evidence/T121-gunsofinfinity.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured Guns of Infinity stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats gunsofinfinity`, whose Config check lists only differences the evidence file explains. The same holds for `lordsofinfinity`.
* notes: The save folder is 446310, not the game's own app id 446330. The user chose the 1,000,000 limit for every money stat.

### T122 — A Study in Steampunk config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T121]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit A Study in Steampunk saves.
* deliverable: games/studyinsteampunk.json, a config test, the README's game list and docs/evidence/T122-studyinsteampunk.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows all nine stats-screen stats with their current values.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats studyinsteampunk`, whose Config check lists only differences the evidence file explains.
* notes: none

### T123 — The War for the West config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T122]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit The War for the West saves.
* deliverable: games/warforwest.json, a config test, the README's game list and docs/evidence/T123-warforwest.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured War for the West stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats warforwest`, whose Config check lists only differences the evidence file explains.
* notes: The game declares 1,477 numeric stats, and its relations are small counters, not percentages.

### T124 — The Vampire Regent config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T123]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit The Vampire Regent saves.
* deliverable: games/vampireregent.json, a config test, the README's game list and docs/evidence/T124-vampireregent.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured Vampire Regent stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats vampireregent`, whose Config check lists only differences the evidence file explains.
* notes: The stats tool cannot follow most of this game's changes, because they use computed amounts, so many limits come from the stats screen's tiers.

### T125 — An Unexpectedly Green Journey config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T124]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit An Unexpectedly Green Journey saves.
* deliverable: games/greenjourney.json, a config test, the README's game list and docs/evidence/T125-greenjourney.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured Green Journey stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats greenjourney`, whose Config check lists only differences the evidence file explains.
* notes: The game saves checkpoints as extra files, which Edit stats copies unchanged.

### T126 — Hunter: The Reckoning — Day For Night config
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T125]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The user wants to back up, restore and edit Day For Night saves.
* deliverable: games/dayfornight.json, a config test, the README's game list and docs/evidence/T126-dayfornight.md with the reason for each hand-set limit.
* done_when: Edit stats on a backup of the real saves shows every configured Day For Night stat with its current value.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats dayfornight`, whose Config check lists only differences the evidence file explains.
* notes: The stats screen picks dots by a stat's value, so a value outside 1 to 5 for attributes or 1 to 3 for skills can stop the game with an error.

### T127 — In-game check: shared save folder
* milestone: M33
* recommended_model: Claude Code / Opus with the user
* depends_on: [T121]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: It is unknown whether Guns of Infinity loads a restored save from the folder it shares, and whether Sabres of Infinity's save survives that.
* deliverable: docs/evidence/T127-shared-save-folder.md with an edited Guns of Infinity backup restored, the user's report from its stats screen, and the hashes of Sabres of Infinity's files before and after.
* done_when: Guns of Infinity's stats screen shows the edited values, and Sabres of Infinity then opens on its own save.
* verify: The evidence file shows the same hash for each Sabres of Infinity file before the restore and after Guns of Infinity quits.
* notes: Steam Cloud stays off for both games.

### T128 — In-game check: checkpoints and save slots
* milestone: M33
* recommended_model: Claude Code / Opus with the user
* depends_on: [T125, T126]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: It is unknown how An Unexpectedly Green Journey's checkpoints and Day For Night's save slots treat an edited save.
* deliverable: docs/evidence/T128-checkpoints-and-slots.md with an edited backup of each game restored, the user's report from its stats screen, and what loading an older checkpoint or slot does to the edit.
* done_when: Each game's stats screen shows the edited values, and the README says what loading a checkpoint or slot does to an edit.
* verify: The evidence file gives each edited stat's value on the stats screen before and after the checkpoint or slot is loaded.
* notes: Steam Cloud stays off for both games.

### T129 — Review M33 changes
* milestone: M33
* recommended_model: Claude Code / Opus
* depends_on: [T120, T121, T122, T123, T124, T125, T126, T127, T128]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: M33's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M33 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M33 branch or recorded as a deferred item.
* verify: `docs/evidence/T129-review-m33.md` gives each finding with its fix commit or its D## ID, and `docs/evidence/T113-option-effects/compare.py`, rerun with a backup of each new game, finds no disagreement.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T130 — Release v1.4
* milestone: M34
* recommended_model: Claude Code / Opus with the user
* depends_on: [T129]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-18
* goal: The v1.4 changes are only on `main`, so the GitHub release still offers v1.3.
* deliverable: An annotated `v1.4` tag on `main`, pushed to GitHub, and a GitHub release for it that lists the changes since v1.3.
* done_when: `gh release view v1.4` shows the release with its list of changes.
* verify: `git ls-remote origin refs/tags/v1.4` prints the same hash as `git rev-parse v1.4`.
* notes: none

## DEFERRED_ITEMS
### D03 — Gosub and goto inside a guarded block
* status: deferred
* reason: A guard's floor counts the subtracts that can run after it in its block, but not those in a `*gosub` called there or repeated by a `*goto` back inside the block, so that floor can be higher than the game allows.
* revisit_after: A game's scenes have a `*gosub` or a backward `*goto` inside a block guarded on a stat that the block subtracts from.
* notes: carried from v1.3; earlier notes at v1.3-archive. D04 would remove the gap, which docs/planning/stat-tool.md lists (Known gaps).

### D04 — Guards as clamps on the flow graph
* status: deferred
* reason: Guard floors come from the indentation tree, so a `*goto` loop inside a guarded block counts as bounded and an early exit such as `*if x <= 0` then `*finish` gives a later subtract no floor; clamping the stat on the condition's edges in flow.py handles both.
* revisit_after: A game's limits depend on a guard that the indentation rules miss, or D03 comes up.
* notes: carried from v1.3; earlier notes at v1.3-archive. See docs/evidence/T56-review-m19.md.

### D05 — Real NW.js build check
* status: deferred
* reason: No real NW.js ChoiceScript build was available for T59, so the `package.nw` reader is tested only on hand-made zips and folders.
* revisit_after: A ChoiceScript game packaged with NW.js is installed here, or someone reports one the stats tool cannot read.
* notes: carried from v1.3; earlier notes at v1.3-archive. The method is in docs/evidence/T59-real-builds.md (NW.js build).

### D07 — Checkpoint scene jumps sum every scene
* status: deferred
* reason: Every Lords of Infinity chapter jumps back to the `savegame` checkpoint scene, which the walk counts as a loop, so the stats tool sums every scene and its counter limits come out far too high.
* revisit_after: The stats tool's limits are next worked on, or a new config needs counter limits from a game with a checkpoint scene.
* notes: carried from v1.3; earlier notes at v1.3-archive. v1.4's configs set such limits by hand, as docs/planning/v1.4-games.md says; docs/planning/stat-tool.md (Known gaps) explains why skipping jumps to `startup` would not help.

### D12 — Draft a whole config for a new game
* status: deferred
* reason: Adding a game means finding its name, save folder and file prefix by hand, and `--draft` prints only the `stats` list; the `*PSstate` file in each Steam `remote/` folder and its `choice_title` give all three.
* revisit_after: The user adds a game whose name, save folder or file prefix is not known yet.
* notes: carried from v1.3; earlier notes at v1.3-archive. v1.4 adds seven games without it, because planning v1.4 found those values for all of them; https://github.com/yasirkula/UnityChoiceOfGamesSaveManager finds games this way at each start.

### D18 — Stale list while a label draft's backup is unreadable
* status: deferred
* reason: When a scan reads some backups but not the one whose label the user is still typing, `App.refresh` keeps the old list to save the draft, so new auto backups, counts and Live marks wait until the draft is saved or undone.
* revisit_after: A user reports a list that stopped updating.
* notes: carried from v1.3; earlier notes at v1.3-archive. Found by the T96 review; see docs/evidence/T96-review-m29.md (/code-review finding 5).

### D19 — Selected row hidden at the list's bottom
* status: deferred
* reason: Tk's `Treeview.see` scrolls a row from below the view only until it is the partly shown last row, so Ctrl+L or the selection after Delete can leave the selected backup mostly hidden.
* revisit_after: The user finds a selected backup hidden at the bottom of the list.
* notes: carried from v1.3; earlier notes at v1.3-archive. Found while taking T100's screenshots; see docs/evidence/T100-new-window-check.md. One fix is to scroll one more row when `bbox` shows the row cut off.

### D20 — Stats rebuilds the whole game for each option
* status: deferred
* reason: Each change of Read from or `--all` parses the game's scenes again, up to 2.75 s for Wayhaven Book Three, and a build that a newer one replaces keeps running and slows it.
* revisit_after: The user finds the Stats window slow to switch options.
* notes: carried from v1.3; earlier notes at v1.3-archive. Found by the T101 review; see docs/evidence/T101-review-m30.md (/simplify findings 14 and 15). One fix splits `statcli.build_report` so a window keeps the parsed game until F5 and only reads the saves and formats again.

### D25 — Page reader and walk disagree on the page's scene
* status: deferred
* reason: `read_page` follows a save's line into another scene only past quiet lines, while the walk runs every line, so after a `*goto` before a `*goto_scene` the code shows the old scene and the options the new one.
* revisit_after: A user finds option rows that do not move the code, or the page reader's jump rules change again.
* notes: carried from v1.3; earlier notes at v1.3-archive. Found by the T87 review; none of the 161 real backups is affected. See docs/evidence/T87-review-m27.md (/simplify finding 18).

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* history: T52-T64, M19-M22, D03-D06 belong to v1.1; read with git show v1.1-archive:TODO.md
* history: T65-T76, M23-M24, D07-D15 belong to v1.2; read with git show v1.2-archive:TODO.md
* history: T77-T116, M25-M31, D16-D25 belong to v1.3; read with git show v1.3-archive:TODO.md
* carried: D03-D05, D07, D12, D18-D20, D25
* T117 comes before every config, because adding Guns of Infinity or Sabres of Infinity without it would let a restore of one delete the other's saves.
* T120 comes before T121, because the stats tool needs the Sabres of Infinity config to follow an import into Guns of Infinity.
* T120 to T126 run one at a time, because each edits tests/test_config.py and README.md.
* T127 needs only T121, and T128 only T125 and T126, so the user can do either check while other configs are in progress.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
