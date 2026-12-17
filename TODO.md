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
* plan_version: v3
* plan_status: archived
* project_status: done
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: redesign_then_all_game_auto_backups_then_page_view_then_icon_then_release
* updated_on: 2026-12-17
* source_docs: [README.md, docs/planning/stat-tool.md]
* notes: v1.3 redesigns the window from three AI proposals, then gives every game auto backups, adds an opt-in view of a save's current page that follows the game and shows what each option changes, gives the app an icon, and ends with a GitHub release.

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

### M29 — New main window
* outcome: The main window shows every game in a sidebar, the selected backup in a panel with its label, and a log of the session's results, with the new Restore dialog and shortcuts.
* task_ids: [T89, T90, T91, T92, T93, T94, T95, T96]
* notes: Each task updates tests/test_gui.py and the README text for what it changes, as docs/planning/gui-redesign.md (Build order) says.

### M30 — Stats and Edit stats windows
* outcome: The Stats window can be searched and can read a backup, Edit stats shows up to 43 stats in columns, and the user has tried the new window beside a game.
* task_ids: [T97, T98, T99, T104, T100, T101]
* notes: Each task updates tests/test_gui.py and the README text for what it changes, as docs/planning/gui-redesign.md (Build order) says.

### M26 — Auto backups for every game
* outcome: Every installed game gets its auto backups while the window is open, whichever game the window shows.
* task_ids: [T81, T82, T83]
* notes: none

### M27 — Current page view
* outcome: The user can open, after a spoiler warning, a window that shows what each option on a save's page changes with the save's values, above the page's code.
* task_ids: [T105, T84, T85, T106, T102, T103, T86, T107, T111, T112, T113, T116, T114, T115, T87]
* notes: none

### M31 — App icon
* outcome: Every Choice Saves window shows the app's own icon in the taskbar and the window switcher.
* task_ids: [T108, T109, T110]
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
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The tasks that build the redesign cannot be written until the design is chosen.
* deliverable: A milestone in TODO.md that builds the chosen design, placed before M26 and ending in its review task.
* done_when: T81 depends on the review task of the milestone that builds the design, not on T80.
* verify: `next_task.py` names the new milestone's first task.
* notes: The design's ten build steps became two milestones, M29 and M30, each with its own review, and T100 adds a check with the user.

### T89 — Split the window code into modules
* milestone: M29
* recommended_model: OpenAI Codex / medium effort
* depends_on: [T80]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: `choicesaves/gui.py` holds the whole window in about 760 lines, and the redesign would grow it past 2,000.
* deliverable: The main window and the Edit stats dialog in separate modules, with the window unchanged.
* done_when: `tests/test_gui.py` passes with only its imports changed.
* verify: `python3 -m pytest -q tests/test_gui.py`, and `./choice-saves` opens the same window as before.
* notes: Later tasks add modules for dialogs, the text viewer and the Current page window (docs/planning/gui-redesign.md, Tkinter notes).

### T90 — Game sidebar and new layout
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T89]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The game drop-down shows one game at a time, and its running text covers only that game.
* deliverable: The `clam` theme, a 900 × 560 window, a games sidebar with each installed game's running state, and the toolbar and save folder rows above the backup list.
* done_when: In a GUI test with two fake games, the sidebar shows one running and one not, and clicking a game shows its backups.
* verify: `python3 -m pytest -q tests/test_gui.py -k sidebar`
* notes: Layout is in docs/planning/gui-redesign.md (Main window, Games sidebar). T81 adds each game's new-backup count and failure flag later.

### T91 — Selected backup panel
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T90]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: Rename and Back up now each need a dialog, the action buttons crowd one row, and long labels are cut off.
* deliverable: A panel under the backup list with the selected backup's Label field, info line, action buttons and hint line, and Back up now without its label dialog.
* done_when: In a GUI test, Back up now makes a backup at once, and a label typed into the Label field with Enter is saved to that backup.
* verify: `python3 -m pytest -q tests/test_gui.py -k "label or hint"`
* notes: Saving on focus-out must write to the backup the field showed (docs/planning/gui-redesign.md, Tkinter notes). C13 stays beside Restore… until T92.

### T92 — Restore and Delete dialogs
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T91]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The pre-restore check box sits in the main window apart from Restore, starts off at every launch, and the Yes/No message boxes cannot hold it.
* deliverable: The app's own Restore dialog with the pre-restore check box and its default from the design, and its own Delete dialog with Cancel focused.
* done_when: GUI tests show the box unticked when a kept backup holds the current saves and ticked when only an Auto backup or no backup does.
* verify: `python3 -m pytest -q tests/test_gui.py -k restore`
* notes: The cases are in docs/planning/gui-redesign.md (Restore and Delete dialogs). The README's Restore steps change with it.

### T93 — Activity log
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T92]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: Results and auto backup errors show only in a one-line status bar that the next message replaces, and Restored and Edited backup created each need a click.
* deliverable: A log pane in place of the status bar that keeps every result and error of the session, with Restored and Edited backup created as log lines.
* done_when: A GUI test with an auto backup that fails at three polls in a row finds one error line in the log, and one line when it works again.
* verify: `python3 -m pytest -q tests/test_gui.py -k log`
* notes: Which events stay message boxes is in docs/planning/gui-redesign.md (Activity log and feedback).

### T94 — Backup list display and filter
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T93]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The list shows raw chapter values such as `chaptereleven` and full dates for today, and has no quick way to find the Live backup or hide Auto backups.
* deliverable: Today and Yesterday dates, chapter numbers, grey Auto and bold Live rows, the All, Kept and Auto filter, Ctrl+L, and selection of the next row after Delete.
* done_when: Tests turn `11`, `chaptereleven`, `chapseven` and `chap_1` into 11, 11, 7 and 1, keep `prologue`, and show the Kept filter hiding every Auto backup.
* verify: `python3 -m pytest -q tests/test_gui.py -k "chapter or filter"`
* notes: Rules are in docs/planning/gui-redesign.md (Backup list).

### T95 — Shortcuts and right-click menu
* milestone: M29
* recommended_model: OpenAI Codex / high effort
* depends_on: [T94]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The main window has no keyboard shortcuts, double-click action or right-click menu.
* deliverable: The design's shortcuts, a right-click menu on backup rows that shows each shortcut, and Restore… on double-click or Enter.
* done_when: GUI tests show that the Delete key edits text in the Label field and opens the Delete dialog in the backup list.
* verify: `python3 -m pytest -q tests/test_gui.py -k "key or menu"`
* notes: The key table is in docs/planning/gui-redesign.md (Keyboard and mouse). The README gets a list of the shortcuts.

### T96 — Review M29 changes
* milestone: M29
* recommended_model: Claude Code / Opus
* depends_on: [T89, T90, T91, T92, T93, T94, T95]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: M29's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M29 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M29 branch or recorded as a deferred item.
* verify: `docs/evidence/T96-review-m29.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T97 — Text viewer with search
* milestone: M30
* recommended_model: OpenAI Codex / high effort
* depends_on: [T96]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The Stats window shows up to 1,792 lines with no search, and the main window waits for the report before opening it.
* deliverable: A read-only text viewer with find, match count and Jump to, used by the Stats window, which now opens at once and fills in when the report is built.
* done_when: In a GUI test, the Stats window opens before the report is built, and its find bar then counts every match of a word.
* verify: `python3 -m pytest -q tests/test_gui.py -k "stats or find"`
* notes: T86 builds the Current page window on the same viewer (docs/planning/gui-redesign.md, Stats window).

### T98 — Stats window options
* milestone: M30
* recommended_model: OpenAI Codex / high effort
* depends_on: [T97]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: The Stats window reads only the live saves and hides text and true/false stats, and its report names command options the window cannot set (D06).
* deliverable: Read from (live saves or any backup) and Show text and true/false (--all) in the Stats window, Stats for this backup… in the row menu, and D06 marked done.
* done_when: In a GUI test, picking a backup in Read from gives the report that `choice-saves stats` prints with `--save-dir` set to that backup's `remote/` folder.
* verify: `python3 -m pytest -q tests/test_gui.py -k stats`
* notes: Options are in docs/planning/gui-redesign.md (Stats window). A backup's files are in `Backup.files_dir`.

### T99 — Edit stats in columns
* milestone: M30
* recommended_model: OpenAI Codex / high effort
* depends_on: [T98]
* status: done
* completed_on: 2026-12-14
* blocked_reason: none
* updated_on: 2026-12-14
* goal: Edit stats lists up to 43 stats in one scrolling column that fills most of the screen height, and repeats a long note on each stat that differs in `statetemp`.
* deliverable: Edit stats with stats in columns by group, short `temp` and `was` notes, a change count with Reset, an inline Edit not saved error, and Ctrl+Enter to save.
* done_when: In a GUI test with a small height limit, Lords of Infinity's 43 stats fill several columns, and only a group taller than the limit is split.
* verify: `python3 -m pytest -q tests/test_gui.py -k edit`
* notes: Layout is in docs/planning/gui-redesign.md (Edit stats). Clamping and the mouse wheel work as today.

### T104 — Restore dialog starts unticked
* milestone: M30
* recommended_model: Claude Code / Opus
* depends_on: [T96]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: The Restore dialog ticks the pre-restore box unless a kept backup holds the current saves, but the user wants to choose a Pre-restore backup each time.
* deliverable: A Restore dialog whose pre-restore box always starts unticked, still with the line that says where the current saves are kept.
* done_when: In a GUI test, the Restore dialog's box is unticked when it opens, and a restore that leaves the box alone takes no Pre-restore backup.
* verify: `python3 -m pytest -q tests/test_gui.py -k restore`
* notes: Replaces T92's default; docs/planning/gui-redesign.md (Restore and Delete dialogs) records the decision.

### T100 — Try the new window with the user
* milestone: M30
* recommended_model: Claude Code / Opus with the user
* depends_on: [T97, T98, T99]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: The design was chosen from wireframes, so it is unknown whether the new window works at its real size beside a running game.
* deliverable: docs/evidence/T100-new-window-check.md with the result of W1 to W12 in the new window and each problem the user found.
* done_when: Every problem the user finds while playing beside the new window is fixed or has a D## ID in the evidence file.
* verify: The evidence file gives each of W1 to W12 with its result, and its screenshots use made-up saves, as the brief's do.
* notes: The user found no problems; the screenshots showed half-ticked Stats window check boxes, now fixed, and a hidden selected row, deferred as D19.

### T101 — Review M30 changes
* milestone: M30
* recommended_model: Claude Code / Opus
* depends_on: [T97, T98, T99, T104, T100]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: M30's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M30 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M30 branch or recorded as a deferred item.
* verify: `docs/evidence/T101-review-m30.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T81 — Watch every game for auto backups
* milestone: M26
* recommended_model: Claude Code / Opus
* depends_on: [T101]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: The window watches only the game it shows, so switching games while one runs, or just after it quits, drops that game's pending auto backup.
* deliverable: Auto backups for every configured game whose save folder exists, whichever game the window shows, each game's new-backup count and failure flag in the sidebar, and README text without the advice to wait before switching games.
* done_when: In a GUI test with two fake games, switching away from a running game still gives it its settled and quit auto backups.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_gui.py -k auto`, including a game that quits while the window shows the other.
* notes: From D15 at v1.2-archive; each game now keeps its running, settle and quit-backup state in a `GameWatch` in `choicesaves/gui.py` (docs/planning/gui-redesign.md Games sidebar). `App.refresh` is unchanged, so D18 still applies.

### T82 — In-game check: auto backups for another game
* milestone: M26
* recommended_model: Claude Code / Opus with the user
* depends_on: [T81]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: It is unknown whether a real game still gets one auto backup per page when the window shows another game.
* deliverable: docs/evidence/T82-auto-backups-other-game.md with the auto backups made while the user plays a few pages with the window showing another game, then quits.
* done_when: The last page played before the game quit has an auto backup.
* verify: The evidence file lists the auto backups made for each page played, as docs/evidence/T71-auto-backups.md does.
* notes: Steam Cloud stays off for the game, as in T66 and T71, so Steam does not replace the files.

### T83 — Review M26 changes
* milestone: M26
* recommended_model: Claude Code / Opus
* depends_on: [T81, T82]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: M26's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M26 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M26 branch or recorded as a deferred item.
* verify: `docs/evidence/T83-review-m26.md` gives each finding with its fix commit or its D## ID.
* notes: Steps are in structured-project-workflow-reference.md (Milestone review).

### T105 — Fix the flaky focus tests
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T83]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: GUI tests that wait for the window manager to focus a window fail in about 3% of `tests/test_gui.py` runs, so a failure in T102, T103 or the T87 review may not be the change's fault (D21).
* deliverable: A fix for the focus failures, in the tests or the app wherever the cause lies, and D21 marked done.
* done_when: `tests/test_gui.py` passes 100 runs in a row on the M27 branch.
* verify: `docs/evidence/T105-focus-tests.md` names the cause and gives the failure counts before and after the fix.
* notes: Another window taking the focus made Tk drop the tests' keys, so `tests/test_gui.py` now runs in Xephyr, a nested X server with no window manager. See docs/evidence/T105-focus-tests.md.

### T84 — Read a save's current page
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T83]
* status: done
* completed_on: 2026-12-15
* blocked_reason: none
* updated_on: 2026-12-15
* goal: The app cannot show the code of the page a save is on, so the user cannot see the stat checks behind the current choice.
* deliverable: A reader that gives a save's current page as the lines of its scene from `lineNum`, with the save's value of each variable those lines use, and tests on the test game.
* done_when: A test on a test-game save gets the lines of its `sceneName` scene from its `lineNum`, with the save's value of each variable they use.
* verify: `python3 -m pytest -q -k page`
* notes: `current_page.read_page` takes a payload from `savefile.read_data` and scenes from `gamefiles.load_scenes`; the test game's `state` now resumes at line 2 of `2-test`. A `statetemp` at a scene's end can point one line past it, which the reader reports as an error.

### T85 — In-game check: current page
* milestone: M27
* recommended_model: Claude Code / Opus with the user
* depends_on: [T84]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: It is unknown whether a save's `lineNum` points at the page the game reopens on, which the page window will rely on.
* deliverable: docs/evidence/T85-current-page-in-game.md comparing T84's page for a few saves of one installed game with the page the game shows after loading each.
* done_when: For every save checked, T84's reader returns the page the game reopens on.
* verify: The evidence file gives each save's scene and line and whether the game's page matched.
* notes: Four of five Lords of Infinity saves matched; a save whose line is a `*goto_scene` reopens on the next scene's page, which T106 handles. See docs/evidence/T85-current-page-in-game.md.

### T106 — Follow a page into the next scene
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T85]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: When a save's line jumps to another scene, as at a Lords of Infinity chapter checkpoint, the game shows that scene's page but T84's reader gives the rest of the old scene.
* deliverable: `current_page.read_page` follows a `*goto_scene`, `*redirect_scene` or `*finish` that runs before the page shows any text, and gives the page from the jump's target, with tests on the test game.
* done_when: A test on a test-game save whose line is a `*goto_scene` gets the target scene's lines from its start or label, with the save's values.
* verify: `python3 -m pytest -q -k page`
* notes: Of 161 backups, 7 of Lords of Infinity and 9 of Blood Money now follow a jump; see docs/evidence/T85-current-page-in-game.md (save 5 and Other backups). `*redirect_scene` is not followed, because the game runs it only from the stats screen and stops with an error elsewhere.

### T102 — One table for backup actions
* milestone: M27
* recommended_model: OpenAI Codex / medium effort
* depends_on: [T83, T105]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: Each backup action is wired separately as a panel button, a shortcut and a row menu item, so the Current page… action from T86 could show enabled in the menu while its button is disabled (D16).
* deliverable: Backup actions each defined once, with the panel button, shortcut and row menu item taking their caption, key and enabled state from that definition, no visible change, and D16 marked done.
* done_when: In a GUI test, each row menu item has its panel button's enabled state for an auto and a kept backup, with the game stopped and running.
* verify: `python3 -m pytest -q tests/test_gui.py -k "key or menu"`
* notes: See docs/evidence/T96-review-m29.md (/simplify findings 19 and 22). The table also replaces `BackupMenu`'s F2 label action and its call to the private `App._update_panel`.

### T103 — Dialog helper without a backup
* milestone: M27
* recommended_model: OpenAI Codex / medium effort
* depends_on: [T83, T105]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: `BackupDialog` needs a Backup and picks its focused button by the caption Delete, so the spoiler warning from T86 cannot share it with Restore and Delete (D17).
* deliverable: A confirmation dialog helper that takes its text, buttons and focused button from the caller and needs no Backup, used by Restore and Delete with no visible change, and D17 marked done.
* done_when: In a GUI test, the helper opens without a Backup, focuses the button the caller names and returns the button pressed.
* verify: `python3 -m pytest -q tests/test_gui.py -k dialog`, with the Restore and Delete dialog tests unchanged.
* notes: See docs/evidence/T96-review-m29.md (/simplify finding 21). docs/planning/gui-redesign.md (Tkinter notes) gives Restore, Delete and the spoiler warning one dialog helper.

### T86 — Current page window
* milestone: M27
* recommended_model: OpenAI Codex / high effort
* depends_on: [T85, T106, T102, T103]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The user has no way to read a save's current page, and that page can spoil choices the user has not made yet.
* deliverable: A window on T97's text viewer that shows the selected backup's current page and values after a spoiler warning, and a README section about it.
* done_when: In a GUI test, the page window opens only after the spoiler warning is accepted and then shows the test save's page.
* verify: `python3 -m pytest -q tests/test_gui.py -k page`
* notes: Current page… is a T102 action and the spoiler warning uses T103's helper. Layout, warning text and the opt-out until the app closes are in docs/planning/gui-redesign.md (Current page window).

### T107 — Current page window follows the game
* milestone: M27
* recommended_model: OpenAI Codex / high effort
* depends_on: [T86]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The Current page window reads its backup once, so after each choice in the game the user must open a new window to see the next page (D22).
* deliverable: A Current page window opened on a Live backup that shows each new page the game saves, without a new spoiler warning, one opened on an older backup that keeps its page, a README update, and D22 marked done.
* done_when: In a GUI test, a page window opened on the Live backup shows the new page after the fake game saves one, and a window opened on an older backup keeps its page.
* verify: `python3 -m pytest -q tests/test_gui.py -k page`, and in a real game the open window shows each of two pages played after it opened.
* notes: The window follows new and existing backups even when the sidebar shows another game. See docs/evidence/T107-page-following.md for the two games checked offline with temporary saves.

### T111 — Design the option effects view
* milestone: M27
* recommended_model: Claude Code / Opus with the user
* depends_on: [T107]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The Current page window shows only the page's code, but the user wants to see what each option changes, which the agreed design ruled out because the window never evaluates ChoiceScript.
* deliverable: docs/planning/option-effects.md with the rules for running a page with a save's values and following each option, what the window shows for values it cannot know, the new layout and warning text, and gui-redesign.md pointing to it.
* done_when: The user approves docs/planning/option-effects.md.
* verify: The doc's worked example for Lords of Infinity backup 2026-12-16_192227 agrees with chap_6b lines 194 to 575 as the game runs them with that save's values.
* notes: The user also chose to list options the game hides with their effects, to stop a walk at a value the app cannot know, and to follow a walk into the next scene. See docs/planning/option-effects.md (Decisions).

### T112 — Evaluate ChoiceScript expressions
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T111]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The app cannot work out a condition such as `reyes >= 45` with a save's values, so it cannot tell which lines of a page the game runs.
* deliverable: An evaluator that gives an expression's value from a save's temps and stats as the game's deploy/scene.js does, or says it cannot know it, with tests.
* done_when: Tests on each operator and function of the game's Scene.tokens give the game's value, and an expression that reads a value the save lacks gives unknown.
* verify: `python3 -m pytest -q -k expression`
* notes: `choicesaves/expression.py`; `^` and log() can differ from the game in the last digit, and timestamp() of a date read in the device's time zone gives unknown. See docs/evidence/T112-expression-values.md.

### T113 — Read what each option changes
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T112]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The app cannot tell which options a save's page offers or what each one changes before the next choice.
* deliverable: A reader that runs a save's page with its values to the page's choice and gives each option, whether the game shows it, and each value it changes before the next choice, with tests on the test game.
* done_when: A test on a test-game save gets each option of its page's choice, with whether the game shows it and each value it changes before the next choice.
* verify: `python3 -m pytest -q -k effects`, and for Lords of Infinity backup 2026-12-16_192227 only "How might I help?" changes values: `investigate` and `reyes_support` to true, `time_remain` from 4 to 3.
* notes: `choicesaves/option_effects.py`; it follows both versions of the games' `scene.js` and agrees with them on every backup (docs/evidence/T113-option-effects.md). docs/planning/option-effects.md gained the rules found while building it.

### T116 — Walk past checks that change nothing
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T113]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: An option walk stops at an `*if` on a value the app cannot know even when no branch changes anything, as at the achievement checks before each `*achieve` (D24).
* deliverable: Option walks that pass over an `*if` chain on an unknown value when no branch changes anything, the rule in docs/planning/option-effects.md, tests, and D24 marked done.
* done_when: The T113 comparison, rerun, finds no disagreement and no walk stops at an achievement check whose branches hold only `*achieve`.
* verify: `python3 -m pytest -q -k effects`, including a check with a `*set` in a branch that still stops the walk, and the rerun's counts in docs/evidence/T116-achievement-checks.md.
* notes: Only a branch with no `*elseif` or `*else` after it is passed over, which covers all 149 checks that hold only `*achieve`. The user approved the rule's wording on 2026-12-16; see docs/planning/option-effects.md (Checks that change nothing) and docs/evidence/T116-achievement-checks.md.

### T114 — Show option effects in the Current page window
* milestone: M27
* recommended_model: OpenAI Codex / high effort
* depends_on: [T113]
* status: done
* completed_on: 2026-12-16
* blocked_reason: none
* updated_on: 2026-12-16
* goal: The Current page window shows only code, so the user cannot see what each option on the page does.
* deliverable: A Current page window that lists the page's options with what each one changes, above the code, for each page it shows or follows, and a README update.
* done_when: In a GUI test, the page window on the test save lists each option of its choice with the changes T113's reader gives.
* verify: `python3 -m pytest -q tests/test_gui.py -k page`
* notes: The layout and the spoiler warning's new text are in docs/planning/option-effects.md.

### T115 — In-game check: option effects
* milestone: M27
* recommended_model: Claude Code / Opus with the user
* depends_on: [T114, T116]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: It is unknown whether the changes the window shows for an option are the ones the game makes when the user picks it.
* deliverable: docs/evidence/T115-option-effects-in-game.md comparing, for a few choices in one installed game, the window's changes for the option picked with the values the game saves at the next choice.
* done_when: For every option checked, the values saved at the next choice match the changes the window showed.
* verify: The evidence file gives each choice's scene and line, the option picked, the changes the window showed and the values the game saved.
* notes: All 11 options picked in Lords of Infinity matched. The options were read from the saves, and a read-only watcher kept every save because play outran the 10 auto backups; see docs/evidence/T115-option-effects-in-game.md.

### T87 — Review M27 changes
* milestone: M27
* recommended_model: Claude Code / Opus
* depends_on: [T105, T84, T85, T106, T102, T103, T86, T107, T111, T112, T113, T116, T114, T115]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: M27's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M27 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M27 branch or recorded as a deferred item.
* verify: `docs/evidence/T87-review-m27.md` gives each finding with its fix commit or its D## ID.
* notes: The fixes are 1fe2505 and 2052a09, and D25 defers one finding; see docs/evidence/T87-review-m27.md.

### T108 — Make the app icon
* milestone: M31
* recommended_model: ChatGPT with the user
* depends_on: [T87]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: Choice Saves has no icon image to give its windows.
* deliverable: Square PNG icons with a transparent background at 256, 64 and 32 pixels in choicesaves/icons/, all scaled from one image the user makes in ChatGPT.
* done_when: The user approves the icon as it looks at 32 × 32 pixels.
* verify: `file choicesaves/icons/*.png` reports each file as square and RGBA.
* notes: The user approved the teal book with a gold bookmark at 32 × 32 pixels on 2026-12-17.

### T109 — Show the icon on every window
* milestone: M31
* recommended_model: OpenAI Codex / medium effort
* depends_on: [T108]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: Choice Saves windows have no icon of their own in the taskbar and the window switcher (D23).
* deliverable: T108's icon on the main window and every window and dialog it opens, a start that still works without the icon files, and D23 marked done.
* done_when: In a GUI test, the app passes its icons to `iconphoto` as the default for all windows, and it still starts when the icon files are missing.
* verify: `python3 -m pytest -q tests/test_gui.py -k icon`, and the user sees the icon for the main, Stats and Current page windows in the taskbar and Alt+Tab.
* notes: The user confirmed the icon was visible on 2026-12-17 after we added it beside Games and installed the local GNOME launcher described in README.md.

### T110 — Review M31 changes
* milestone: M31
* recommended_model: Claude Code / Opus
* depends_on: [T108, T109]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: M31's changes have not been checked for duplicated code, bugs or security problems before they reach `main`.
* deliverable: Fixes on the M31 branch for what `/simplify`, `/code-review` and `/security-review` find, and an evidence file that lists every finding.
* done_when: Every finding is fixed on the M31 branch or recorded as a deferred item.
* verify: `docs/evidence/T110-review-m31.md` gives each finding with its fix commit or its D## ID.
* notes: The fixes are 88ff71e and 729ea04. Three /simplify findings were skipped with a reason and none was deferred; see docs/evidence/T110-review-m31.md.

### T88 — Release v1.3
* milestone: M28
* recommended_model: Claude Code / Opus with the user
* depends_on: [T110]
* status: done
* completed_on: 2026-12-17
* blocked_reason: none
* updated_on: 2026-12-17
* goal: The v1.3 changes are only on `main`, so the GitHub release still offers an older version.
* deliverable: An annotated `v1.3` tag on `main`, pushed to GitHub, and a GitHub release for it that lists the changes since the last release.
* done_when: `gh release view v1.3` shows the release with its list of changes.
* verify: `git ls-remote origin refs/tags/v1.3` prints the same hash as `git rev-parse v1.3`.
* notes: Published on the owner's yes at https://github.com/MrBelze/choice-saves/releases/tag/v1.3; the tag is on `23bda64`. v1.2 had no release, so the list covers v1.2's changes too.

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
* status: done
* reason: The Stats window shows the command's text, so lines such as "none given (--save-dir)" and "--all shows text and true/false" name options a window user cannot set.
* revisit_after: The window gets its own options, or a user asks what those hints mean.
* notes: carried from v1.2; earlier notes at v1.2-archive. T98 settles it: the Stats window's options name `--save-dir` and `--all` (docs/planning/gui-redesign.md, Stats window).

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

### D16 — One table for backup actions
* status: done
* reason: Each backup action is wired separately as a panel button, a shortcut and a row menu item, and the menu copies only Restore's and Keep's enabled state, by button caption, so a new action can show enabled in the menu when it is not.
* revisit_after: T86 adds Current page… as a button, Ctrl+P and a row menu item.
* notes: Fixed by T102. Found by the T96 review; see docs/evidence/T96-review-m29.md (/simplify finding 19).

### D17 — Dialog helper without a backup
* status: done
* reason: `BackupDialog` needs a Backup and picks its focused button by the caption Delete, so the spoiler warning cannot use it, although docs/planning/gui-redesign.md (Tkinter notes) gives Restore, Delete and the spoiler warning one dialog helper.
* revisit_after: T86 builds the spoiler warning.
* notes: Fixed by T103. Found by the T96 review; see docs/evidence/T96-review-m29.md (/simplify finding 21).

### D18 — Stale list while a label draft's backup is unreadable
* status: deferred
* reason: When a scan reads some backups but not the one whose label the user is still typing, `App.refresh` keeps the old list to save the draft, so new auto backups, counts and Live marks wait until the draft is saved or undone.
* revisit_after: A user reports a list that stopped updating, or T81 changes how the window refreshes.
* notes: Found by the T96 review; see docs/evidence/T96-review-m29.md (/code-review finding 5).

### D19 — Selected row hidden at the list's bottom
* status: deferred
* reason: Tk's `Treeview.see` scrolls a row from below the view only until it is the partly shown last row, so Ctrl+L or the selection after Delete can leave the selected backup mostly hidden.
* revisit_after: The user finds a selected backup hidden at the bottom of the list, or T81 changes how the list selects rows.
* notes: Found while taking T100's screenshots; see docs/evidence/T100-new-window-check.md. One fix is to scroll one more row when `bbox` shows the row cut off.

### D20 — Stats rebuilds the whole game for each option
* status: deferred
* reason: Each change of Read from or `--all` parses the game's scenes again, up to 2.75 s for Wayhaven Book Three, and a build that a newer one replaces keeps running and slows it.
* revisit_after: The user finds the Stats window slow to switch options.
* notes: Found by the T101 review; see docs/evidence/T101-review-m30.md (/simplify findings 14 and 15). One fix splits `statcli.build_report` so a window keeps the parsed game until F5 and only reads the saves and formats again.

### D21 — Focus tests fail now and then
* status: done
* reason: `tests/test_gui.py` failed in 3 of 49 runs on the M26 branch, each time in a test that needs the window manager to focus a window, and passed in 50 of 50 runs on `main`.
* revisit_after: A focus test fails again on `main` or in the next milestone review's test runs.
* notes: Fixed by T105; see docs/evidence/T105-focus-tests.md. Found by the T83 review; see docs/evidence/T83-review-m26.md (Test runs).

### D22 — Current page window follows the game
* status: done
* reason: The Current page window reads its backup once when it opens, so after a choice in the game it keeps showing the old page until the user opens a new window on a newer backup.
* revisit_after: The user plays with the Current page window open.
* notes: Fixed by T107. The user asked for it on 2026-12-16.

### D23 — App icon
* status: done
* reason: Choice Saves sets no window icon, so its windows have no icon of their own in the taskbar and the window switcher.
* revisit_after: T88 prepares the v1.3 release.
* notes: Fixed by T108 and T109. The user asked for it on 2026-12-16.

### D24 — Follow walks past achievement checks
* status: done
* reason: Lords of Infinity and Blood Money check `choice_achieved_<name>` before most `*achieve` lines, and an option walk stops there because the app cannot know the player's achievements, though most checks only decide whether to award one.
* revisit_after: T115 shows how often the Current page window stops at an achievement check in play.
* notes: Fixed by T116; see docs/evidence/T116-achievement-checks.md. 10 walks on the 161 backups of the installed games stopped there on 2026-12-16 (docs/evidence/T113-option-effects.md).

### D25 — Page reader and walk disagree on the page's scene
* status: deferred
* reason: `read_page` follows a save's line into another scene only past quiet lines, while the walk runs every line, so after a `*goto` before a `*goto_scene` the code shows the old scene and the options the new one.
* revisit_after: A user finds option rows that do not move the code, or the page reader's jump rules change again.
* notes: Found by the T87 review; none of the 161 real backups is affected. See docs/evidence/T87-review-m27.md (/simplify finding 18).

## ORDERING_NOTES
* history: T01-T51, M01-M18, D01-D02 belong to v1.0; read with git show v1.0-archive:TODO.md
* history: T52-T64, M19-M22, D03-D06 belong to v1.1; read with git show v1.1-archive:TODO.md
* history: T65-T76, M23-M24, D07-D15 belong to v1.2; read with git show v1.2-archive:TODO.md
* carried: D03-D07, D12
* M25 chose the design before any code changes; M29 builds the main window and M30 the Stats and Edit stats windows, both before M26.
* M26 and M27 come after M30 so their window changes build on the redesign: T81 fills in the sidebar's per-game news, and T86 uses T97's text viewer.
* Each milestone runs on its own branch from `main`, so each milestone's first task depends on the previous milestone's review; M25 has none, so T89 depends on T80.
* T85 checks T84's reader in a real game, and T106 fixes the scene jumps it found, before T86 builds the window on it.
* T105 steadies the focus tests first, because T102 and T103 change the code those tests cover.
* T102 and T103 reshape the backup actions and dialogs before T86 adds Current page… and the spoiler warning; they need only T83 and T105, so they can run while T85 waits for the user.
* T107 comes before T87 so the M27 review covers the window's following too.
* T111 to T115 also come before T87: T111 settles the rules with the user before T112 and T113 build on them, and T115 checks the finished window in a real game.
* T116 needs only T113, so it can run alongside T114; T115 waits for it so the in-game check also covers walks past achievement checks.
* M31 gives the app its icon on its own branch after M27 and before the release; the user can make T108's image in ChatGPT earlier and save it once M31 starts.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
