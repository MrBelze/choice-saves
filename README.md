# CoG Saves

A small desktop tool to back up, restore and edit saves for Choice of Games titles on this PC. It supports Blood Money (Steam app 886180), Wayhaven Chronicles: Book One (Steam app 800600), Wayhaven Chronicles: Book Two (Steam app 1233950) and Wayhaven Chronicles: Book Three (Steam app 2120320), all native Linux builds. Each game is described by one config file in `games/`; no game-specific values are in the code.

What it does:

- **Back up** copies the whole save folder into a new timestamped backup, with an optional label.
- **Restore** makes the save folder match a backup exactly. It is blocked while the game is running. Tick **Back up current saves first** to take a "pre-restore" backup of the current saves before it. The box is off each time the app starts.
- **Edit stats** changes configured stats in a backup and saves the result as a new backup. The original is left as it was. You then restore the edited backup yourself.
- **Delete** removes a backup after you confirm.
- **Open save file** opens the main save (`state`) in the real save folder with your default app, for hand edits that Edit stats doesn't cover. Quit the game before you save changes, then use **Back up now** if you want to keep the result.

Safety rules the code follows:

- Restore is the only action that writes to the real save folder. Backup only reads it, and edit and delete only touch backups. Open save file only starts your editor; any hand edits are saved by that editor, not by the app.
- Every write goes to a temp file first, then replaces the target. The result is read back and checked against the expected bytes or hashes.
- Steam's `remotecache.vdf` next to the save folder is never written.
- The running check matches the game's executable file (device and inode via `/proc/<pid>/exe`), not command-line text.

## Prerequisites

- Linux with `/proc`, and Python 3.12 with Tkinter (`python3-tk`). The app uses the standard library only.
- For tests: pytest (`apt install python3-pytest`). For linting: ruff.

## How to run it

```bash
~/Projects/games/choice-of-games/cog-saves
```

The launcher works from any folder. From the project folder, `python3 -m cogsaves` also works.

### Restore a backup

1. Quit the game. The window shows whether it is running, and **Restore…** stays disabled while it is.
2. Select the backup. To keep the current saves, tick **Back up current saves first**.
3. Click **Restore…** and confirm.
4. Launch the game. It loads the restored save.

If anything fails after a pre-restore backup was taken, the error names that backup. It holds your saves from before the restore.

### Edit stats

1. Select a backup and click **Edit stats…**.
2. Change values (each stat has a min and max from the config), enter a label, and click **Save as new backup**.
3. Restore the new backup.

### What to expect in the game

These results come from the in-game checks with Blood Money on 2026-11-28; details are in `docs/evidence/`. A check with Wayhaven on 2026-11-29 gave the same results for loading, edited stats and Steam Cloud.

- **Which file loads:** on start the game loads `state`. It replays the current page and then rewrites `statetemp`, which the stats screen reads. That's why the editor shows `state` values. It still writes changed stats to both files.
- **Replayed pages:** if the current page changes a stat before its choice, that change happens again after a restore. For example, Mystical edited to 50 showed as 55 because the page adds a fairmath +10%. When `statetemp` differs from `state` for a stat, the edit dialog shows both values.
- **Steam Cloud:** with Steam running and Steam Cloud off for the game, Steam notices the restored files ("SHA mismatch with cache - setting local changes") and keeps them.
  - Steam Cloud is turned off for Blood Money on purpose; the cloud copy dates from 2026-11-28 15:47.
  - Steam Cloud is also off for Wayhaven Book One, and no saves have been uploaded.
  - Steam Cloud is on for Wayhaven Book Two and Book Three. Their saves were uploaded on 2026-11-30 and 2026-12-01. Restores have not been tested with Cloud on. Turn it off for the game first (Steam → the game's Properties → General).
  - If you turn Cloud on again, Steam will do a full sync and may ask which copy to keep. Choose the local copy to keep your restored saves.

## Configuration

Backups are stored in `~/.local/share/cog-saves/<game id>/<YYYY-MM-DD_HHMMSS>/`. Each holds `remote/`, an exact copy of the save files, and `backup.json`, which records the label, kind, chapter, source and changes, and each file's size, SHA-256 and mode.

### Game config files

Each game is one JSON file in `games/`. The file name without `.json` is the game id. Use lowercase letters, digits, `-` and `_`. The game id also names the backup folder, and games are listed in game id order. Examples: [games/bloodmoney.json](games/bloodmoney.json), [games/wayhaven1.json](games/wayhaven1.json), [games/wayhaven2.json](games/wayhaven2.json), [games/wayhaven3.json](games/wayhaven3.json).

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Name shown in the window. |
| `save_dir` | yes | Save folder. Absolute or starting with `~`. Must contain only plain files. |
| `file_prefix` | yes | Start of every save file name, e.g. `storePSbloodmoneyPS`. A save's file name is `file_prefix` + slot, e.g. `storePSbloodmoneyPSstate`. |
| `executable` | yes | The game's executable, used to tell whether the game is running. Restore is blocked if this file is missing. |
| `main_save` | yes | The slot the game loads on start (`state` for ChoiceScript). The editor shows its values, and the backup list reads the chapter from it. |
| `edit_saves` | yes | Slots the editor writes changed stats to. Must include `main_save`. Other files, such as the restart point and chapter checkpoints, are copied unchanged. |
| `chapter_stat` | no | Stat shown in the Chapter column, e.g. `chapter`, or `sceneName` (the current scene) for games without a chapter stat. |
| `stats` | yes | Editable stats, in display order, each `{"name": ..., "min": ..., "max": ...}` with whole-number limits. An optional `"label"` sets the name shown in the editor, e.g. `"Team Unity"` for `teamunity`; without it the editor shows the stat name capitalized. An optional `"group"`, e.g. `"Skills"`, puts a heading above the stats of that group; stats in one group must be listed together. |

To add a game:

1. Find its save folder and check the file format. Line 1 must be the storage key (a suffix of the file name), line 2 compact JSON with a `stats` object, and there must be no trailing newline.
2. Add `games/<id>.json` with the fields above.
3. Start the app and pick the game. The editor refuses any save file whose JSON would not re-serialize to exactly the same bytes, so an unknown format can't be changed by accident.

## Project layout

| Path | Contents |
|---|---|
| `cog-saves` | Launcher script. |
| `games/` | One config file per game. |
| `cogsaves/config.py` | Loads and checks game configs. |
| `cogsaves/savefile.py` | Reads and rewrites save files; keeps each value's JSON type. |
| `cogsaves/fsutil.py` | Atomic writes with read-back, hashes, flat folder reads. |
| `cogsaves/backups.py` | Create, list, verify and delete backups. |
| `cogsaves/gamecheck.py` | Running check by executable. |
| `cogsaves/restore.py` | Restore. The only code that writes to a save folder. |
| `cogsaves/editor.py` | Builds edited backups. |
| `cogsaves/gui.py` | Tkinter window and Edit stats dialog. Calls the modules above. |
| `tests/` | pytest tests and small synthetic fixtures. |
| `docs/evidence/` | Results of the in-game checks. |
| `reference/` | Gitignored. Local copies of real saves and Steam files for comparison. Never commit it. |
| `TODO.md` | Task plan and status. |

## Tests

```bash
python3 -m pytest -q
ruff check .
```

Tests point `HOME` at a temp folder (see `tests/conftest.py`), so they can't reach the real save folder or backups. GUI tests need a display and are skipped without one.
