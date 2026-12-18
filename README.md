# Choice Saves

A small desktop tool to back up, restore and edit saves for ChoiceScript games installed through Steam on Linux. It supports Blood Money (Steam app 886180), Lords of Infinity (Steam app 2169120), Wayhaven Chronicles: Book One (Steam app 800600), Wayhaven Chronicles: Book Two (Steam app 1233950) and Wayhaven Chronicles: Book Three (Steam app 2120320), all native Linux builds. Each game is described by one config file in `games/`; no game-specific values are in the code.

Choice Saves is an unofficial tool. It has no connection to Choice of Games, which makes ChoiceScript, or to the authors and publishers of the supported games.

What it does:

- **Back up now** immediately copies all the game's save files into a new timestamped backup. It selects the backup and puts the cursor in **Label** so you can name it.
- **Auto backups** are taken for every installed game while the game is running and the window is open, whichever game the window shows. Each time the save folder changes and then stays the same for one check (two seconds), the app backs it up with the kind **Auto**. When it sees the game quit, it backs up the folder at once, because the game can no longer write. It skips both when a backup already holds the same files, and it does not back up the same files again after you delete their auto backup. It keeps the newest 10 auto backups per game and deletes the oldest when it makes an eleventh. Manual, pre-restore and edited backups are never deleted by the app.
- **Keep** turns the selected auto backup into a manual backup so it stays outside the 10-backup limit. You can use it while the game is running.
- **Live** appears on every row whose recorded file names and SHA-256 hashes match the game's current save files. These rows are bold. The list checks again every two seconds.
- **Label** shows the selected backup’s full label. Press Enter or leave the field to save a change. Clear the field to remove the label, or press Escape to undo an unsaved edit.
- **Restore** makes the game's save files match a backup exactly, and removes any that the backup doesn't have. The confirmation dialog lets you back up your current saves first.
- **Edit stats** changes configured stats in a backup and saves the result as a new backup. The original is left as it was. You then restore the edited backup yourself.
- **[Current page…](#current-page)** shows what each option changes, the scene code and the selected backup's saved values. Open it on a **Live** row to follow the game.
- **Delete…** names the backup and asks you to confirm. **Cancel** has focus because deletion cannot be undone.
- **Open save file** opens the main save (`state`) in the real save folder with your default app, for hand edits that Edit stats doesn't cover. Quit the game before you save changes, then use **Back up now** if you want to keep the result.
- **Stats…** shows save values and suggested limits for the live save or a backup. The `choice-saves stats` command also works without a config, can draft a config’s `stats` list and checks an existing config. See [Stats report](#stats-report).

Safety rules the code follows:

- Restore is the only action that writes to the real save folder. Backup and auto backup only read it, and edit and delete only touch backups. The app deletes a backup without asking only to keep the newest 10 auto backups. Open save file only starts your editor; any hand edits are saved by that editor, not by the app.
- Every write goes to a temp file first, then replaces the target. The result is read back and checked against the expected bytes or hashes.
- Only files whose names start with the game's `file_prefix` are backed up, restored or removed. Two games can share a save folder, and restoring one leaves the other's saves alone.
- Steam's `remotecache.vdf` next to the save folder is never written.
- The running check matches the game's executable file (device and inode via `/proc/<pid>/exe`), not command-line text.
- The stats report only reads game files, saves and configs. It never writes a file; a draft is printed for you to copy.

## Prerequisites

- Linux with `/proc`, and Python 3.12 with Tkinter (`python3-tk`). The app uses the standard library only. The command-line stats report does not need Tkinter or a display.
- For tests: pytest (`apt install python3-pytest`), and Xephyr for the GUI tests (`apt install xserver-xephyr`). For linting: ruff.

## Install

```bash
git clone https://github.com/MrBelze/choice-saves.git
cd choice-saves
```

There is no build or install step. The app runs from the cloned folder.

The game configs find your Steam account folder in `~/.local/share/Steam/userdata/` by themselves when it holds one account. If several Steam accounts have used the PC, copy `.env.example` to `.env` in the cloned folder and set `STEAM_ACCOUNT_ID` to the number of the account you play on. `.env` is gitignored.

## How to run it

From the cloned folder:

```bash
./choice-saves
```

The launcher works from any folder, and through a symlink, so you can link it into a folder on your `PATH`, for example `ln -s "$PWD/choice-saves" ~/.local/bin/`. From the cloned folder, `python3 -m choicesaves` also works. The command examples below run from the cloned folder.

The book icon appears beside **Games**. If GNOME shows a generic icon in the dock or Alt+Tab, you can add a launcher for your account. Save the following as `~/.local/share/applications/choice-saves.desktop`, replacing both occurrences of `/path/to/choice-saves` with the full path to the cloned folder. Restart Choice Saves. If you move the folder, update both paths.

```ini
[Desktop Entry]
Type=Application
Name=Choice Saves
Exec="/path/to/choice-saves/choice-saves"
Icon=/path/to/choice-saves/choicesaves/icons/choice-saves-256.png
StartupWMClass=Choicesaves
Terminal=false
Categories=Game;
```

The **Games** sidebar lists supported games whose configured executable exists. If none is installed, the app shows an error and closes. Click a game or use Up and Down in the sidebar to see its backups. The sidebar checks every game every two seconds. **Restore…** stays disabled for a game while it is running or if the check fails.

A game's status line adds **· 2 new** when auto backups arrive for it while the window shows another game. The count stops at 10, the number of auto backups the app keeps. Showing the game clears the count. If an auto backup fails, the status line shows **⚠ Auto backup failed** until an auto backup of that game works again, and the window title starts with **⚠** so the taskbar shows it while the game covers the window.

Above the backup list, **Back up now** and **Stats…** apply to the selected game. You can select and copy its read-only **Save folder** path, where `~` means your home folder.

### Find a backup

Backups appear newest first. **Today** and **Yesterday** include the time down to the second. The Chapter column shows numbers for names such as `chaptereleven` (11) and `chap_1` (1). Other scene names, such as `prologue`, stay as written.

Use **Show** to choose **All**, **Kept** (Manual, Edited and Pre-restore) or **Auto**. Each filter shows its count. Auto rows are grey. The filter applies across games until you change it or close the window. If **Auto** would hide the result of **Back up now**, **Edit stats…** or **Keep**, the list switches to **All** to show it.

Press **Ctrl+L** to select the newest visible Live backup. If all matches are hidden, the list switches to **All** and selects the newest match. Refreshes and automatic backups keep your selection and scroll position. After you delete a backup, the list selects the next visible row, or the previous one if you deleted the last row.

Select a backup to see its date, chapter and kind below the list. For an Auto backup, the panel shows how many more auto backups it will take before the app deletes it. Click **Keep** to make it a manual backup. The line under the buttons explains what Restore will do or why it is blocked.

The window opens on the game you picked last. The app keeps that game's id in `~/.local/state/choice-saves/last-game` (or under `$XDG_STATE_HOME` if it's set).

### Keyboard and mouse

Right-click a backup to select it and see its actions and shortcuts. Double-click a row to open **Restore…**. Restore and Delete always ask for confirmation. If the game is running, a restore attempt writes the reason to the activity log.

| Where | Shortcut | Action |
|---|---|---|
| Main window | Ctrl+1 to Ctrl+9 | Select one of the first nine games in sidebar order |
| Main window | Ctrl+B | Back up now and focus Label |
| Main window | Ctrl+L | Select the Live backup |
| Main window | Ctrl+R | Open Restore for the selected backup |
| Main window | Ctrl+K | Keep the selected Auto backup |
| Main window | Ctrl+E | Edit stats in the selected backup |
| Main window | Ctrl+P | Show the selected backup’s current page |
| Main window | Ctrl+T | Show the game's stats report |
| Main window | Ctrl+O | Open the save file |
| Main window | F5 | Refresh the backup list |
| Backup list | Enter | Open Restore |
| Backup list | Delete | Open Delete |
| Backup list | F2 | Edit the selected backup’s label |
| Backup list | Shift+F10 or Menu | Open the selected row’s menu |
| Label field | Enter or Escape | Save the label or undo the current edit |
| Activity log, Stats report or Current page code | Ctrl+A or Ctrl+C | Select all or copy the selection |
| Stats or Current page | Ctrl+F | Focus Find |
| Stats window | F5 | Refresh the report with the current options |
| Find field | Enter or Shift+Enter | Go to the next or previous match |
| Edit stats | Ctrl+Enter | Save as a new backup |
| Stats, Current page, Edit stats or a confirmation dialog | Escape | Close the window or cancel the action |

While editing a label, Delete only edits text. Press Tab to move between controls.

### Activity log

The read-only log at the bottom of the window shows the time, game and result of each action. Drag the divider to resize it. Scroll up to read older entries without losing your place, or scroll to the bottom to follow new entries. Use Ctrl+A to select all and Ctrl+C to copy. Right-click for **Copy** and **Clear**. The app keeps the log in memory only until you close the window.

Errors appear in red. A repeated background error appears once per game, followed by a recovery message when the operation succeeds again. Failed restores also open a message box. A successful restore logs the file counts and the name of any Pre-restore backup.

### Restore a backup

1. Quit the game. The window shows whether it is running, and **Restore…** stays disabled while it is.
2. Select the backup and click **Restore…**. Check the game, backup and save folder in the dialog.
3. Decide whether to tick **Back up the current saves first**. The box starts unticked. The line above it says where the current saves already are:
   - in a verified Manual, Edited or Pre-restore backup,
   - only in an Auto backup, with when that backup will expire,
   - in no usable backup,
   - nowhere, because the save folder has no saves of this game or cannot be read.
4. Click **Restore** to proceed or press Escape to cancel. With the box ticked, the app makes a Pre-restore backup before replacing the saves. With no saves to keep, it makes none. If the backup fails, the restore stops.
5. Launch the game. It loads the restored save.

If anything fails after a pre-restore backup was taken, the error names that backup. It holds your saves from before the restore.

### Edit stats

1. Select a backup and click **Edit stats…**.
2. Read down each column, then across. Groups stay together when they fit. Select a value to see its allowed range below the columns. For disabled fields, the reasons appear under the stats.
3. Change the values you want. A grey `temp` note shows a different value in `statetemp`. When you edit a stat, its name turns bold and `was` shows the original value. The footer counts the changes. **Reset** restores all original values and keeps your label.
4. Enter a label and click **Save as new backup** or press **Ctrl+Enter**. If saving fails, the editor shows the error above its buttons and keeps your entries. If you close the editor with unsaved changes, it asks before discarding them.
5. Check the old and new values in the activity log, then restore the new backup.

If you type a whole number outside the allowed range, the editor sets it to the nearest limit when you leave the field, press Enter, or save. Existing values outside the range stay unchanged unless you edit them.

### What to expect in the game

These results come from the in-game checks with Blood Money on 2026-11-28; details are in `docs/evidence/`. Checks with Wayhaven on 2026-11-29 and Lords of Infinity on 2026-12-13 gave the same results for loading, edited stats and Steam Cloud.

- **Which file loads:** on start the game loads `state`. It replays the current page and then rewrites `statetemp`, which the stats screen reads. That's why the editor shows `state` values. It still writes changed stats to both files.
- **Replayed pages:** if the current page changes a stat before its choice, that change happens again after a restore. For example, Mystical edited to 50 showed as 55 because the page adds a fairmath +10%. When `statetemp` differs from `state` for a stat, the edit dialog shows both values.
- **Steam Cloud:** with Steam running and Steam Cloud off for the game, Steam notices the restored files ("SHA mismatch with cache - setting local changes") and keeps them.
  - Restores have not been tested with Cloud on. Turn Cloud off for the game before you restore (Steam → the game's Properties → General).
  - If you turn Cloud on again, Steam will do a full sync and may ask which copy to keep. Choose the local copy to keep your restored saves.
- **Auto backups:** in a check with Lords of Infinity on 2026-12-14, each page turn gave one auto backup 2 to 4 seconds later, and restoring one reopened the game on that page. In that check, a page turned two seconds before quitting got no auto backup. The app now also takes one when it sees the game quit.
- **Lords of Infinity checkpoints:** at each chapter checkpoint the game keeps its own copy of every stat (`swealth` for `wealth`, and so on). It loads those copies on "Restart the previous chapter" and on "Restart from the last checkpoint" after a bad ending, so an edit made after the last checkpoint is lost then. The edit stays once you pass the next checkpoint with "Save and continue to the next chapter".

## Current page

Select a backup and click **Current page…**, press **Ctrl+P** or choose **Current page…** from the row's right-click menu. **This can reveal hidden options, later choices and their outcomes.** Choose **Show the page** to open a new read-only window or press **Escape** to cancel. Tick **Don't ask again until Choice Saves closes** before opening to skip the warning for all games until you quit the app.

To follow along as you play, press **Ctrl+L** to select a **Live** backup, then **Ctrl+P**. The backup line says **Following game**. Each time the game saves and the files settle, the window updates the page and its options from the new or matching backup without another warning. This usually takes two to four seconds. After a **Restore**, it shows the restored backup. You can select another game in the sidebar and the window will keep following the original game.

Open **Current page…** on a row without **Live** to keep that backup's page on screen. You can leave both windows open to compare them.

### What each option changes

Choice Saves uses the backup's `state` and the installed game's scene files to work out what happens. It shows where the first choice is and what changes before you get there. If it reaches an input, the end of the game or a line it can't follow first, it explains why the list is empty.

- **Shown** tells you whether you can pick an option. Hidden and greyed-out options include the reason and show what they would change. **Unknown** means the app can't tell whether the option is available.
- **Before** is the value at the choice. **After** is the value at the next choice, input or ending, even across pages and scenes. Only values that change are listed. A dash means the variable didn't exist or was deleted. A question mark means the value is unknown, for example after a random roll. A **(temp)** value lasts only for its scene.
- **Line** gives the option's line or the last line that changed a value. A line in another scene appears as `scene:line`. The last row under each option tells you what comes next. If an unknown value decides the path, the list stops there and shows only the changes so far.

Drag the divider to give the options or the code more room. Select a row to read any clipped text and highlight its line if it's in the code below.

### Code and saved values

The first highlighted line is where play resumes. You can scroll to the end of the scene or press **Ctrl+F** to find a label or stat. If the reader follows a jump to another scene before the page shows any text, the heading names the jump and the code starts in the destination scene.

Select a variable on the right to highlight its uses, or click a line of code to see the values it uses. A dash means the save has no value for that variable. These are the saved values, before the game replays the page, so they can differ from **Before** in the options list. If the page can't be read, the code area shows the error.

## Stats report

**Stats…** opens a read-only report for the selected game's live save. To inspect a backup without restoring it, right-click its row and choose **Stats for this backup…**. You can switch games or open another report while the window loads.

- **Read from (--save-dir)** lists **Live saves** and all the game's backups, including those hidden by the main window's filter. Choosing a backup reads its `remote/` folder.
- **Show text and true/false (--all)** adds those values to the numeric report.

Changing either option rebuilds the report in the background. Press **F5** to read the same source again. The window shows the same text as `choice-saves stats` with the corresponding options, or an error if the report fails.

Use **Jump to** to go straight to the stat table or another section. Press **Ctrl+F** and type to highlight all matches and see the count. Use **Match case** to distinguish uppercase and lowercase letters. **Next** and **Previous** wrap around at either end of the report.

`choice-saves stats` reads a game's scene files and a save and prints a report. With a game id it uses that game's config:

```bash
./choice-saves stats wayhaven1
```

For a game without a config, give its install folder and, for save values, its save folder:

```bash
./choice-saves stats --game-dir "$HOME/.local/share/Steam/steamapps/common/Blood Money" --save-dir "$HOME/.local/share/Steam/userdata/<account id>/886180/remote"
```

`<account id>` is the folder under `~/.local/share/Steam/userdata/` named after your Steam account.

The tool looks for scenes in `resources/app.asar` (Electron), then `package.nw` (an NW.js zip or folder), then a plain scenes folder, and finally a compiled HTML file in the install folder. It reads zip entries in place and embedded scene data without running JavaScript.

It finds the save files by the one `<prefix>state` file in the save folder. If there is more than one such file, add `--prefix`, for example `--prefix storePSbloodmoneyPS`. With a config, `--game-dir` and `--save-dir` override its folders, so `--save-dir ~/.local/share/choice-saves/<game id>/<backup>/remote` reads a backup instead of the live save.

To see a few stats and how their limits were found:

```bash
./choice-saves stats wayhaven2 --stat adamf --stat captainr
```

### What the report shows

- A table of every numeric stat the game declares (`*create` in `startup.txt`), stats-screen stats first. Columns: the stats screen's label and bar type, the start value, the `state` value, the `statetemp` value when it differs, the suggested limits, the config's limits and the uncertainty marks.
- **Config check** (with a game id): configured stats the game does not declare, limits that differ from the suggestions, save values outside the configured limits, and stats missing from the save.
- **Save values outside the suggested limits**: either the game reached a value the tool did not expect, or the save was edited or imported.
- **Uncertain suggestions**: one line per mark, with the scene line that caused it.
- The scenes used for limits and those left out, such as `choicescript_stats` (which often has a cheats menu) and `screenshots`.

`--all` adds the text and true/false stats. The command exits with 1 and a message when it cannot read the game, for example for an unknown game id or a folder without scenes.

### Draft a config's stats list

```bash
./choice-saves stats bloodmoney --draft
```

This prints only a JSON `stats` list, one stat per line, ready to paste into `games/<id>.json`. It holds the numeric stats the game changes by fairmath (`%+`, `%-`) or by adding or subtracting, in stats-screen order and then A to Z, with the suggested limits rounded to whole numbers. A `label` is added only when the stats screen's name differs from the capitalized stat name. A note on the terminal names the entries with uncertain limits. Add `--stat` to draft exactly the stats you name.

### How limits are suggested

Limits come from this game's own scenes. The game's own `*restore_game` import is not followed, so without `imports_from` a stat that only an imported save sets keeps its start value. For a sequel, set `imports_from` (see [Sequels that import a save](#sequels-that-import-a-save)) so the limits also allow an imported save.

- Only played scenes count: those in `*scene_list` and those they reach by `*goto_scene`, `*gosub_scene`, `*redirect_scene` or `*goto_random_scene`. A `*goto_scene` or `*redirect_scene` to a label also starts that scene's path at the label.
- **Fairmath stats**: 0 to 100. The game keeps fairmath results between 1 and 99 and stops with an error if fairmath meets a value outside 0 to 100, so never allow more than 100.
- **Counters**: the tool walks the played scenes in the order the game can play them and, in each one, follows the single path that gives the highest (and lowest) value. Options of one choice are alternatives, so they are not added together. Scenes that a choice or a random jump picks between are alternatives too: each starts from the scenes before it, not from the other. The limits are the highest and lowest value at any point of that walk. Guards count: a decrease under `*if stat > 0`, or in the `*else` of `*if stat <= 0`, stops at 0, and one under `*if stat >= 0` at −1. The game checks a guard once, so two decreases of 1 under one `*if stat > 0` can reach −1. A scene the path cannot follow (a loop, an unclear `*goto`, an expression) is summed instead, and so are `*gosub_scene` calls, once per call site.
- **Never changed**: the start value for both limits.

The full rules and the parsing details are in [docs/planning/stat-tool.md](docs/planning/stat-tool.md). [docs/evidence/T29-stats-tool-real-games.md](docs/evidence/T29-stats-tool-real-games.md) compares the suggestions with the four configs.

### Sequels that import a save

A sequel can start from a save imported from the earlier game. Set `"imports_from": "<earlier game id>"` in its config, or pass `--import-from <earlier game id>`:

```bash
./choice-saves stats wayhaven3
./choice-saves stats --game-dir "<install folder>" --import-from wayhaven2
```

- The earlier game needs a config, because the tool reads its scenes to find its limits. If that config has `imports_from` too, the chain is followed, so Book Three carries Books One and Two.
- An import replaces `startup.txt`, so the earlier game's limits are walked through this game's other scenes, without `startup.txt`. The suggestion covers both that and a new start without an import.
- A stat that only the import sets, such as Wayhaven `adamr` in Books Two and Three, gets the kind `imported` and is included in `--draft`.
- The report says `Imports: a save from <id>` under the save line, and each stat's basis ends with `with an import from <id>: …`.
- Stat names must match between the games. A stat the earlier game names differently is not carried.

### Uncertainty marks

| Mark | Meaning |
|---|---|
| `expr` | Set from an expression or another variable, which the tool does not evaluate. |
| `amount` | A step with a computed amount, such as `*set x +(y)`. |
| `other` | Changed with `*`, `/`, `^`, `&` or `modulo`. |
| `type` | Set to text or true/false although declared as a number. |
| `mixed` | Fairmath plus plain steps, or values outside 0 to 100. |
| `unguarded` | A decrease with no `stat > n` guard in a summed scene, so the min subtracts all of that scene's decreases. |
| `subroutine` | Changed by a `*gosub_scene` call, or in a `*gosub` subroutine of a summed scene, counted once per call site. |
| `loop` | A loop in a scene changes the stat, or a scene jump goes back to an earlier scene, so those changes are summed. |
| `flow` | A scene's flow is unclear (a computed or missing `*goto` target, or a missing label that another scene jumps to), so its changes are summed. |
| `shadow` | A `*temp` with the same name hides the stat in a scene. |

### Known gaps

- Conditions are not evaluated, so the walk can combine options the story keeps apart, and a cap can be higher than any real playthrough reaches. Summed scenes and `*gosub_scene` calls make it higher still.
- Expressions, computed `*set` targets, arrays and `*params` are not followed. Computed targets are listed under **Warnings**.
- Guards are only recognized as comparisons of the stat with a literal number: `stat > n`, `stat >= n` or `stat = n` joined by `and`, or, in an `*elseif` or `*else`, an earlier `stat < n`, `stat <= n` or `stat != n` joined by `or`. Inside a `*gosub` subroutine called from a loop they are left out.
- A guard's floor counts the decreases that can run after the guard in its block, but not decreases in a `*gosub` called there or repeated by a `*goto` back inside the block.
- A scene jump back to an earlier scene counts as a loop, and the walk then sums every scene after `startup`, so counter limits come out far too high. The report names only the first such jump. Lords of Infinity has 35, mostly chapters returning to its checkpoint scene `savegame`, so `games/lordsofinfinity.json` sets those limits by hand.
- The tool reads Electron `app.asar` builds, NW.js `package.nw` zips and folders, plain scene folders and single-file HTML builds with an embedded `allScenes` JSON object. For separate scene files, it uses `.txt.json` when the corresponding `.txt` is missing.

## Configuration

Backups are stored in `~/.local/share/choice-saves/<game id>/<YYYY-MM-DD_HHMMSS>/`. Each holds `remote/`, an exact copy of the save files, and `backup.json`, which records the label, kind (manual, auto, pre-restore or edited), chapter, source and changes, and each file's size, SHA-256 and mode.

Backups made under the project's old name in `~/.local/share/cog-saves` are still used while `~/.local/share/choice-saves` does not exist. See [docs/planning/rename.md](docs/planning/rename.md).

### Game config files

Each game is one JSON file in `games/`. The file name without `.json` is the game id. Use lowercase letters, digits, `-` and `_`. The game id also names the backup folder, and games are listed in game id order. Examples: [games/bloodmoney.json](games/bloodmoney.json), [games/lordsofinfinity.json](games/lordsofinfinity.json), [games/wayhaven1.json](games/wayhaven1.json), [games/wayhaven2.json](games/wayhaven2.json), [games/wayhaven3.json](games/wayhaven3.json).

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Name shown in the window. |
| `save_dir` | yes | Save folder. Absolute or starting with `~`, and can name a variable (see below). The game's files in it must be plain files. |
| `file_prefix` | yes | Start of every save file name, e.g. `storePSbloodmoneyPS`. The app ignores files that don't start with it, so it must fit all the game's files and no other game's. Two games with the same `save_dir` can't have prefixes where one starts with the other. A save's file name is `file_prefix` + slot, e.g. `storePSbloodmoneyPSstate`. |
| `executable` | yes | The game's executable, used to tell whether the game is running. Restore is blocked if this file is missing. |
| `main_save` | yes | The slot the game loads on start (`state` for ChoiceScript). The editor shows its values, and the backup list reads the chapter from it. |
| `edit_saves` | yes | Slots the editor writes changed stats to. Must include `main_save`. Other files, such as the restart point and chapter checkpoints, are copied unchanged. |
| `chapter_stat` | no | Stat shown in the Chapter column, e.g. `chapter`, or `sceneName` (the current scene) for games without a chapter stat. |
| `imports_from` | no | Game id of the earlier game whose save this one can import, e.g. `"wayhaven1"` in `wayhaven2.json`. Only the stats report uses it; see [Sequels that import a save](#sequels-that-import-a-save). |
| `stats` | yes | Editable stats, in display order, each `{"name": ..., "min": ..., "max": ...}` with whole-number limits. An optional `"label"` sets the name shown in the editor, e.g. `"Team Unity"` for `teamunity`; without it the editor shows the stat name capitalized. An optional `"group"`, e.g. `"Skills"`, puts a heading above the stats of that group; stats in one group must be listed together. |

`save_dir` and `executable` can name a variable as `$NAME` or `${NAME}`. Its value comes from the environment, else from a `NAME=value` line in `.env` in the project folder. If neither sets `STEAM_ACCOUNT_ID`, it is the only numbered folder in `~/.local/share/Steam/userdata/`, not counting `0`. The bundled configs use `$STEAM_ACCOUNT_ID`, so no one's account number is in the repo. If a variable has no value, the config does not load, and the error names the variable.

To add a game:

1. Find its save folder and check the file format. Line 1 must be the storage key (a suffix of the file name), line 2 compact JSON with a `stats` object, and there must be no trailing newline.
2. Add `games/<id>.json` with the fields above. For a sequel, set `imports_from` first. For the `stats` list, run the stats report with `--draft` (see [Draft a config's stats list](#draft-a-configs-stats-list)), then keep, rename and group the stats you want.
3. Start the app and pick the game. The editor refuses any save file whose JSON would not re-serialize to exactly the same bytes, so an unknown format can't be changed by accident.

## Project layout

| Path | Contents |
|---|---|
| `choice-saves` | Launcher script. |
| `.env.example` | Template for `.env`, the gitignored file for your own settings. Needed only when several Steam accounts have used the PC. |
| `games/` | One config file per game. |
| `choicesaves/config.py` | Loads and checks game configs. |
| `choicesaves/savefile.py` | Reads and rewrites save files; keeps each value's JSON type. |
| `choicesaves/fsutil.py` | Atomic writes with read-back, hashes, flat folder reads. |
| `choicesaves/backups.py` | Create, list, verify and delete backups. |
| `choicesaves/gamecheck.py` | Running check by executable. |
| `choicesaves/restore.py` | Restore. The only code that writes to a save folder. |
| `choicesaves/editor.py` | Builds edited backups. |
| `choicesaves/gui.py` | Main Tkinter window. |
| `choicesaves/backup_list.py` | Backup rows, Live styling and scroll position. |
| `choicesaves/shortcuts.py` | Main-window shortcuts and the backup row menu. |
| `choicesaves/activity_log.py` | Session history, repeated errors and recovery messages. |
| `choicesaves/text_viewer.py` | Read-only report viewer with Find and Jump to. |
| `choicesaves/stats_window.py` | Stats options, backup selection and background reports. |
| `choicesaves/page_window.py` | Current page options, changes, code, saved values and highlighting. |
| `choicesaves/dialogs.py` | Restore and Delete confirmations, the spoiler warning and where the current saves are kept. |
| `choicesaves/edit_dialog.py` | Edit stats dialog, group layout and change tracking. |
| `choicesaves/gui_common.py` | Chapter, date and Auto backup expiry text, read-only text and check box controls, scrolling and shortcuts. |
| `choicesaves/cli.py` | Entry point: `stats` goes to the stats report, anything else opens the window. |
| `choicesaves/statcli.py` | The `choice-saves stats` command: report, draft and config check. |
| `choicesaves/asar.py` | Reads Electron `app.asar` archives. |
| `choicesaves/gamefiles.py` | Finds and reads a game's scene files in its install folder. |
| `choicesaves/choicescript.py` | Parses scenes: declared stats, played scenes, stat changes and the stats screen. |
| `choicesaves/flow.py` | Best single path through one scene, with the highest and lowest value on the way. |
| `choicesaves/statlimits.py` | Suggested limits, uncertainty reasons and the config check. |
| `choicesaves/current_page.py` | A save's current page: its scene's lines from the save's line to the end, or the next scene's when the game jumps there first, and the save's value of each variable they use. |
| `choicesaves/expression.py` | Evaluates ChoiceScript expressions with a save's values, as the game does, or says which value it cannot know. |
| `choicesaves/option_effects.py` | Finds the page's choice and follows each option to see what it changes. |
| `tests/` | pytest tests and small synthetic fixtures, including a made-up game in `tests/fixtures/testgame_scenes/`. |
| `docs/evidence/` | Results of the in-game checks and of the stats report's check against the real games. |
| `docs/planning/stat-tool.md` | Design of the stats report: parsing rules, limit rules and known gaps. |
| `docs/planning/rename.md` | Old and new names from the rename to Choice Saves, and how old backups are found. |
| `reference/` | Gitignored. Local copies of real saves and Steam files for comparison. Never commit it. |
| `TODO.md` | Task plan and status. |
| `LICENSE` | MIT license text. |

## Tests

```bash
python3 -m pytest -q
ruff check .
```

Tests point `HOME` at a temp folder (see `tests/conftest.py`), so they can't reach the real save folder or backups. GUI tests need a display and are skipped without one.

The GUI tests in `tests/test_gui.py` run in a nested X server, Xephyr, that has no window manager, so no other window can take the keyboard focus from them. Its window opens on the desktop while they run. Without Xephyr they run on the desktop's display, where a window that takes the focus can make a test fail (see `docs/evidence/T105-focus-tests.md`).

## License

MIT. See [LICENSE](LICENSE).
