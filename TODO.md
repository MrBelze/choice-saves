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
* ordering_strategy: config_then_in_game_check_then_review
* updated_on: 2026-12-13
* source_docs: [README.md, docs/planning/stat-tool.md]
* notes: v1.2 adds Lords of Infinity to the supported games.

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
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-13
* goal: It is unknown whether Lords of Infinity loads restored saves and shows edited stats the way Blood Money and Wayhaven do.
* deliverable: An edited backup with one attribute, one relation, one squadron stat and wealth changed, restored, and the user's report from the stats screen.
* done_when: The stats screen shows all four edited values.
* verify: Read state and statetemp after the game quits and compare their hashes with the restored backup.
* notes: The stats screen is empty until character creation ends, so the user plays past it first, with Steam Cloud off for app 2169120.

### T67 — Review M23 changes
* milestone: M23
* recommended_model: Claude Code / Opus
* depends_on: [T65, T66]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-13
* goal: M23's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M23 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M23 branch or recorded as a deferred item.
* verify: `docs/evidence/T67-review-m23.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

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

### D07 — Jump back to startup sums every scene
* status: deferred
* reason: A `*goto_scene startup` from a later scene, such as the "Return to the starting menu" option in Lords of Infinity's `premade`, counts as a loop, so the stats tool sums every scene and its counter limits come out far too high.
* revisit_after: The stats tool is next worked on, or a new config needs counter limits from a game with such a jump.
* notes: Found while planning T65; percent stats still come out 0 to 100.

### D08 — Automatic backups while the game runs
* status: deferred
* reason: A choice made by mistake can only be undone from the last manual backup; an `auto` backup kind taken while the game runs, keeping only the newest N, would allow undoing recent pages, but v1.2 only adds Lords of Infinity.
* revisit_after: The next version is planned, or the user loses progress to a choice they wanted to undo.
* notes: Seen in https://github.com/yasirkula/UnityChoiceOfGamesSaveManager, which copies the save each time `state` changes. A copy must wait until `state` and `statetemp` stop changing and skip files that match an existing backup, for example right after a restore.

### D09 — Mark the backup that matches the live save
* status: deferred
* reason: The backup list does not show which backup the live save matches or whether the user has played on since the last backup; comparing the live files with the SHA-256 hashes in each `backup.json` would show both.
* revisit_after: The next version is planned, or D08 is taken up, since automatic backups make the list longer.
* notes: The Unity save manager in D08 marks the matching save by file time, which a copy or restore can change; hashes do not.

### D10 — Rename a backup's label
* status: deferred
* reason: A label can only be set when the backup is made, so a wrong or missing label stays; renaming would rewrite only that backup's `backup.json`.
* revisit_after: The next version is planned, or the user wants to relabel a backup.
* notes: Seen in https://github.com/cxcp/choicescript-save-manager, which renames saves in its manager.

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* history: T52-T64, M19-M22, D03-D06 belong to v1.1; read with git show v1.1-archive:TODO.md
* carried: D03-D06
* T66 needs T65's config to make the edited backup, and T67 reviews both before M23 merges into `main`.
* M23 runs on its own branch from `main`.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
