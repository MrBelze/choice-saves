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
* plan_status: archived
* project_status: done
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: limit_fixes_then_new_builds_then_window_then_release
* updated_on: 2026-12-13
* source_docs: [README.md, docs/planning/stat-tool.md]
* notes: v1.1 closes three guard gaps in the stats tool, reads NW.js and single-file HTML builds, shows the stats report in the window, and ends with a GitHub release.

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
### M19 — Guard fixes in the stats tool
* outcome: Suggested mins follow the three guard cases that docs/planning/stat-tool.md lists as known gaps, and the four game configs are rechecked against them.
* task_ids: [T52, T53, T54, T55, T56]
* notes: Guard rules are in docs/planning/stat-tool.md (Best path through one scene, Known gaps).

### M20 — More game builds
* outcome: The stats tool reads games packaged as an NW.js `package.nw` or compiled to one HTML file, besides the builds it reads now.
* task_ids: [T57, T58, T59, T60]
* notes: The search order for scenes is in docs/planning/stat-tool.md (Finding scenes).

### M21 — Stats in the window
* outcome: The user can read the selected game's stats report in the app window without a terminal.
* task_ids: [T61, T62, T63]
* notes: none

### M22 — Release v1.1
* outcome: People who download from GitHub get v1.1 and can read what changed since v1.0.
* task_ids: [T64]
* notes: none

## TASKS
### T52 — Two subtracts under one guard
* milestone: M19
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-12
* blocked_reason: none
* updated_on: 2026-12-12
* goal: Each subtract under a guard gets that guard's floor on its own, so two subtracts under one `*if x > 0` reach one step below the suggested min, and the editor refuses a value the game reaches.
* deliverable: Guard floors that count the earlier subtracts of the same stat under the same guard, in summed scenes and on the best path, with the Known gaps in docs/planning/stat-tool.md and README.md updated.
* done_when: A synthetic scene with two `*set x -1` under one `*if x > 0` suggests a min of -1, not 0.
* verify: `python3 -m pytest -q tests/test_choicescript.py tests/test_flow.py tests/test_statlimits.py`
* notes: No guard floor in the four configured games changed. A change of the stat after the guard that is not a literal add removes that guard's floor, and a `*gosub` or backward `*goto` in the block is not followed (D03).

### T53 — Guards from earlier branches of an if
* milestone: M19
* recommended_model: Claude Code / Opus
* depends_on: [T52]
* status: done
* completed_on: 2026-12-12
* blocked_reason: none
* updated_on: 2026-12-12
* goal: A decrease in the `*else` of `*if x <= 0`, or in an `*elseif` after it, counts as unguarded, so its scene's min subtracts every decrease of that stat.
* deliverable: Guard floors taken from the negated conditions of the earlier `*if` and `*elseif` lines in the same chain, with the Known gaps in docs/planning/stat-tool.md and README.md updated.
* done_when: A synthetic `*set x -1` in the `*else` of `*if x <= 0` gets a floor of 0 and no `unguarded` mark.
* verify: `python3 -m pytest -q tests/test_choicescript.py tests/test_statlimits.py`
* notes: No guard floor in the four configured games changed. `not(…)` conditions are still not read.

### T54 — Guards inside gosub subroutines
* milestone: M19
* recommended_model: Claude Code / Opus
* depends_on: [T52]
* status: done
* completed_on: 2026-12-12
* blocked_reason: none
* updated_on: 2026-12-12
* goal: The best path through a scene leaves out guards inside `*gosub` subroutines, so a guarded decrease there can take the suggested min below its floor.
* deliverable: A best path that applies the guard floors of decreases inside a `*gosub` subroutine from the stat's value at the call, with the Known gaps in docs/planning/stat-tool.md and README.md updated.
* done_when: A synthetic scene that starts x at 1 and calls a subroutine holding `*if x > 0` and `*set x -1` twice suggests a min of 0, not -1.
* verify: `python3 -m pytest -q tests/test_flow.py tests/test_statlimits.py`
* notes: None of the four configured games subtracts inside a `*gosub` subroutine, so their limits are unchanged. Guards in a subroutine called from inside a loop are still left out.

### T55 — Recheck configs against the guard fixes
* milestone: M19
* recommended_model: Claude Code / Opus
* depends_on: [T52, T53, T54]
* status: done
* completed_on: 2026-12-12
* blocked_reason: none
* updated_on: 2026-12-12
* goal: T52-T54 can change the suggested limits of the four configured games, and a config min above a new suggestion makes the editor refuse values the game reaches.
* deliverable: docs/evidence/T55-guard-limits.md with a verdict for every config limit that now differs from the suggestion, and games/*.json updated where the tool is right.
* done_when: Every difference between games/*.json and the suggestions for the four games has a verdict backed by scene lines.
* verify: The `./choice-saves stats <id>` config check for bloodmoney, wayhaven1, wayhaven2 and wayhaven3 lists only differences that the evidence file gives a verdict for.
* notes: No suggested limit changed, so games/*.json are unchanged; every save value above a cap comes from an edit, Book Three sin from a hand edit. See docs/evidence/T55-guard-limits.md.

### T56 — Review M19 changes
* milestone: M19
* recommended_model: Claude Code / Opus
* depends_on: [T52, T53, T54, T55]
* status: done
* completed_on: 2026-12-12
* blocked_reason: none
* updated_on: 2026-12-12
* goal: M19's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M19 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M19 branch or recorded as a deferred item.
* verify: `docs/evidence/T56-review-m19.md` gives each finding with its fix commit or its D## ID.
* notes: /simplify led to a shared block structure for the parser and flow.py, /code-review to three tests, and /security-review found nothing; D04 records the deeper guard redesign. See docs/evidence/T56-review-m19.md.

### T57 — Read NW.js package.nw builds
* milestone: M20
* recommended_model: OpenAI Codex / high effort
* depends_on: [T56]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The stats tool cannot read a game packaged with NW.js, whose scenes sit in a `package.nw` zip archive, so it reports that no scenes were found.
* deliverable: Scene reading from a `package.nw` zip or folder in the install folder, without writing to it, with README.md and docs/planning/stat-tool.md listing it among the builds the tool reads.
* done_when: Tests read the same scenes from a hand-made `package.nw` zip as from the plain test scenes folder, and the zip is unchanged afterwards.
* verify: `python3 -m pytest -q tests/test_gamefiles.py`
* notes: The app uses only the standard library, so the zip is read with `zipfile`.

### T58 — Read single-file compiled HTML builds
* milestone: M20
* recommended_model: OpenAI Codex / high effort
* depends_on: [T57]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The stats tool cannot read a game compiled to one HTML file, where every scene sits in an `allScenes` object, so it reports that no scenes were found.
* deliverable: Scene reading from the `allScenes` object of an HTML file in the install folder, with README.md and docs/planning/stat-tool.md listing it among the builds the tool reads.
* done_when: Tests read the same scenes from a hand-made compiled HTML file as from the plain test scenes folder.
* verify: `python3 -m pytest -q tests/test_gamefiles.py`
* notes: none

### T59 — Real-build check of the new readers
* milestone: M20
* recommended_model: Claude Code / Opus with the user
* depends_on: [T57, T58]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The new readers are tested only on hand-made files, and real NW.js and compiled HTML builds may lay out their files differently.
* deliverable: docs/evidence/T59-real-builds.md with the scenes read from one real build of each kind and the reader fixes those builds needed.
* done_when: For one real build of each kind, the stats tool lists every scene that the build holds.
* verify: Hash and mtime snapshots of each build's folder are identical before and after the runs.
* notes: Only the HTML half ran: a build compiled by ChoiceScript's own compiler read in full with no fixes; no real NW.js build was available, so the user deferred that check as D05. See docs/evidence/T59-real-builds.md.

### T60 — Review M20 changes
* milestone: M20
* recommended_model: Claude Code / Opus
* depends_on: [T57, T58, T59]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: M20's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M20 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M20 branch or recorded as a deferred item.
* verify: `docs/evidence/T60-review-m20.md` gives each finding with its fix commit or its D## ID.
* notes: /simplify turned load_scenes into one finder per build type and dropped the HTMLParser class, /code-review led to three small fixes, and /security-review found nothing. See docs/evidence/T60-review-m20.md.

### T61 — Stats report window
* milestone: M21
* recommended_model: OpenAI Codex / high effort
* depends_on: [T60]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The stats report is only available from a terminal, so someone who uses the app window cannot see a game's stats and suggested limits.
* deliverable: A "Stats…" button that opens a read-only, scrollable window with the selected game's report in a fixed-width font, and a README line about it.
* done_when: Clicking Stats… for the test game shows the same text that `choice-saves stats` prints for it.
* verify: `python3 -m pytest -q tests/test_gui.py -k stats`, then click Stats… for each installed game in `./choice-saves`.
* notes: The window and the command both use `statcli.build_report` and `statcli.format_report`, so their text stays the same.

### T62 — Build the report without freezing the window
* milestone: M21
* recommended_model: OpenAI Codex / high effort
* depends_on: [T61]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The Book Three report takes about 3 seconds to build, and building it on the window's thread freezes the window until it is done.
* deliverable: The report builds in the background with a status-line message, and errors such as no scenes found show in a message box.
* done_when: A test whose report build waits until the test releases it shows the main window handling events before the report appears.
* verify: `python3 -m pytest -q tests/test_gui.py -k stats`, then click Stats… for wayhaven3 and move the main window while the report builds.
* notes: Tk is not thread-safe, so only the main thread touches widgets.

### T63 — Review M21 changes
* milestone: M21
* recommended_model: Claude Code / Opus
* depends_on: [T61, T62]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: M21's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M21 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M21 branch or recorded as a deferred item.
* verify: `docs/evidence/T63-review-m21.md` gives each finding with its fix commit or its D## ID.
* notes: /simplify shared the report and its errors with the command, /code-review freed the button when a worker ends without a result, and /security-review found nothing; D06 records the command-line hints. See docs/evidence/T63-review-m21.md.

### T64 — Release v1.1
* milestone: M22
* recommended_model: Claude Code / Opus with the user
* depends_on: [T63]
* status: done
* completed_on: 2026-12-13
* blocked_reason: none
* updated_on: 2026-12-13
* goal: The v1.1 changes are only on `main`, so the GitHub release still offers v1.0.
* deliverable: An annotated `v1.1` tag on `main`, pushed to GitHub, and a GitHub release for it that lists the changes since v1.0.
* done_when: `gh release view v1.1` shows the release with its list of changes.
* verify: `git ls-remote origin refs/tags/v1.1` prints the same hash as `git rev-parse v1.1`.
* notes: Published on the owner's yes at https://github.com/MrBelze/choice-saves/releases/tag/v1.1; the tag is on `8b950c0`.

## DEFERRED_ITEMS
### D03 — Gosub and goto inside a guarded block
* status: deferred
* reason: A guard's floor counts the subtracts that can run after it in its block, but not those in a `*gosub` called there or repeated by a `*goto` back inside the block, so that floor can be higher than the game allows.
* revisit_after: A game's scenes have a `*gosub` or a backward `*goto` inside a block guarded on a stat that the block subtracts from.
* notes: None of the four configured games had one on 2026-12-12, and D04 would remove the gap. It is listed in docs/planning/stat-tool.md (Known gaps).

### D04 — Guards as clamps on the flow graph
* status: deferred
* reason: Guard floors come from the indentation tree, so a `*goto` loop inside a guarded block counts as bounded and an early exit such as `*if x <= 0` then `*finish` gives a later subtract no floor; clamping the stat on the condition's edges in flow.py handles both.
* revisit_after: A game's limits depend on a guard that the indentation rules miss, or D03 comes up.
* notes: Summed scenes read `SetOp.guard` without the flow graph, so the floors would be written back after parsing. Found in T56; see docs/evidence/T56-review-m19.md.

### D05 — Real NW.js build check
* status: deferred
* reason: No real NW.js ChoiceScript build was available for T59, so the `package.nw` reader is tested only on hand-made zips and folders.
* revisit_after: A ChoiceScript game packaged with NW.js is installed here, or someone reports one the stats tool cannot read.
* notes: The method is in docs/evidence/T59-real-builds.md (NW.js build).

### D06 — Command-line hints in the Stats window
* status: deferred
* reason: The Stats window shows the command's text, so lines such as "none given (--save-dir)" and "--all shows text and true/false" name options a window user cannot set.
* revisit_after: The window gets its own options, or a user asks what those hints mean.
* notes: Found in T63; the report text must stay the same as the command's (T61), so a fix needs a hint style for format_report.

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* M19 comes first because T52 fixes a min that is too high, which makes the editor refuse values the game reaches.
* T53 and T54 build on T52's floors, and T55 rechecks the configs once, after all three fixes.
* M20 and M21 do not use M19's code; M21 comes after M20 so the window shows reports for every build the tool reads.
* Each milestone runs on its own branch from `main`, so the first task of M20 and M21 depends on the previous milestone's review.
* T64 runs last, once M21 is merged into `main`.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
