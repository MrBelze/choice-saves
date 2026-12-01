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
  - recommended_model names a tool with a model family or Codex effort, never a model version. A first serious test review (Phase 6a) says in done_when that the reviewer is not the model that implemented the code.
  - Detail that does not fit (test inputs, design reasoning, rejected alternatives, exact formats) goes in a planning subdoc, ADR or evidence file, and notes links to it.
  - notes holds at most two sentences of context no field carries, plus links. Rewrite it instead of appending dated updates; git keeps the old text. The tool or model that did the work belongs in the evidence file.
  - PLAN_METADATA notes is one sentence about the plan, not an execution log.
  - No filler such as "as needed", "where appropriate" or "ensure that".
-->

## PLAN_METADATA
* workflow_version: 2
* plan_version: v5
* plan_status: active
* project_status: done
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: dependency_first_with_in_game_checks_before_editor
* updated_on: 2026-12-01
* source_docs: [README.md]
* notes: Blood Money first, then more games, each as one config file.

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
### M01 — Backup and restore
* outcome: The user can back up, list, delete and restore Blood Money saves from a desktop window.
* task_ids: [T01, T02, T03, T04, T05, T06, T07]
* notes: none

### M02 — In-game checks before the editor
* outcome: It is known that a restore reaches the game with Steam running and which save file the game loads.
* task_ids: [T08, T09]
* notes: none

### M03 — Stat editor
* outcome: The user can change the 19 configured stats in a backup and see the change in the game.
* task_ids: [T10, T11, T12]
* notes: none

### M04 — Documentation
* outcome: A new reader can start the app, add a game and understand the safety rules from the README.
* task_ids: [T13]
* notes: none

### M05 — Changes after first use
* outcome: Restores no longer fill the backup list, and the user can hand-edit the main save from the app.
* task_ids: [T14, T15]
* notes: none

### M06 — Wayhaven Chronicles
* outcome: The user can back up, restore and edit Wayhaven Chronicles: Book One saves from the same window.
* task_ids: [T16, T17, T18, T19]
* notes: none

### M07 — Wayhaven Chronicles: Book Two
* outcome: The user can back up, restore and edit Wayhaven Chronicles: Book Two saves, with the editor's stats shown in named groups.
* task_ids: [T20]
* notes: none

### M08 — Wayhaven Chronicles: Book Three
* outcome: The user can back up, restore and edit Wayhaven Chronicles: Book Three saves.
* task_ids: [T21]
* notes: none

## TASKS
### T01 — Project setup
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The empty folder needs version control, ignore rules and a task tracker before any code is written.
* deliverable: A git repo with .gitignore, pyproject.toml (pytest and ruff settings), a README stub and this TODO.md.
* done_when: The first commit exists and `git status` is clean.
* verify: `git check-ignore reference/x` prints the path.
* notes: none

### T02 — Game config loader
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T01]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: Game-specific paths, file names and stats must live in one config file per game, not in code.
* deliverable: games/bloodmoney.json and cogsaves/config.py, which loads and validates games/*.json.
* done_when: Loading games/ returns a valid Blood Money config and bad configs raise clear errors.
* verify: `python3 -m pytest -q tests/test_config.py`
* notes: none

### T03 — Save file format
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T02]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The tool must read and rewrite save files without changing anything except the stats it sets.
* deliverable: cogsaves/savefile.py with key-line split, exact JSON roundtrip guard and type-preserving stat set, plus synthetic fixtures.
* done_when: Tests show byte-exact roundtrip of fixtures and type-preserving stat changes.
* verify: `python3 -m pytest -q tests/test_savefile.py`, plus a one-off roundtrip of the gitignored reference copy of real saves.
* notes: none

### T04 — Backups
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T03]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user needs verified copies of the save folder that can be listed, labelled and deleted.
* deliverable: cogsaves/fsutil.py (atomic writes, hashes) and cogsaves/backups.py (create, list, verify, delete).
* done_when: Tests show backups are byte-identical copies with metadata and the source folder is untouched.
* verify: `python3 -m pytest -q tests/test_backups.py`
* notes: none

### T05 — Game-running detection
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T02]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: Restore must be blocked while the game runs, without false matches on unrelated command lines.
* deliverable: cogsaves/gamecheck.py, which matches processes by the executable's device and inode.
* done_when: Tests with a fake /proc detect the game exe and ignore processes that only mention it in their command line.
* verify: `python3 -m pytest -q tests/test_gamecheck.py`, plus one live call with the game closed returning not running.
* notes: none

### T06 — Restore
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T04, T05]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user needs to put a backup back into the real save folder safely.
* deliverable: cogsaves/restore.py, which takes a pre-restore backup and makes the save folder match the backup exactly.
* done_when: Tests show an exact match after restore, a pre-restore backup, a block while running and an untouched remotecache.vdf.
* verify: `python3 -m pytest -q tests/test_restore.py`
* notes: none

### T07 — GUI for backup, delete and restore
* milestone: M01
* recommended_model: Claude Code / Opus
* depends_on: [T06]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user wants to manage backups from a desktop window instead of the command line.
* deliverable: cogsaves/gui.py, cogsaves/__main__.py and the ./cog-saves launcher with backup list, back up, delete and restore.
* done_when: `./cog-saves` opens a window that lists backups and runs back up, delete and restore.
* verify: Smoke run under a temporary HOME with a fixture save folder, including a restore.
* notes: none

### T08 — In-game check: restore with Steam running
* milestone: M02
* recommended_model: Claude Code / Opus with the user
* depends_on: [T07]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: It is unknown whether the game loads a restored save and whether Steam leaves it alone.
* deliverable: Snapshots of the save folder and remotecache.vdf before and after a restore, with the user's in-game observations.
* done_when: The game shows the restored page and Steam has not reverted the restored files.
* verify: Compare snapshots in reference/ and check cloud_log.txt for download, upload or conflict lines.
* notes: Passed with Steam Cloud off; Steam marked the restored files as local changes and kept them. See docs/evidence/T08-restore-with-steam.md.

### T09 — In-game check: which save file the game loads
* milestone: M02
* recommended_model: Claude Code / Opus with the user
* depends_on: [T08]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The editor must show values from the file the game loads on start, state or statetemp.
* deliverable: A probe restore where state and statetemp hold different values for one stat, and the value the game shows.
* done_when: The stats screen value identifies the loaded file.
* verify: Read the save files after the game quits and compare them with the probe.
* notes: The game loads state and rewrites statetemp from it on launch, so the design is unchanged. See docs/evidence/T09-which-file-loads.md.

### T10 — Editor core
* milestone: M03
* recommended_model: Claude Code / Opus
* depends_on: [T09]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user wants to change configured stats without touching the original backup or other save files.
* deliverable: cogsaves/editor.py, which reads editable values from a backup and writes an edited copy as a new backup.
* done_when: Tests show only the changed stats differ, types are kept and the source backup is untouched.
* verify: `python3 -m pytest -q tests/test_editor.py`
* notes: none

### T11 — Editor GUI
* milestone: M03
* recommended_model: Claude Code / Opus
* depends_on: [T10]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user wants to edit stats from the app window.
* deliverable: An Edit stats dialog with one spinbox per configured stat and a label field.
* done_when: Saving the dialog creates an edited backup that appears in the list.
* verify: Smoke run under a temporary HOME with a fixture save folder.
* notes: none

### T12 — In-game check: edited stat shows in the game
* milestone: M03
* recommended_model: Claude Code / Opus with the user
* depends_on: [T11]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: It must be shown that an edited and restored stat reaches the game.
* deliverable: An edited backup with Forceful set to 77, restored, and the user's report from the stats screen.
* done_when: The stats screen shows the edited value.
* verify: Read the save files after the game quits.
* notes: Forceful 77 showed as 77 and Mystical 50 as 55 because the current page re-applies +10%. See docs/evidence/T12-edited-stat-in-game.md.

### T13 — README
* milestone: M04
* recommended_model: Claude Code / Opus
* depends_on: [T12]
* status: done
* completed_on: 2026-11-28
* blocked_reason: none
* updated_on: 2026-11-28
* goal: The user needs to know how to start the app, add a game and what the checks found.
* deliverable: README sections on starting the app, the config fields, safety rules and in-game check results.
* done_when: README covers start, config fields, safety and check results.
* verify: Follow the README start steps from a new terminal.
* notes: none

### T14 — Pre-restore backup opt-in
* milestone: M05
* recommended_model: Claude Code / Opus
* depends_on: [T13]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: Every restore adds a pre-restore backup, which fills the backup list although restores have not failed.
* deliverable: A "Back up current saves first" checkbox next to Restore, unticked at each start, that decides whether restore takes a pre-restore backup.
* done_when: A restore with the box unticked adds no backup, and one with it ticked adds a pre-restore backup.
* verify: `python3 -m pytest -q tests/test_restore.py tests/test_gui.py`
* notes: none

### T15 — Open save file button
* milestone: M05
* recommended_model: Claude Code / Opus
* depends_on: [T14]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: The user hand-edits save values that Edit stats does not cover and has to find the save file by hand.
* deliverable: An "Open save file" button that opens the main save in the real save folder with the default app.
* done_when: Clicking the button opens the main save file in the default app without the window waiting for it.
* verify: `python3 -m pytest -q tests/test_gui.py`, then click the button in `./cog-saves` and see GNOME Text Editor open the state file.
* notes: none

### T16 — Wayhaven config
* milestone: M06
* recommended_model: Claude Code / Opus
* depends_on: [T02, T10]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: The user wants to manage Wayhaven Chronicles: Book One saves, which the app does not know about.
* deliverable: games/wayhaven1.json with the save folder, executable and six editable stats, plus a config test and README mentions.
* done_when: The app lists Wayhaven, and Edit stats on a backup of the real saves shows the six stats with their current values.
* verify: `python3 -m pytest -q tests/test_config.py`, then a backup and Edit stats in `./cog-saves` for Wayhaven.
* notes: Limits come from the game's scenes: percent skills 0-100; T19 raised the mayor and captainr caps.

### T17 — In-game check: Wayhaven edited stats
* milestone: M06
* recommended_model: Claude Code / Opus with the user
* depends_on: [T16]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: It is unknown whether Wayhaven loads restored saves and shows edited stats the way Blood Money does.
* deliverable: An edited backup with People, Science, Mayor and Captainr changed, restored, and the user's report from the Professional stats screen.
* done_when: The Professional stats screen shows all four edited values.
* verify: Read state and statetemp after the game quits and compare their hashes with the restored backup.
* notes: All four matched and Steam kept the restored files. See docs/evidence/T17-wayhaven-edited-stat-in-game.md.

### T18 — Wayhaven relationship stats
* milestone: M06
* recommended_model: Claude Code / Opus
* depends_on: [T16]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: The user wants to edit Team Unity and the Flirt and Friend stats for the four Wayhaven leads, each shown under a name they chose.
* deliverable: An optional per-stat label in game configs, and nine labelled stats added to games/wayhaven1.json.
* done_when: Edit stats on a Wayhaven backup shows the nine new stats under the user's labels with their current values.
* verify: `python3 -m pytest -q tests/test_config.py`, then Edit stats on a Wayhaven backup in `./cog-saves`.
* notes: Limits come from Book One's scenes: teamunity is fairmath 0-100, and each counter's max is its number of +1 steps (every -1 is guarded by > 0).

### T19 — Wayhaven Mayor and Captainr caps
* milestone: M06
* recommended_model: Claude Code / Opus
* depends_on: [T16]
* status: done
* completed_on: 2026-11-29
* blocked_reason: none
* updated_on: 2026-11-29
* goal: The live Wayhaven save has Captainr 6, above its cap of 4, so the editor cannot set values the game itself reaches.
* deliverable: games/wayhaven1.json caps mayor at 4 and captainr at 8, the sum of their increases in Book One's scenes.
* done_when: Loading the Wayhaven config gives mayor 0-4 and captainr 0-8.
* verify: `python3 -m pytest -q tests/test_config.py`
* notes: Same rule as T18: mayor has four +1 steps and no -1; captainr adds +2, +2 and four +1, and every -1 is guarded by > 0.

### T20 — Wayhaven Book Two config with stat groups
* milestone: M07
* recommended_model: Claude Code / Opus
* depends_on: [T18]
* status: done
* completed_on: 2026-11-30
* blocked_reason: none
* updated_on: 2026-11-30
* goal: The user wants to manage Wayhaven Chronicles: Book Two saves and edit 21 stats shown in groups, sorted alphabetically.
* deliverable: An optional per-stat group in game configs with a heading per group in Edit stats, and games/wayhaven2.json with 21 grouped, labelled stats.
* done_when: Loading the Book Two config gives the 21 stats in sorted groups, and Edit stats shows one heading above each group.
* verify: `python3 -m pytest -q tests/test_config.py tests/test_gui.py`, then read the live Book Two state file against the config limits.
* notes: Limits are the Book One cap plus Book Two's chapter increases; captainr's min is -1 because Book Two guards its -1 steps with >= 0. Steam Cloud is on for Book Two, so restores there are untested.

### T21 — Wayhaven Book Three config
* milestone: M08
* recommended_model: Claude Code / Opus
* depends_on: [T20]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The user wants to manage Wayhaven Chronicles: Book Three saves and edit the same grouped stats as Book Two, without Team Player.
* deliverable: games/wayhaven3.json with 20 grouped, labelled stats whose limits fit Book Three's scenes, and the game list sorted by game id so the books stay in order.
* done_when: Loading the Book Three config gives the 20 stats in sorted groups, and the live Book Three save values are inside its limits.
* verify: `python3 -m pytest -q tests/test_config.py`, then read the live Book Three state and statetemp files against the config limits.
* notes: Limits are the Book Two cap plus Book Three's chapter increases; the only -1 steps are guarded with >= 1. Team Player is left out because it is one side of an opposed pair, and Steam Cloud is on, so restores are untested.

## DEFERRED_ITEMS

## ORDERING_NOTES
* Backup and restore come first because the in-game checks need a working restore.
* T08 and T09 run before the editor because their results can change the editor design.

## DOC_GAPS
* none
