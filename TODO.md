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
* ordering_strategy: redesign_then_all_game_auto_backups_then_page_view_then_release
* updated_on: 2026-12-14
* source_docs: [README.md, docs/planning/stat-tool.md]
* notes: v1.3 redesigns the window from three AI proposals, then gives every game auto backups, adds an opt-in view of a save's current page, and ends with a GitHub release.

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
### M25 — Redesign plan
* outcome: The app has one approved window design, chosen from proposals by Claude, ChatGPT and Gemini, and the tasks that build it.
* task_ids: [T77, T78, T79, T80]
* notes: Docs only, so M25 has no review task.

### M26 — Auto backups for every game
* outcome: Every installed game gets its auto backups while the window is open, whichever game the window shows.
* task_ids: [T81, T82, T83]
* notes: none

### M27 — Current page view
* outcome: The user can open, after a spoiler warning, a window that shows the code of the page a save is on with the save's values.
* task_ids: [T84, T85, T86, T87]
* notes: none

### M28 — Release v1.3
* outcome: People who download from GitHub get v1.3 and can read what changed since the last release.
* task_ids: [T88]
* notes: none

## TASKS
### T77 — Write the redesign brief
* milestone: M25
* recommended_model: Claude Code / Opus with the user
* depends_on: [none]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: Proposals from three models can only be compared if every model gets the same description of the app and the same questions.
* deliverable: docs/planning/gui-redesign-brief.md with screenshots of the current window and dialogs, the user's workflows from the README, v1.3's new features and the questions each proposal must answer.
* done_when: The user approves the brief as the text to give all three models.
* verify: Every button and dialog in choicesaves/gui.py appears in the brief's screenshots or workflow list.
* notes: From D13 at v1.2-archive. The new features are T81's watching of every game and T86's page window, and D06's Stats window options may go in too.

### T78 — Collect three design proposals
* milestone: M25
* recommended_model: Claude Code / Opus with the user
* depends_on: [T77]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: No redesign proposals exist yet, and one model alone gives fewer ideas than three.
* deliverable: Proposals from Claude, ChatGPT and Gemini, each answering the brief, saved unedited under docs/planning/gui-redesign/.
* done_when: All three proposals are saved in docs/planning/gui-redesign/.
* verify: Each proposal file names the model that wrote it and answers every question in the brief.
* notes: The user runs ChatGPT and Gemini. Claude's proposal comes from a fresh chat that sees only the brief, so this plan does not shape it.

### T79 — Choose the redesign
* milestone: M25
* recommended_model: Claude Code / Opus
* depends_on: [T78]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The three proposals overlap and conflict, so the code needs one agreed design to build.
* deliverable: docs/planning/gui-redesign.md comparing the proposals and giving the chosen or merged design, including what each current control becomes.
* done_when: The user approves the design in docs/planning/gui-redesign.md.
* verify: The design keeps every current action (back up, restore, edit stats, keep, rename, delete, stats report, open save file) or says why one goes.
* notes: none

### T80 — Plan the redesign tasks
* milestone: M25
* recommended_model: Claude Code / Opus
* depends_on: [T79]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The tasks that build the redesign cannot be written until the design is chosen.
* deliverable: A milestone in TODO.md that builds the chosen design, placed before M26 and ending in its review task.
* done_when: T81 depends on the review task of the milestone that builds the design, not on T80.
* verify: `next_task.py` names the new milestone's first task.
* notes: Rewrite T81 or T86 in the same commit if the design changes them.

### T81 — Watch every game for auto backups
* milestone: M26
* recommended_model: Claude Code / Opus
* depends_on: [T80]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The window watches only the game it shows, so switching games while one runs, or just after it quits, drops that game's pending auto backup.
* deliverable: Auto backups for every configured game whose save folder exists, whichever game the window shows, and README text without the advice to wait before switching games.
* done_when: In a GUI test with two fake games, switching away from a running game still gives it its settled and quit auto backups.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k auto`, including a game that quits while the window shows the other.
* notes: From D15 at v1.2-archive; see docs/evidence/T72-review-m24.md. Each game needs its own running, settle and quit-backup state, which the window now keeps for one game.

### T82 — In-game check: auto backups for another game
* milestone: M26
* recommended_model: Claude Code / Opus with the user
* depends_on: [T81]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: It is unknown whether a real game still gets one auto backup per page when the window shows another game.
* deliverable: docs/evidence/T82-auto-backups-other-game.md with the auto backups made while the user plays a few pages with the window showing another game, then quits.
* done_when: The last page played before the game quit has an auto backup.
* verify: The evidence file lists the auto backups made for each page played, as docs/evidence/T71-auto-backups.md does.
* notes: Steam Cloud stays off for the game, as in T66 and T71, so Steam does not replace the files.

### T83 — Review M26 changes
* milestone: M26
* recommended_model: Claude Code / Opus
* depends_on: [T81, T82]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: M26's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M26 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M26 branch or recorded as a deferred item.
* verify: `docs/evidence/T83-review-m26.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T84 — Read a save's current page
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T83]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The app cannot show the code of the page a save is on, so the user cannot see the stat checks behind the current choice.
* deliverable: A reader that gives a save's current page as the lines of its scene from `lineNum`, with the save's value of each variable those lines use, and tests on the test game.
* done_when: A test on a test-game save gets the lines of its `sceneName` scene from its `lineNum`, with the save's value of each variable they use.
* verify: `python3 -m pytest -q -k page`
* notes: From D11 at v1.2-archive; scenes load with `gamefiles.load_scenes`, as for the stats tool. Saves hold `sceneName` in `stats` and `lineNum` at the top level, but the test game's `state` points past the end of its 16-line `2-test` scene.

### T85 — In-game check: current page
* milestone: M27
* recommended_model: Claude Code / Opus with the user
* depends_on: [T84]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: It is unknown whether a save's `lineNum` points at the page the game reopens on, which the page window will rely on.
* deliverable: docs/evidence/T85-current-page-in-game.md comparing T84's page for a few saves of one installed game with the page the game shows after loading each.
* done_when: For every save checked, T84's reader returns the page the game reopens on.
* verify: The evidence file gives each save's scene and line and whether the game's page matched.
* notes: Steam Cloud stays off, as in T66, so each restored save is the one the game loads.

### T86 — Current page window
* milestone: M27
* recommended_model: OpenAI Codex / high effort
* depends_on: [T85]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The user has no way to read a save's current page, and that page can spoil choices the user has not made yet.
* deliverable: A window that shows the selected backup's current page and values after a spoiler warning, and a README section about it.
* done_when: In a GUI test, the page window opens only after the spoiler warning is accepted and then shows the test save's page.
* verify: `python3 -m pytest -q tests/test_gui.py -k page`
* notes: Where the window opens from follows docs/planning/gui-redesign.md.

### T87 — Review M27 changes
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T84, T85, T86]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: M27's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M27 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M27 branch or recorded as a deferred item.
* verify: `docs/evidence/T87-review-m27.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T88 — Release v1.3
* milestone: M28
* recommended_model: Claude Code / Opus with the user
* depends_on: [T87]
* status: pending
* completed_on: none
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The v1.3 changes are only on `main`, so the GitHub release still offers an older version.
* deliverable: An annotated `v1.3` tag on `main`, pushed to GitHub, and a GitHub release for it that lists the changes since the last release.
* done_when: `gh release view v1.3` shows the release with its list of changes.
* verify: `git ls-remote origin refs/tags/v1.3` prints the same hash as `git rev-parse v1.3`.
* notes: Publish only on the owner's yes, as for v1.1. v1.2 has no release, so the list covers v1.2's changes too unless v1.2 is released first.

## DEFERRED_ITEMS
### D03 — Gosub and goto inside a guarded block
* status: deferred
* reason: A guard's floor counts the subtracts that can run after it in its block, but not those in a `*gosub` called there or repeated by a `*goto` back inside the block, so that floor can be higher than the game allows.
* revisit_after: A game's scenes have a `*gosub` or a backward `*goto` inside a block guarded on a stat that the block subtracts from.
* notes: carried from v1.2; earlier notes at v1.2-archive. D04 would remove the gap, which docs/planning/stat-tool.md lists (Known gaps).

### D04 — Guards as clamps on the flow graph
* status: deferred
* reason: Guard floors come from the indentation tree, so a `*goto` loop inside a guarded block counts as bounded and an early exit such as `*if x <= 0` then `*finish` gives a later subtract no floor; clamping the stat on the condition's edges in flow.py handles both.
* revisit_after: A game's limits depend on a guard that the indentation rules miss, or D03 comes up.
* notes: carried from v1.2; earlier notes at v1.2-archive. See docs/evidence/T56-review-m19.md.

### D05 — Real NW.js build check
* status: deferred
* reason: No real NW.js ChoiceScript build was available for T59, so the `package.nw` reader is tested only on hand-made zips and folders.
* revisit_after: A ChoiceScript game packaged with NW.js is installed here, or someone reports one the stats tool cannot read.
* notes: carried from v1.2; earlier notes at v1.2-archive. The method is in docs/evidence/T59-real-builds.md (NW.js build).

### D06 — Command-line hints in the Stats window
* status: deferred
* reason: The Stats window shows the command's text, so lines such as "none given (--save-dir)" and "--all shows text and true/false" name options a window user cannot set.
* revisit_after: The window gets its own options, or a user asks what those hints mean.
* notes: carried from v1.2; earlier notes at v1.2-archive. The report text must stay the same as the command's, so a fix needs a hint style for format_report.

### D07 — Checkpoint scene jumps sum every scene
* status: deferred
* reason: Every Lords of Infinity chapter jumps back to the `savegame` checkpoint scene, which the walk counts as a loop, so the stats tool sums every scene and its counter limits come out far too high.
* revisit_after: The stats tool's limits are next worked on, or a new config needs counter limits from a game with a checkpoint scene.
* notes: carried from v1.2; earlier notes at v1.2-archive. Percent stats still come out 0 to 100, and docs/planning/stat-tool.md (Known gaps) explains why skipping jumps to `startup` would not help.

### D12 — Draft a whole config for a new game
* status: deferred
* reason: Adding a game means finding its name, save folder and file prefix by hand, and `--draft` prints only the `stats` list; the `*PSstate` file in each Steam `remote/` folder and its `choice_title` give all three.
* revisit_after: The user adds another game.
* notes: carried from v1.2; earlier notes at v1.2-archive. The five supported games' saves all hold `choice_title`, and https://github.com/yasirkula/UnityChoiceOfGamesSaveManager finds games this way at each start.

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* history: T52-T64, M19-M22, D03-D06 belong to v1.1; read with git show v1.1-archive:TODO.md
* history: T65-T76, M23-M24, D07-D15 belong to v1.2; read with git show v1.2-archive:TODO.md
* carried: D03-D07, D12
* M25 chooses the design before any code changes, and T80 adds the milestone that builds it between M25 and M26.
* M26 and M27 come after the redesign so their window changes follow docs/planning/gui-redesign.md; T81 depends on T80 only until T80 adds that milestone.
* Each milestone runs on its own branch from `main`, so each milestone's first task depends on the previous milestone's review.
* T85 checks T84's reader in a real game before T86 builds the window on it.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
