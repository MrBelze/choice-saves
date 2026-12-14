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
* plan_version: v4
* plan_status: active
* project_status: in_progress
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: lords_config_then_backup_list_features
* updated_on: 2026-12-14
* source_docs: [README.md, docs/planning/stat-tool.md]
* notes: v1.2 adds Lords of Infinity, automatic backups while the game runs that the user can keep, a mark on the backup that matches the live save, and renaming a backup's label.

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
### M23 — Lords of Infinity
* outcome: The user can back up, restore and edit Lords of Infinity saves in the app.
* task_ids: [T65, T66, T67]
* notes: none

### M24 — Backup list features
* outcome: The user can undo recent choices from automatic backups and keep any of them, see which backup matches the live save, and rename a backup's label.
* task_ids: [T73, T74, T68, T69, T70, T71, T75, T76, T72]
* notes: none

## TASKS
### T65 — Lords of Infinity config
* milestone: M23
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The user wants to back up, restore and edit Lords of Infinity saves, which the app does not know about.
* deliverable: games/lordsofinfinity.json with 43 grouped, labelled stats from the game's stats screen, plus a config test, README mentions and an evidence file for the limits.
* done_when: The app lists Lords of Infinity, and Edit stats on a backup of the real saves shows the 43 stats in their groups with their current values.
* verify: `python3 -m pytest -q tests/test_config.py`, then `./choice-saves stats lordsofinfinity`, whose Config check lists only differences the evidence file explains.
* notes: The stats tool sums every scene for this game (D07), so wealth (0-100,000, the user's choice), inf_rti and third_strength are set by hand. See docs/evidence/T65-lords-of-infinity.md.

### T66 — In-game check: Lords edited stats
* milestone: M23
* recommended_model: Claude Code / Opus with the user
* depends_on: [T65]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: It is unknown whether Lords of Infinity loads restored saves and shows edited stats the way Blood Money and Wayhaven do.
* deliverable: An edited backup with one attribute, one relation, one squadron stat and wealth changed, restored, and the user's report from the stats screen.
* done_when: The stats screen shows all four edited values.
* verify: Read state and statetemp after the game quits and compare their hashes with the restored backup.
* notes: Idealism replaced the squadron stat, which the stats screen shows only from aos_state 15. See docs/evidence/T66-lords-edited-stats-in-game.md.

### T67 — Review M23 changes
* milestone: M23
* recommended_model: Claude Code / Opus
* depends_on: [T65, T66]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: M23's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M23 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M23 branch or recorded as a deferred item.
* verify: `docs/evidence/T67-review-m23.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T73 — Keep stat editing controls visible
* milestone: M24
* recommended_model: OpenAI Codex / high effort
* depends_on: [T67]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: Long stat lists can push the save button off screen.
* deliverable: A resizable editor with a scrolling stat list and fixed backup information and save controls.
* done_when: The user can reach the last Lords of Infinity stat and save an edited backup on a 720p display.
* verify: Exercise scrolling, keyboard navigation and saving with long and short lists at screen heights of 720, 1080 and 1440 pixels.
* notes: none

### T74 — Clamp manually entered stat values
* milestone: M24
* recommended_model: OpenAI Codex / high effort
* depends_on: [T73]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: Typing a number outside a stat's limits causes an error when saving.
* deliverable: The editor corrects typed numbers on focus loss, Enter and save, with GUI tests and a README update.
* done_when: The edited backup contains the nearest allowed value for each out-of-range entry and preserves untouched stats.
* verify: Run `python3 -m pytest -q tests/test_gui.py tests/test_editor.py` to check both limits and invalid input.
* notes: none

### T68 — Rename a backup's label
* milestone: M24
* recommended_model: OpenAI Codex / high effort
* depends_on: [T67]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: A label can only be set when the backup is made, so a wrong or missing label stays for the life of the backup.
* deliverable: A "Rename…" button that changes the selected backup's label by rewriting only its `backup.json`, and a README line about it.
* done_when: After Rename… on a test backup, the list shows the new label and `verify_backup` still passes on that backup.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k rename`
* notes: From D10. Every other field of `backup.json` stays as it is, because `verify_backup` checks the files against them.

### T69 — Mark the backup that matches the live save
* milestone: M24
* recommended_model: OpenAI Codex / high effort
* depends_on: [T68]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The backup list does not show which backup the live save matches, so the user cannot tell whether they have played on since the last backup.
* deliverable: A mark in the backup list on every backup whose files match the live save folder, kept current while the window is open, and a README line about it.
* done_when: In a GUI test, the backup just restored to the test save folder is marked, and no backup is marked after a save file changes.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k match`
* notes: From D09. Compare file names and the SHA-256 hashes in each `backup.json` with the live files, not file times, which a copy or restore changes.

### T70 — Automatic backups while the game runs
* milestone: M24
* recommended_model: Claude Code / Opus
* depends_on: [T69]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: A choice made by mistake can only be undone from the last manual backup, which may be many pages back.
* deliverable: While the window is open and the game runs, an `auto` backup each time the save files change and settle, keeping the newest 10 auto backups per game, plus README text.
* done_when: In a GUI test with a fake running game, each settled change of the save folder adds exactly one auto backup, and the eleventh removes the oldest one.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k auto`, including a case where the files match an existing backup and no auto backup is made.
* notes: From D08 and https://github.com/yasirkula/UnityChoiceOfGamesSaveManager. A copy waits until `state` and `statetemp` stop changing, is skipped when the files match an existing backup (T69's comparison), and pruning never touches manual, pre-restore or edited backups.

### T71 — In-game check: automatic backups
* milestone: M24
* recommended_model: Claude Code / Opus with the user
* depends_on: [T70]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: It is unknown whether real games write `state` and `statetemp` in a way that gives one complete automatic backup per page.
* deliverable: docs/evidence/T71-auto-backups.md with the auto backups made while the user plays a few pages of one installed game, and the restore of one of them.
* done_when: After a restore of the auto backup taken before the last choice, the game reopens on the page with that choice.
* verify: The evidence file lists the auto backups made for each page played, and the window marks the restored backup as matching the live save before the game starts.
* notes: Lords of Infinity gave one auto backup per page, but the page turned two seconds before the game quit got none, which T76 covers. See docs/evidence/T71-auto-backups.md.

### T75 — Keep an auto backup
* milestone: M24
* recommended_model: OpenAI Codex / high effort
* depends_on: [T70]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: Only the newest 10 auto backups are kept and renaming one does not protect it, so keeping one means quitting the game, restoring it and using Back up now.
* deliverable: A "Keep" button that turns the selected auto backup into a manual one by rewriting only its `backup.json`, and a README line about it.
* done_when: In a GUI test, a kept auto backup still passes `verify_backup` and survives the next ten auto backups.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k keep`
* notes: From D14. Change `kind` from `auto` to `manual` the way `rename_backup` changes `label`, and enable Keep only for auto backups.

### T76 — Auto backup the last page when the game quits
* milestone: M24
* recommended_model: Claude Code / Opus
* depends_on: [T71]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: A page turned less than about 4 seconds before the game quits gets no auto backup, so a restore without a pre-restore backup loses that page.
* deliverable: When the window sees the game stop, an `auto` backup of the save folder unless a backup already holds it, plus README text.
* done_when: In a GUI test, a save change followed by the game stopping before the next poll adds exactly one auto backup.
* verify: `python3 -m pytest -q tests/test_gui.py -k auto`, including a case where the game stops with files that match a backup and no auto backup is made.
* notes: Found in T71, see docs/evidence/T71-auto-backups.md. The game cannot write once it has quit, so the folder read after it stops needs no settle wait.

### T72 — Review M24 changes
* milestone: M24
* recommended_model: Claude Code / Opus
* depends_on: [T73, T74, T68, T69, T70, T71, T75, T76]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: M24's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M24 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M24 branch or recorded as a deferred item.
* verify: `docs/evidence/T72-review-m24.md` gives each finding with its fix commit or its D## ID.
* notes: The review compared with `origin/main`, because T73's commit is on local `main`, and deferred one finding as D15. See docs/evidence/T72-review-m24.md.

## DEFERRED_ITEMS
### D03 — Gosub and goto inside a guarded block
* status: deferred
* reason: A guard's floor counts the subtracts that can run after it in its block, but not those in a `*gosub` called there or repeated by a `*goto` back inside the block, so that floor can be higher than the game allows.
* revisit_after: A game's scenes have a `*gosub` or a backward `*goto` inside a block guarded on a stat that the block subtracts from.
* notes: carried from v1.1; earlier notes at v1.1-archive. D04 would remove the gap, which docs/planning/stat-tool.md lists (Known gaps).

### D04 — Guards as clamps on the flow graph
* status: deferred
* reason: Guard floors come from the indentation tree, so a `*goto` loop inside a guarded block counts as bounded and an early exit such as `*if x <= 0` then `*finish` gives a later subtract no floor; clamping the stat on the condition's edges in flow.py handles both.
* revisit_after: A game's limits depend on a guard that the indentation rules miss, or D03 comes up.
* notes: carried from v1.1; earlier notes at v1.1-archive. See docs/evidence/T56-review-m19.md.

### D05 — Real NW.js build check
* status: deferred
* reason: No real NW.js ChoiceScript build was available for T59, so the `package.nw` reader is tested only on hand-made zips and folders.
* revisit_after: A ChoiceScript game packaged with NW.js is installed here, or someone reports one the stats tool cannot read.
* notes: carried from v1.1; earlier notes at v1.1-archive. The method is in docs/evidence/T59-real-builds.md (NW.js build).

### D06 — Command-line hints in the Stats window
* status: deferred
* reason: The Stats window shows the command's text, so lines such as "none given (--save-dir)" and "--all shows text and true/false" name options a window user cannot set.
* revisit_after: The window gets its own options, or a user asks what those hints mean.
* notes: carried from v1.1; earlier notes at v1.1-archive. The report text must stay the same as the command's, so a fix needs a hint style for format_report.

### D07 — Checkpoint scene jumps sum every scene
* status: deferred
* reason: Every Lords of Infinity chapter jumps back to the `savegame` checkpoint scene, which the walk counts as a loop, so the stats tool sums every scene and its counter limits come out far too high.
* revisit_after: The stats tool is next worked on, or a new config needs counter limits from a game with a checkpoint scene.
* notes: Found while planning T65; percent stats still come out 0 to 100. The T67 review found 35 back jumps (32 to `savegame`, 3 to `startup`), so skipping jumps to `startup` alone would not help; see docs/planning/stat-tool.md (Known gaps).

### D08 — Automatic backups while the game runs
* status: done
* reason: A choice made by mistake can only be undone from the last manual backup; an `auto` backup kind taken while the game runs, keeping only the newest N, would allow undoing recent pages.
* revisit_after: The next version is planned, or the user loses progress to a choice they wanted to undo.
* notes: Promoted to M24 (T70, T71); its copy rules are in T70's notes.

### D09 — Mark the backup that matches the live save
* status: done
* reason: The backup list does not show which backup the live save matches or whether the user has played on since the last backup; comparing the live files with the SHA-256 hashes in each `backup.json` would show both.
* revisit_after: The next version is planned, or D08 is taken up, since automatic backups make the list longer.
* notes: Promoted to M24 (T69).

### D10 — Rename a backup's label
* status: done
* reason: A label can only be set when the backup is made, so a wrong or missing label stays; renaming would rewrite only that backup's `backup.json`.
* revisit_after: The next version is planned, or the user wants to relabel a backup.
* notes: Promoted to M24 (T68). Seen in https://github.com/cxcp/choicescript-save-manager, which renames saves in its manager.

### D11 — Show a save's current page in the scene code
* status: deferred
* reason: The app cannot show the code of the page a save is on, so the user cannot see the stat checks behind the current choice; the scene reader and parser that the stats tool uses could show it with the save's values.
* revisit_after: M24 is merged into `main`, or the user wants to see a choice's stat checks before picking an option.
* notes: Seen as the Choice Explorer in https://github.com/yasirkula/UnityChoiceOfGamesSaveManager, which opens the save's `sceneName` at its `lineNum`. It shows spoilers, so it needs its own milestone and an opt-in window.

### D12 — Draft a whole config for a new game
* status: deferred
* reason: Adding a game means finding its name, save folder and file prefix by hand, and `--draft` prints only the `stats` list; the `*PSstate` file in each Steam `remote/` folder and its `choice_title` give all three.
* revisit_after: The user adds another game, or the next version is planned.
* notes: The Unity save manager in D11 finds games this way at each start. The five supported games' saves all hold `choice_title`.

### D13 — Redesign the GUI from three AI proposals
* status: deferred
* reason: Updating the window's look and workflow is outside M24; separate proposals from Claude, ChatGPT and Gemini, which Claude then reads to pick a winner or merge into a better design, would give more ideas than one model.
* revisit_after: M24 is merged into `main`, or the next version is planned.
* notes: Give all three models the same brief, such as screenshots of the current window and the README, so their proposals can be compared. Claude's comparison and the chosen design go in a docs/planning/ subdoc before tasks are planned.

### D14 — Keep an auto backup
* status: done
* reason: Only the newest 10 auto backups are kept and renaming one does not protect it, so keeping an auto backup means quitting the game, restoring it and using Back up now.
* revisit_after: T71 is done, or the user loses an auto backup they wanted to keep.
* notes: Promoted to M24 (T75).

### D15 — Auto backups for games the window does not show
* status: deferred
* reason: The window watches only the game it shows, so switching games while one runs, or just after it quits, drops that game's pending auto backup; watching every installed game would need running and settle state per game.
* revisit_after: The user loses a page after switching games in the window, or the next version is planned.
* notes: Found in T72; see docs/evidence/T72-review-m24.md. The README tells users to switch only after the last auto backup shows in the list.

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* history: T52-T64, M19-M22, D03-D06 belong to v1.1; read with git show v1.1-archive:TODO.md
* carried: D03-D06
* T66 needs T65's config to make the edited backup, and T67 reviews both before M23 merges into `main`.
* Each milestone runs on its own branch from `main`, so T68 depends on T67.
* T70 comes after T69 because it skips files that match an existing backup with T69's comparison, and T71 checks T70 in a real game before T72.
* T75 needs only T70's auto backups, not T71's in-game check, because Keep changes only `backup.json`.
* T76 comes after T71, whose in-game check found that the last page before the game quits gets no auto backup.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
