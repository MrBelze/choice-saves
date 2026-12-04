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
* plan_version: v15
* plan_status: active
* project_status: done
* planning_mode: single_session_plan
* optimized_for: llm_ingestion
* ordering_strategy: dependency_first_with_in_game_checks_before_editor
* updated_on: 2026-12-04
* source_docs: [README.md, docs/planning/stat-tool.md, docs/planning/rename.md]
* notes: Blood Money first, then more games, each as one config file, a read-only tool that finds a game's stats and limits, a rename to Choice Saves, reachable caps from the stats tool, caps for sequels that import a save, a game list limited to installed games that remembers the last pick, fixes from a whole-repo code review, a stats walk that follows the order the game can play scenes in, the Steam account number kept out of the repo, an MIT license, and a README for outside readers before the repo goes on GitHub.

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
* task_ids: [T21, T41]
* notes: none

### M09 — Stats tool
* outcome: The user can list any ChoiceScript game's stats with save values and suggested limits, draft a config stats list and check a config, without any file being written.
* task_ids: [T22, T23, T24, T25, T26, T27, T28, T29, T30, T31]
* notes: Rules, parsing details and known gaps are in docs/planning/stat-tool.md.

### M10 — Rename to Choice Saves
* outcome: The window, launcher, package, docs, backup folder and repo folder use the name Choice Saves, and existing backups are still listed.
* task_ids: [T32, T33, T34, T35, T36, T37]
* notes: Names, the backup folder rule and the repo folder steps are in docs/planning/rename.md.

### M11 — Reachable stat limits
* outcome: The stats tool suggests limits a single playthrough can reach, not the sum of every change in every scene.
* task_ids: [T38, T39]
* notes: none

### M12 — Limits for imported saves
* outcome: The stats command suggests limits for a sequel that allow a save imported from the earlier game.
* task_ids: [T40]
* notes: none

### M13 — Game list
* outcome: The window lists only the supported games installed on this PC and opens on the game picked last time.
* task_ids: [T42, T43]
* notes: none

### M14 — Code review fixes
* outcome: The bugs found by the 2026-12-04 whole-repo code review are fixed and covered by tests.
* task_ids: [T44]
* notes: none

### M15 — Scene order in the stats walk
* outcome: The stats tool starts each scene from the scenes that can lead into it, so a scene picked instead of another does not start from that one's changes.
* task_ids: [T45, T46]
* notes: The problem, examples and plan are in docs/planning/stat-tool.md (Scene order).

### M16 — Steam account number out of the repo
* outcome: No tracked file holds the owner's Steam account number; the app finds each user's account folder itself.
* task_ids: [T47, T48]
* notes: none

### M17 — License for a public repo
* outcome: The repo states the license others may use it under.
* task_ids: [T49]
* notes: none

### M18 — Repo on GitHub
* outcome: Someone who finds the repo on GitHub can install and run the app from its README.
* task_ids: [T50, T51]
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

### T22 — Read scenes from a game folder
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: ChoiceScript source sits in each game's install folder in different layouts, most often packed in an Electron app.asar.
* deliverable: cogsaves/asar.py and cogsaves/gamefiles.py, which return every scene's text for an install folder from app.asar, a plain scenes folder or .txt.json files, reading only.
* done_when: Tests read the same scenes from a hand-made asar with one unpacked file, a plain folder and .txt.json files, and every source folder is unchanged afterwards.
* verify: `python3 -m pytest -q tests/test_asar.py tests/test_gamefiles.py`, plus a one-off read of the four real installs that lists 17, 26, 28 and 36 scenes.
* notes: The asar layout is in docs/planning/stat-tool.md.

### T23 — Parse stats, sets and the stats screen
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T22]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: Finding a game's stats and how its scenes change them means reading scene files by hand.
* deliverable: cogsaves/choicescript.py, which lists declared stats with start values, the played scenes, each *set on a declared stat with its kind, guard and subroutine count, and the stats screen rows.
* done_when: Tests on synthetic scenes give the expected records for every *create, *scene_list, *set and *stat_chart rule in docs/planning/stat-tool.md.
* verify: `python3 -m pytest -q tests/test_choicescript.py`
* notes: The synthetic scenes are in tests/fixtures/testgame_scenes/, not tests/fixtures/testgame/scenes/, because test_restore.py reads every entry next to the save folder as a file.

### T24 — Best path through startup.txt
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T23]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: startup.txt holds alternative recap and premade paths or a whole chapter, so summing its increases overstates start values.
* deliverable: cogsaves/flow.py, which follows *goto, *gosub, *choice, *if and *finish through one scene and gives each stat's highest and lowest value along a single path.
* done_when: Tests show two alternative recap paths give the larger path's value, not their sum, and a loop that changes a stat falls back to the sum with a reason.
* verify: `python3 -m pytest -q tests/test_flow.py`
* notes: *gosub_scene continues the path instead of ending it as first planned, because it returns to the next line.

### T25 — Suggested limits
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T24]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The editor's min and max come from rules applied by hand: fairmath 0-100, counters start plus increases, guarded decrements.
* deliverable: cogsaves/statlimits.py, which gives each numeric stat a suggested min and max, the numbers behind them and the reasons a suggestion is uncertain.
* done_when: Tests on a synthetic game give the expected limits and reasons for fairmath, counter, guarded, unguarded, mixed, expression, subroutine and never-changed stats.
* verify: `python3 -m pytest -q tests/test_statlimits.py`
* notes: The planned range mark was dropped because *input_number and *rand with literal bounds are exact.

### T26 — Stats report command
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T25]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The user wants a game's stats, save values and suggested limits, for a configured game or for one with only an install folder and a save folder.
* deliverable: A `cog-saves stats` command that prints each declared numeric stat's start, state and statetemp values, stats screen label and bar, suggested limits and uncertainty marks.
* done_when: `cog-saves stats <game id>` and `cog-saves stats --game-dir <dir> --save-dir <dir>` print the report for the synthetic game, and its game, save and games folders are unchanged.
* verify: `python3 -m pytest -q tests/test_statcli.py`, then `./cog-saves stats bloodmoney` from another folder.
* notes: A CLI, not a GUI button: the report is read, copied and redirected, and it must work without a config. --stat also prints how each stat's limits were found.

### T27 — Draft a config stats list
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T26]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: Writing a new config's stats list means copying names, labels and limits by hand.
* deliverable: `cog-saves stats --draft`, which prints a "stats" JSON list for review with changed numeric stats, screen labels and suggested limits in stats screen order.
* done_when: The draft for the synthetic game passes the config loader's stat checks and lists the expected stats, labels and limits.
* verify: `python3 -m pytest -q tests/test_statcli.py -k draft`
* notes: Limits are rounded outward to whole numbers, and with --stat the draft holds exactly the named stats.

### T28 — Compare a config with the suggestions
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T26]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: Config limits can differ from what the game reaches, as with Wayhaven captainr in T19, and nothing reports it.
* deliverable: A config check section in the stats report listing undeclared configured stats, limits that differ from the suggestions, and save values outside the configured or suggested range.
* done_when: Tests with a synthetic config show each kind of finding, and a config that matches the suggestions reports none.
* verify: `python3 -m pytest -q tests/test_statcli.py -k config`
* notes: Save values outside the suggested limits are listed for every numeric stat, with or without a config, because T29 needs them.

### T29 — Real-game check of the stats tool
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T27, T28]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The suggestions have only been tested on synthetic games and must be checked against the four real games and their hand-made configs.
* deliverable: docs/evidence/T29-stats-tool-real-games.md, listing every difference between the tool's output and games/*.json for Blood Money and Wayhaven Books One to Three, each with a verdict.
* done_when: Every difference has a verdict, config right or tool right, backed by the scene lines that decide it.
* verify: Hash and mtime snapshots of the four save folders, the four install folders and games/ are identical before and after the runs.
* notes: Configs are not changed; one tool error was found (startup guards) and became T31. See docs/evidence/T29-stats-tool-real-games.md.

### T30 — README for the stats tool
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T29, T31]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The user needs to know how to run the stats command, its rules and where it can be wrong.
* deliverable: A README section on `cog-saves stats` (report, --draft, config check, use without a config), the limit rules, uncertainty marks and known gaps, plus project layout rows for the new modules.
* done_when: The README covers the command, rules, marks and gaps, and each example command runs as written.
* verify: Run each README example command from a new terminal.
* notes: none

### T31 — Guard floors in the startup best path
* milestone: M09
* recommended_model: Claude Code / Opus
* depends_on: [T29]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The best path through startup.txt ignores guards, so Book Two adamf gets a min of -1 although its only startup decrease is under *if (adamf > 0).
* deliverable: cogsaves/flow.py applies a decrease's guard floor on the path, so a guarded decrease in startup.txt cannot take the low value below its floor.
* done_when: `./cog-saves stats wayhaven2 --stat adamf` suggests a min of 0, and a test shows a guarded decrease in startup.txt stopping at its floor.
* verify: `python3 -m pytest -q tests/test_flow.py tests/test_statlimits.py`, then `./cog-saves stats wayhaven2 --stat adamf --stat captainr`.
* notes: Found in T29; guards inside *gosub subroutines in startup.txt are still left out, which can only lower the min. Across the four games only Book Two adamf's suggestion changed.

### T32 — Rename the Python package
* milestone: M10
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The Python package is named cogsaves after a company, although the code reads any ChoiceScript game.
* deliverable: The package is choicesaves/, the tests and the launcher import it by that name, and temp files start with .choicesaves-.
* done_when: `python3 -m choicesaves stats bloodmoney` prints the Blood Money report and no Python file imports cogsaves.
* verify: `grep -rn cogsaves --include='*.py' . cog-saves` prints nothing, and `python3 -m pytest -q tests/test_backups.py` checks the temp prefix.
* notes: none

### T33 — Rename the launcher and shown names
* milestone: M10
* recommended_model: Claude Code / Opus
* depends_on: [T32]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The launcher, the command names in help and error text, and the window title still say cog-saves and CoG Saves.
* deliverable: A choice-saves launcher, choice-saves and choice-saves stats in help and error text, and Choice Saves as the window and message box title.
* done_when: `./choice-saves stats bloodmoney` prints the report from another folder, and `./choice-saves` opens a window titled Choice Saves.
* verify: `python3 -m pytest -q tests/test_statcli.py tests/test_gui.py`, then `xwininfo -root -tree | grep "Choice Saves"` while the window is open.
* notes: none

### T34 — Backup folder with fallback to the old one
* milestone: M10
* recommended_model: Claude Code / Opus
* depends_on: [T32]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The existing backups live in ~/.local/share/cog-saves and must still be listed, restored and edited after the rename.
* deliverable: The backup root is ~/.local/share/choice-saves, or ~/.local/share/cog-saves while only that folder exists.
* done_when: With only ~/.local/share/cog-saves present, the window lists the existing backups for all four games.
* verify: `python3 -m pytest -q tests/test_config.py`, plus hash and mtime snapshots of the backup folder and the four save folders that are identical before and after.
* notes: The rule is in docs/planning/rename.md.

### T35 — Docs use the new name
* milestone: M10
* recommended_model: Claude Code / Opus
* depends_on: [T33, T34]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The README and the stats planning doc still call the project CoG Saves and give cog-saves commands and paths.
* deliverable: README.md and docs/planning/stat-tool.md use Choice Saves, choice-saves, choicesaves/, the new repo path and the backup folder rule.
* done_when: A search for cog-saves, cogsaves and CoG Saves in README.md and docs/planning/stat-tool.md finds only lines about the old backup folder.
* verify: Run each README example command, from the old repo folder until T37 is done.
* notes: Evidence files and done tasks keep the old name because they record what was run then.

### T36 — Move the backup folder
* milestone: M10
* recommended_model: Claude Code / Opus with the user
* depends_on: [T34]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: With the fallback, backups stay in a folder named after the old project.
* deliverable: ~/.local/share/cog-saves renamed to ~/.local/share/choice-saves, and docs/evidence/T36-backup-folder-move.md.
* done_when: ~/.local/share/choice-saves holds every backup with unchanged hashes, and the window lists them.
* verify: A size and SHA-256 list of every file before and after the move, and verify_backup on each backup.
* notes: Only on the user's explicit yes, and only once main has T34, so the old launcher never runs against the moved folder. The fallback code stays.

### T37 — Rename the repo folder
* milestone: M10
* recommended_model: Claude Code / Opus with the user
* depends_on: [T35]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The repo folder ~/Projects/games/choice-of-games still names a company.
* deliverable: The repo at ~/Projects/games/choice-saves, with its git worktrees and Claude Code project data moved along.
* done_when: `~/Projects/games/choice-saves/choice-saves stats bloodmoney` prints the report and `git status` there is clean.
* verify: `git -C ~/Projects/games/choice-saves worktree list` shows only paths under the new folder.
* notes: The user ran the steps in docs/planning/rename.md. Plain `git worktree repair` missed the worktree that moved inside the repo, so it was repaired by its new path, and the doc now gives that form.

### T38 — Best path through every played scene
* milestone: M11
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The stats tool sums changes in scenes after startup, so branches that exclude each other add up and caps run high, as with Wayhaven Book Three sin at 14 instead of 7.
* deliverable: Suggested limits that take the best single path through each played scene, as startup.txt already does, and chain the scenes in scene-list order.
* done_when: `choice-saves stats wayhaven3 --stat sin` suggests 0 to 7.
* verify: `python3 -m pytest -q tests/test_flow.py tests/test_statlimits.py`, with a synthetic scene whose exclusive choices each add 1 giving 1, not their sum.
* notes: Limits are the extremes at any point of the walk, not end values, and *gosub_scene calls into walked scenes (Blood Money 1-casimira) are summed per call. Rules are in docs/planning/stat-tool.md (Walking the scenes).

### T39 — Recheck configs against the new limits
* milestone: M11
* recommended_model: Claude Code / Opus
* depends_on: [T38]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The config limits checked in T29 were judged against summed suggestions, so some caps may be higher than the games can reach.
* deliverable: docs/evidence/T39-reachable-limits.md with a verdict for every config limit that now differs from the suggestion, and games/*.json updated where the tool is right.
* done_when: Every difference between games/*.json and the new suggestions for the four games has a verdict backed by scene lines.
* verify: `./choice-saves stats <id>` config check for bloodmoney, wayhaven1, wayhaven2 and wayhaven3, and the live save values stay inside the new limits.
* notes: The user chose reachable caps, with the previous book's cap carried into Books Two and Three; the stat-bumped live saves are now above them and can only be lowered. See docs/evidence/T39-reachable-limits.md.

### T40 — Import chain in the stats command
* milestone: M12
* recommended_model: Claude Code / Opus
* depends_on: [T39]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: Sequel caps must allow a save imported from the earlier book, and T39 worked them out with a one-off script.
* deliverable: An optional imports_from config field and an --import-from flag, so that the stats command's suggestions, draft and config check include the earlier game's limits carried through this game's chapters.
* done_when: `choice-saves stats wayhaven3` with imports_from set reports no limit differences for the stats T39 changed.
* verify: `python3 -m pytest -q tests/test_statlimits.py tests/test_statcli.py tests/test_config.py -k import`
* notes: Drafts also list stats only the import sets, such as Wayhaven adamr. The rule is in docs/planning/stat-tool.md (Imported saves).

### T41 — Book Three personality, romance and defence stats
* milestone: M08
* recommended_model: Claude Code / Opus
* depends_on: [T40]
* status: done
* completed_on: 2026-12-01
* blocked_reason: none
* updated_on: 2026-12-01
* goal: The Book Three editor lacks the personality pairs and romance counters that the game changes.
* deliverable: games/wayhaven3.json with Personality, Romance and Defence groups, Team Player under Team as in Book Two, and limits from the stats tool with the Book Two import.
* done_when: `choice-saves stats wayhaven3` reports that limits and save values match the config.
* verify: `python3 -m pytest -q tests/test_config.py -k wayhaven3`
* notes: verdabranch and the story counters stay out; bobrp allows 4 and scombat 101 with the Book Two import, although the stats screen shows bobrp only up to 3.

### T42 — Installed games only
* milestone: M13
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The Game list shows every configured game, including games that are not installed on this PC.
* deliverable: The window lists only games whose configured executable is a file, and shows an error and exits when none is.
* done_when: With one config's executable pointing at a missing file, that game is absent from the Game list.
* verify: `python3 -m pytest -q tests/test_config.py -k installed`
* notes: The save folder is not used as the sign of an install, because Steam keeps it after an uninstall.

### T43 — Remember the last selected game
* milestone: M13
* recommended_model: Claude Code / Opus
* depends_on: [T42]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The window always opens on the first game, so the user has to pick their game again at every start.
* deliverable: The window opens on the game last picked in the Game list, stored as its id in $XDG_STATE_HOME/choice-saves/last-game.
* done_when: After picking a game and restarting the app, that game is selected.
* verify: `python3 -m pytest -q tests/test_prefs.py tests/test_gui.py -k last_game`
* notes: The file is not in the backup folder, because creating ~/.local/share/choice-saves would end the fallback to the old cog-saves folder.

### T44 — Fix the code review findings
* milestone: M14
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: A whole-repo review found nine bugs, from a backup list that crashes the window to stats-report limits that miss whole branches without a mark.
* deliverable: Fixes in backups, config, restore, the scene parser and flow, the stats report and the window, with docs updated where behavior changes.
* done_when: Each of the nine findings has a test that failed before the fix and passes after it.
* verify: `python3 -m pytest -q tests/test_backups.py tests/test_config.py tests/test_restore.py tests/test_choicescript.py tests/test_flow.py tests/test_statlimits.py tests/test_statcli.py tests/test_gui.py`
* notes: Findings: naive backup timestamps, non-UTF-8 configs, pre-restore of an empty save folder, `*elsif`, `*goto_random_scene`, labelled `*goto_scene`/`*redirect_scene`, a stale status line, `--stat` repeats and text stats, and marks for labelled `*gosub_scene` calls. Limits for the four configured games are unchanged; Blood Money's report gains two `subroutine` reason lines.

### T45 — Find which scene can follow which
* milestone: M15
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The walk knows only the order scenes are listed in, not which scene can follow which, so it cannot tell scenes that exclude each other from scenes played one after another.
* deliverable: A function that gives, for each walked scene, the scenes it can lead to: the next `*scene_list` entry after `*finish`, and the targets of `*goto_scene`, `*redirect_scene` and `*goto_random_scene`.
* done_when: For the example game in docs/planning/stat-tool.md (Scene order), ch1 leads to a and b, and a and b each lead only to ch2.
* verify: `python3 -m pytest -q tests/test_statlimits.py`, with tests for `*goto_random_scene` and for `*finish` in a scene outside `*scene_list`, which leads nowhere.
* notes: `statlimits.next_scenes`; running past a scene's last line counts as `*finish`, and a walked scene that no path from startup reaches follows the scene before it in order. Rules are in docs/planning/stat-tool.md (Scene order).

### T46 — Walk the scene order
* milestone: M15
* recommended_model: Claude Code / Opus
* depends_on: [T45]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The walk starts each scene from the end values of the scene before it in order, so a scene picked instead of an earlier one starts from that one's changes, and the min can come out too high or the max too low.
* deliverable: Suggested limits where each walked scene starts from the widest end values of the scenes that can lead into it, a basis that names the scenes on that path, and docs/planning/stat-tool.md and README.md updated.
* done_when: The example game in docs/planning/stat-tool.md (Scene order) suggests 6 to 50, and its mirror, with a at -40 and b at +4, suggests -30 to 14.
* verify: `python3 -m pytest -q tests/test_statlimits.py tests/test_statcli.py`, and `./choice-saves stats <id>` for bloodmoney, wayhaven1, wayhaven2 and wayhaven3 suggests the same limits as before.
* notes: Sums for scenes reached only by `*gosub_scene` now start from the widest end values of the scenes the game can end in. The four games' reports and drafts are unchanged.

### T47 — Find the Steam account folder instead of storing its number
* milestone: M16
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The game configs, tests and docs hold the owner's Steam account number, which anyone could read if the repo were public.
* deliverable: Config paths that name `$STEAM_ACCOUNT_ID`, taken from the environment or an ignored `.env`, else from the only account folder in Steam's userdata folder, and no number in tests or docs.
* done_when: `git grep` finds the account number in no tracked file, and the app finds each installed game's save folder with no `.env` file.
* verify: `python3 -m pytest -q tests/test_config.py`, and the stats report for bloodmoney, run with no `.env`, shows the real save folder and save values.
* notes: `.env` is needed only when several Steam accounts have used the PC.

### T48 — Remove the Steam account number from git history
* milestone: M16
* recommended_model: Claude Code / Opus
* depends_on: [T47]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: Commits made before T47 still hold the owner's Steam account number, so publishing the repo would show it.
* deliverable: A rewritten `main` where every commit has the number replaced by `<account id>`, with authors, dates, messages and signatures kept, and evidence docs that cite the new commit hashes.
* done_when: `git log -G` and `git grep` over every commit on `main` find the account number nowhere, and the final tree matches the one before the rewrite.
* verify: Every changed line differs from the original only by the number, `git log --format=%G?` shows a good signature on every commit, and `python3 -m pytest -q` passes.
* notes: Done with `git filter-branch` and a commit filter that re-signs. The old history is in `../choice-saves-before-rewrite.bundle` until the owner deletes it.

### T49 — Add a license
* milestone: M17
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The repo has no license, so if it is published on GitHub nobody else may legally use, copy or change the code.
* deliverable: An MIT `LICENSE` file in the project root, and a README section and layout-table row that point to it.
* done_when: `LICENSE` holds the MIT text with the owner's name and year, and README.md links to it.
* verify: `head -3 LICENSE` shows `MIT License` and the copyright line.
* notes: MIT was chosen over GPLv2+ because the app uses only the standard library and no copied code.

### T50 — README for outside readers
* milestone: M18
* recommended_model: Claude Code / Opus
* depends_on: [none]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The README was written for the owner's PC, so a stranger cannot tell how to install the app and reads notes that fit only the owner's saves.
* deliverable: A README with clone steps, commands run from the clone, general Steam Cloud advice instead of the owner's per-game notes, a one-line rename note and a line saying the tool is unofficial.
* done_when: README.md says how to clone and start the app and holds no `~/Projects/` paths, owner-specific dates or per-game Steam Cloud states.
* verify: `grep -nE '~/Projects|this PC|15:47' README.md` prints nothing.
* notes: none

### T51 — Publish the repo on GitHub
* milestone: M18
* recommended_model: Claude Code / Opus
* depends_on: [T50]
* status: done
* completed_on: 2026-12-04
* blocked_reason: none
* updated_on: 2026-12-04
* goal: The project exists only on this PC, so nobody else can find or use it and there is no copy anywhere else.
* deliverable: A GitHub repo named `choice-saves` that holds `main` and the `v1.0` tag.
* done_when: `git ls-remote origin` lists `refs/heads/main` and `refs/tags/v1.0` at the same commits as the local refs.
* verify: `gh repo view choice-saves` shows the visibility the owner chose and the README.
* notes: Public at https://github.com/MrBelze/choice-saves, with a GitHub release for `v1.0`. The remote uses HTTPS because the owner's SSH key is only for commit signing.

## DEFERRED_ITEMS
### D01 — Rename the project for any ChoiceScript game
* status: done
* reason: The repo folder, cogsaves package, cog-saves launcher and README are named for Choice of Games although the project targets any ChoiceScript game, and the rename is kept apart from the stats tool.
* revisit_after: M09 is done.
* notes: Promoted to M10 (T32-T37); T34 keeps existing backups in ~/.local/share/cog-saves visible after the rename.

### D02 — Alternative scenes walked as if all were played
* status: done
* reason: The stats walk visits every played scene in order, so when a choice or random jump picks one of several scenes, a decrease in a later one starts from the value an earlier one raised and the suggested min is too high.
* revisit_after: A game config needs a min below the one the stats report suggests.
* notes: Promoted to M15 (T45-T46). The max can come out too low the same way; both examples are in docs/planning/stat-tool.md (Scene order).

## ORDERING_NOTES
* Backup and restore come first because the in-game checks need a working restore.
* T08 and T09 run before the editor because their results can change the editor design.
* T22-T25 build the stats analysis bottom-up and T26 prints it; T29 checks real games before T30 documents the results.
* T32-T35 rename code and docs first; T36 moves the backups only after main has the fallback, and T37 renames the repo folder last because it moves every checkout.
* T38 changes the tool before T39 rechecks the configs against it; T40 builds T39's import rule into the tool.
* T42 filters the game list before T43 remembers a pick from it, so a remembered game that is no longer installed falls back to the first game.
* T44 depends on no other task; it fixes code that M01-M13 delivered.
* T45 finds which scene can follow which before T46 walks that order.
* T47 depends on no other task; it changes how the M01-M15 configs name the save folder.
* T48 runs after T47 is committed, because rewriting history needs a clean working tree.
* T50 runs before T51 so the first public view and the `v1.0` tag hold the README for outside readers.

## DOC_GAPS
* 2026-12-04: closed entries recorded up to 2026-12-04 are in docs/planning/DOC_GAPS_ARCHIVE.md
