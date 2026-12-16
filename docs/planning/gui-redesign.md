# GUI redesign

Status: approved by the user on 2026-12-14, for T79 (Choose the redesign). The user also chose the window width, the pre-restore default, the double-click action and the spoiler warning.

This is the design the code builds. It merges the three proposals in `docs/planning/gui-redesign/` (`proposal-claude.md`, `proposal-chatgpt.md`, `proposal-gemini.md`), which answer `docs/planning/gui-redesign-brief.md`. IDs such as C12, P3, W4 and N1 are the brief's.

## Summary

A game sidebar replaces the game drop-down and shows every installed game's state. The right pane holds the chosen game's backups. Game actions sit above the backup list, and actions on the selected backup sit in a panel below it. An activity log replaces the one-line status bar, so results and background errors stay visible. Back up now and Rename lose their dialogs: the selected backup's label is a text field. The pre-restore check box moves into the Restore dialog. Edit stats shows stats in columns, and the Stats and Current page windows share one text viewer with search.

## How the proposals compare

All three proposals agree on these, so the design takes them as they are:

- A game sidebar instead of the drop-down (C1), with a status line per game (C2, N1).
- Game actions above the list, selected-backup actions in a panel below it, Restore first and Delete set apart.
- C13 moves into the Restore dialog (P3).
- P4 and P7 stop being message boxes. Restore failed and P10 stay message boxes.
- A session-only activity history (C15) that keeps every result and background failure.
- Chapter values shown as numbers where possible, Live easy to find, and a filter by kind.
- P8 gets a find bar and the N3 options. N2 is a split window with code on the left and values on the right, and it never evaluates ChoiceScript.
- Shortcuts, a right-click menu on backup rows, and a double-click action.
- The window code splits into several modules.

Where they differ:

| Area | Claude | ChatGPT | Gemini | Chosen |
|---|---|---|---|---|
| Window size | 900 × 560, min 760 × 480 | 940 × 500, min 760 × 420 | 920 × 540, min 780 × 440 | 900 × 560, min 760 × 440 (user: width is fine) |
| Feedback | Log pane under a sash | Status bar plus a separate Activity window | Banners plus a log drawer | Claude: a log pane is visible without opening anything |
| Own-action errors | Log lines | Message boxes plus Activity | Red banner | ChatGPT: keep message boxes, also log them |
| Back up now (P1) | No dialog; Label field gets focus | Keeps the dialog | Inline label box | Claude: one Label field serves both W1 and W6 |
| Rename (P2) | Always-editable Label field | More menu and dialog | Inline swap to an entry | Claude |
| Pre-restore default | Ticked unless a kept backup holds the current saves | Always ticked | Ticked, with a hint | Claude (user's answer); always unticked since 2026-12-15 (user's answer) |
| Double-click | Restore… | Edit stats… | Edit stats… | Restore… (user's answer) |
| List filter | All / Kept / Auto | Kind drop-down | Kind toggles and text search | Claude: hiding Auto rows is the filter's main use |
| Edit stats (P6) | Newspaper columns | One group at a time | Two columns per group, search | Claude's columns, with groups kept whole |
| N2 lines | Save's line to end of scene | 40 lines, "40 more" | 40 lines, "25 more" | Claude: scrolling replaces the more-lines button |
| Spoiler warning | Per opening, stored per-game opt-out | Every time, no opt-out | Every time, session opt-out | Gemini (user's answer) |
| Menu bar | Yes | No | No | No: buttons, row menu and shortcuts cover every action |
| Theme | Not stated | Native ttk theme | `clam` with named styles | `clam`: the user asked for a new look, and it is one line |

Two facts from the code and the real backups shape the choices:

- Real chapter values are not like the brief's `chapter4`. They are `11` (Blood Money), `chaptereleven` (Wayhaven Book One and Two), `chapseven` (Book Three), and `chap_1`, `prologue` or `estate_management` (Lords of Infinity). No proposal's chapter rule handles number words; the rule below does.
- An auto backup that fails is tried again at every 2-second poll. A log that adds a line per failure would fill with copies, so the log writes a repeated error once, as ChatGPT proposed.

## Main window

Default size 900 × 560, minimum 760 × 440. The window title is `Choice Saves – <game>`, with `⚠ ` in front while any game has a failure flag (Games sidebar).

```
+-------------------------+------------------------------------------------------------------------+
| Games                   | Lords of Infinity                                [Back up now] [Stats…]|
|                         | Save folder [~/.local/share/Steam/userdata/12345678/…] [Open save file]|
| > Lords of Infinity     |                                                              [Refresh] |
|   Not running           | Show (•) All 10  ( ) Kept 5  ( ) Auto 5                                |
|                         | +--------------------------------------------------------------------+ |
|   Blood Money           | | Date                Label               Chapter  Kind         Live | |
|   ● Running · 2 new     | | Today 20:43:12                          4        Auto         Live | |
|                         | | Today 20:40:12                          4        Auto              | |
|   Wayhaven Chronicles:  | | Today 20:37:12                          4        Auto              | |
|   Book One              | | Yesterday 22:05:02  Council vote        3        Manual            | |
|   ⚠ Auto backup failed  | | 2026-12-12 19:45:31 before restoring 20 3        Pre-restore       | |
|                         | |>2026-12-11 21:02:44 Before the duel     3        Manual            | |
|   Wayhaven Chronicles:  | | 2026-12-10 20:14:05 Start of chapter 2  2        Manual            | |
|   Book Two              | +--------------------------------------------------------------------+ |
|   Not running           | Label [Before the duel                                               ] |
|                         | 2026-12-11 21:02:44 · Chapter 3 · Manual                               |
|                         | [Restore…] [Keep] [Edit stats…] [Current page…]             [Delete…]  |
|                         | Restore replaces the saves in the save folder with this backup.        |
+-------------------------+------------------------------------------------------------------------+
| 19:58:40  Wayhaven Chronicles: Book One  Error: auto backup failed: <reason>                     |
| 20:41:07  Blood Money  Created auto backup 2026-12-14 20:41:07.                                  |
| 20:43:12  Lords of Infinity  Created auto backup 2026-12-14 20:43:12.                            |
+--------------------------------------------------------------------------------------------------+
```

`>` marks the selected game and row. The Live row is bold, and Auto rows are grey.

| Part | Holds | From |
|---|---|---|
| Games sidebar, about 190 px | One entry per installed game: name (wrapped) and status line | C1, C2, N1 |
| Toolbar row | The game's name, Back up now, Stats… | C8, C3 |
| Save folder row | Read-only path with home as `~`, Open save file, Refresh | C4, C6, C5 |
| Show filter | All, Kept, Auto, each with its count | New |
| Backup list | Date, Label, Chapter, Kind, Live | C7 |
| Selected backup panel | Label field, info line, action buttons, hint line | C9–C12, C14, N2 |
| Activity log, about 3 lines, under a draggable sash | Every result and error of the session | C15 |

A larger window gives extra height to the list and extra width to the Label column. The sidebar keeps its width, and the log keeps its height unless the user drags the sash.

`Current page…` is added by T86 (Current page window) in M27, so the window has no such button until then.

## Games sidebar

The sidebar lists installed games in config order. A click, Up/Down in the sidebar, or Ctrl+1 to Ctrl+5 shows a game, and the app still opens on the game shown last. Names wrap, so the three Wayhaven books stay distinct.

Each game's status line follows the 2-second running check, for every installed game:

- `Not running` (grey) or `● Running` (green).
- `⚠ Cannot tell if running` (red). Restore stays blocked for that game, as today.

T81 (Watch every game for auto backups) adds, once every game gets auto backups:

- `· 2 new` after the state when auto backups arrive for a game the window does not show, at most the 10 auto backups kept. Showing the game clears it.
- `⚠ Auto backup failed` (red). The flag stays until an auto backup of that game succeeds, so it means "failing now", not "failed once".
- The `⚠ ` title prefix while any game has that flag, so the taskbar shows it while the game covers the window.

## Backup list

- **Order**: newest first, no column sorting.
- **Date**: `Today 20:43:12`, `Yesterday 22:05:02`, older dates as `2026-12-12 19:45:31`. Seconds stay because Pre-restore labels quote them.
- **Label**: as today. The full label is in the Label field, so a cut-off label is still readable.
- **Chapter**: a number where the value names one, else the value as it is. Remove a leading `chapter`, `chap` or `chap_`; if the rest is digits or an English number word (`eleven`, `twentyone`), show the number. So `11` → `11`, `chaptereleven` → `11`, `chapseven` → `7`, `chap_1` → `1`, and `prologue`, `startup`, `replay` and `estate_management` stay. Text outside the list says `Chapter 11` or the scene name.
- **Kind**: Auto, Manual, Edited, Pre-restore, as today. Auto rows are grey so kept backups stand out.
- **Live**: `Live` in the Live column, and the row is bold. Ctrl+L selects the Live row and switches the filter to All if the filter hides it.
- **Show filter**: All, Kept (Manual, Edited and Pre-restore, the kinds the app never deletes) or Auto, each with its count. The choice holds for every game until the app closes.
- **Selection**: auto backups and reloads keep the selected row and the scroll position. After Delete, the next row is selected.

## Selected backup panel

- **Label field**: shows the selected backup's label. Enter or leaving the field saves it (W6), Escape puts back the saved label. The field is empty and disabled when nothing is selected.
- **Back up now** makes the backup at once with no label, selects it and puts the cursor in the Label field. Typing a label and pressing Enter names it (W1).
- **Info line**: date, chapter and kind. For an Auto backup it adds `deleted after N more auto backups unless you keep it`, where N counts from the backup's place among the newest 10.
- **Buttons**: Restore…, Keep (Auto only, as today), Edit stats…, Current page…, and Delete… at the right end.
- **Hint line** under the buttons, which always says what Restore will do or why it cannot:
  - Blocked, in red, with Restore… disabled: `Blocked: Lords of Infinity is running. Quit the game to restore.` or `Blocked: cannot tell whether Lords of Infinity is running: <error>.`
  - Allowed: `Restore replaces the saves in the save folder with this backup.`
  - For the Live row: `This backup is live: the save folder already holds these files.`
  - For an Edited row: `Restore this backup to use the edited stats in the game.`

## Restore and Delete dialogs

Both are the app's own dialogs, because `tkinter.messagebox` cannot name its buttons Restore or Delete or hold a check box.

```
Restore backup
+------------------------------------------------------------------------+
|  Replace the saves of Lords of Infinity with this backup?              |
|                                                                        |
|  2026-12-11 21:02:44 – Before the duel                                 |
|  Manual · Chapter 3                                                    |
|  Save folder: ~/.local/share/Steam/userdata/12345678/2169120/remote    |
|                                                                        |
|  The current saves are only in an auto backup (2026-12-14 20:43:12),   |
|  which the app deletes after 10 more auto backups.                     |
|  [ ] Back up the current saves first (Pre-restore backup)              |
|                                                                        |
|                                              [Restore]  [Cancel]       |
+------------------------------------------------------------------------+
```

The check box starts unticked every time (decided by the user on 2026-12-15; from 2026-12-14 it was ticked unless a kept backup held the current saves). The line above the box says where the current saves already are, so the user can decide:

| Current saves | Line |
|---|---|
| In a kept backup (Manual, Edited or Pre-restore) | `The current saves are in the kept backup <date – label>.` |
| Only in Auto backups | `The current saves are only in an auto backup (<date>), which the app deletes after N more auto backups.` |
| In no backup | `The current saves are not in any backup.` |
| Save folder empty | `The save folder is empty, so there is nothing to back up.` |
| Save folder unreadable | `Cannot read the current saves: <error>.` |

Restore has focus, and Escape cancels. The restore still checks the running state again before it writes, as today.

The Delete dialog says `Delete this backup?`, names the backup, and says it cannot be undone. Its buttons are Delete and Cancel, and Cancel has focus.

## Activity log and feedback

The log is a read-only text pane at the bottom of the window. Each line has the time, the game's name and the full message, wrapped. Errors are red and start with `Error:`. The log scrolls to new lines unless the user has scrolled up. Its right-click menu has Copy and Clear, and Ctrl+A and Ctrl+C work in it. It keeps the session only; nothing is written to a file.

A background error that repeats for the same game, such as an auto backup that fails at every poll, is logged once. When it stops, one line says so, for example `Auto backups work again.`

| Event | Today | New |
|---|---|---|
| Results of Back up now, Keep, Rename, Delete, Open save file | Status bar | Log line |
| Restored (P4) | Message box | Log line with the file counts and the Pre-restore backup's name; the restored row shows Live |
| Edited backup created (P7) | Message box | Log line with each change as old → new; the new backup is selected, and its hint line says to restore it |
| Auto backup made or failed | Status bar | Log line; for a game not shown, also its sidebar status (T81) |
| Running check failed | Running text | Sidebar status, hint line and log line |
| Failure of the user's own action (P9: Backup, Keep, Rename, Delete, Cannot edit, Cannot open save file) | Message box | Message box and log line |
| Restore failed | Message box | Message box and log line: the folder may be half restored |
| Restore blocked | Message box | Hint line; the message box stays only for a game that started between the click and the check |
| Edit not saved | Message box | Red line in P6 above its buttons; the typed values stay |
| Cannot show stats | Message box | The error in P8's text area |
| Startup errors (P10) | Message box | Unchanged |

## Edit stats (P6)

```
Edit stats – Lords of Infinity
+--------------------------------------------------------------------------------------------------+
| Backup: 2026-12-11 21:02:44 – Before the duel (chapter 3)                                        |
| Values are from 'state', the save the game loads. A changed stat is written to 'state' and       |
| 'statetemp'. The original backup is not changed.                                                 |
| temp: the value in 'statetemp'. The current page sets this stat again when it replays.           |
|                                                                                                  |
| ATTRIBUTES                         INFLUENCE                          RELATIONS                  |
| Charisma          [   26] temp 29  Club              [   57]          Caius d'al Ca… [   46]     |
| *Current Funds*   [ 6000] was 1500 Grenadier Squ… [   64]          Cassius vam H… [   53]        |
| Health            [   40]          …                                  …                          |
| …                                                                                                |
| Charisma: 0 to 100                                                                               |
+--------------------------------------------------------------------------------------------------+
| Label for the new backup [More funds again                       ]   1 changed                   |
|                                        [Reset]  [Save as new backup]  [Cancel]                   |
+--------------------------------------------------------------------------------------------------+
```

Names are cut short only in this wireframe, and `*Current Funds*` marks a bold name.

- **Columns**: stats keep config order under their group headings and flow top to bottom, then into the next column. The dialog uses the fewest columns that keep it within 80 % of the screen height. A group moves whole to the next column when it does not fit; only a group taller than a column splits, and its heading repeats with `(cont.)`. On a 1080-pixel-high screen, Lords of Infinity (43 stats, 8 groups) gets about three columns and Blood Money (19 stats, no groups) one; the count follows the screen, not a fixed number. On a small screen the area still scrolls.
- **statetemp note**: `temp 29` in grey after the box when `statetemp` holds another value. The legend line at the top shows only when some stat has such a note.
- **Changed stat**: bold name and `was 1500` after the box. The footer counts changes, and Reset puts back every value.
- **Not editable**: the box is disabled with `not editable` after it, and the reasons are listed under the columns. Disabled ttk widgets get no events, so a reason cannot wait for focus.
- **Info line**: the focused stat's name and range, such as `Charisma: 0 to 100`.
- **Keys**: Ctrl+Enter saves. Escape closes, and asks first if anything changed.
- Clamping, the `statetemp` write and the new Edited backup work as today.

## Stats window (P8, N3)

```
Stats – Test Game
+--------------------------------------------------------------------------------------------------+
| Read from (--save-dir) [Live saves                      v]  [ ] Show text and true/false (--all) |
| Jump to [Stat table        v]                                                                    |
+--------------------------------------------------------------------------------------------------+
| Test Game (testgame)                                                                          ^  |
| Game files: ~/.local/share/Steam/steamapps/common/Test Game/scenes (8 scenes, 5 played)       |  |
| Save:       ~/.local/share/Steam/userdata/12345678/999/remote (storePStestgamePS: state, stat |  |
| …                                                                                             v  |
| <                                                                                           >    |
+--------------------------------------------------------------------------------------------------+
| Find [mystical          ]  [Previous] [Next]  1 of 3   [ ] Match case                            |
+--------------------------------------------------------------------------------------------------+
```

- The window opens at once with `Building stats for <game>…` in its text area and fills in when the report is built. A build error shows in the text area.
- The text is the command's text: fixed width, not wrapped, selectable. Ctrl+A and Ctrl+C copy it.
- **Read from** lists Live saves, then every backup of the game (date – label, kind). A backup is read from its `remote/` folder (`Backup.files_dir`), as `--save-dir` would.
- **Show text and true/false (--all)** adds those stats.
- The control labels name `--save-dir` and `--all`, so the report's hints, such as `(--all shows text and true/false)`, point at controls the window has. This settles D06 (Command-line hints in the Stats window).
- Changing either option, or F5, builds the report again in the background.
- **Jump to** lists the report's sections: lines that start at column 0 after a blank line, such as `Uncertain suggestions`, `Warnings` and `Config check (…)`. A line that starts a list is named by its text before the colon. An error has no sections.
- **Find** (Ctrl+F): highlights every match and counts them. Enter goes to the next match, Shift+Enter to the previous one.
- `Stats for this backup…` in a row's right-click menu opens P8 with that backup in Read from.
- Each Stats… opens a new window, as today. Escape closes it.

## Current page window (N2)

T84 (Read a save's current page) builds the reader and T86 (Current page window) the window, in M27. T114 (Show option effects in the Current page window) adds a list of the page's options above the code and changes the spoiler warning's text. Its layout, rules and warning text are in [option-effects.md](option-effects.md); the sketches below are T86's.

It opens from Current page…, the row's right-click menu or Ctrl+P, for the selected backup. Each opening makes a new window.

The spoiler warning shows before each opening (decided by the user on 2026-12-14):

```
Spoiler warning
+------------------------------------------------------------------------------+
|  This window shows the game's own code, from the page this save is on to     |
|  the end of its scene. The code can reveal choices you have not seen yet,    |
|  the stats they check and what they lead to.                                 |
|                                                                              |
|  [ ] Don't ask again until Choice Saves closes                               |
|                                                                              |
|                                           [Show the code]  [Cancel]          |
+------------------------------------------------------------------------------+
```

The check box is not stored, so each start of the app asks again. Show the code has focus, and Escape cancels.

```
Current page – Test Game
+--------------------------------------------------------------------------------------------------+
| Backup: 2026-12-14 20:43:12 · Auto                                                               |
| Scene 1-intro, line 6 to the end of the scene                                                    |
+------------------------------------------------------------------+-------------------------------+
|> 6  *choice                                                      | Variable   Value  Lines       |
|  7      #Push through.                                           | forceful   20     8           |
|  8          *set forceful %+20                                   |>trust      0      9 11 13     |
|  9          *set TRUST +1                                        | otavia     20     12          |
| 10          *goto next                                           | rival      2      15 16       |
| 11      *selectable_if (TRUST >= 1) #Ask Otavia.                 |                               |
| 12          *set otavia %+15                                     |                               |
| 13          *set TRUST -1                                        |                               |
| …                                                                |                               |
+------------------------------------------------------------------+-------------------------------+
| Line 11 uses: trust 0                                                                            |
| Find [              ]  [Previous] [Next]   [ ] Match case                                        |
+--------------------------------------------------------------------------------------------------+
```

Capitals mark highlighted text.

- **Lines**: from the save's line to the end of the scene, with the scene's own line numbers, and the save's line at the top and marked. The user scrolls to read further, and can follow `*goto` targets in the same scene.
- **Scene jumps**: when the save's line leads straight to another scene, as at a chapter checkpoint, the lines are that scene's and the header names the jump from the reader's `Page.jumps`, for example `Scene chap_6b, line 1 to the end of the scene, after *goto_scene chap_6b at savegame line 918`. T106 (Follow a page into the next scene) added this.
- **Values**: each variable the lines use, in order of first use, with its value in `state` and the lines that use it. Selecting a variable highlights its uses. Clicking a code line shows that line's variables and values under the code.
- T86's window does not evaluate conditions or say which options can be picked. T114 adds that, as [option-effects.md](option-effects.md) describes.
- When the reader fails, for example on a line past the scene's end, the error shows in the code area.
- Find, copy and Escape work as in P8.

## Keyboard and mouse

Ctrl shortcuts work anywhere in the main window. Enter, Delete and F2 work only while the backup list has focus, so typing in the Label field never deletes or restores a backup.

| Key | Action |
|---|---|
| Ctrl+B | Back up now |
| Ctrl+R; Enter or double-click on a row | Restore… (P3 still asks) |
| Ctrl+K | Keep |
| F2 | Put the cursor in the Label field |
| Ctrl+E | Edit stats… |
| Ctrl+P | Current page… (from T86) |
| Delete | Delete… |
| Ctrl+L | Select the Live backup |
| Ctrl+T | Stats… |
| Ctrl+O | Open save file |
| F5 | Refresh; in P8, build again |
| Ctrl+1 to Ctrl+5 | Show game 1 to 5 |
| Shift+F10, Menu key | The selected row's right-click menu |
| Ctrl+Enter | Save as new backup (P6) |
| Ctrl+F; Enter, Shift+Enter | Find; next, previous (P8, N2) |
| Escape | Undo a Label edit; close P6, P8, N2 or a dialog |

Double-click restores because the user chose it on 2026-12-14. While the game runs, a double-click, Enter or Ctrl+R on a blocked backup logs `Restore blocked: …` instead of doing nothing.

Right-click a backup row (which selects it) for: Restore…, Keep, Edit label, Edit stats…, Current page…, Stats for this backup…, then Delete… after a separator. Each item shows its shortcut, which is how the user finds the shortcuts in the window. Right-click the log for Copy and Clear.

Tab order: games sidebar, Back up now, Stats…, save folder, Open save file, Refresh, Show filter, backup list, Label field, Restore…, Keep, Edit stats…, Current page…, Delete…, log. The backup list has focus at start.

## Control map

| ID | New place |
|---|---|
| C1 | Games sidebar; Ctrl+1 to Ctrl+5. The app still opens on the last game. |
| C2 | Sidebar status lines; the hint line for the shown game. |
| C3 | Toolbar row; Ctrl+T. P8 opens at once and fills in. |
| C4 | Save folder row, read-only and selectable, home as `~`. |
| C5 | Save folder row; F5. |
| C6 | Save folder row; Ctrl+O. |
| C7 | Backup list, with the Show filter. |
| C8 | Toolbar row; Ctrl+B. No dialog. |
| C9 | Selected backup panel; Ctrl+K; row menu. |
| C10 | Label field; F2; row menu. |
| C11 | Selected backup panel; Ctrl+E; row menu. |
| C12 | First button in the selected backup panel; Ctrl+R, Enter, double-click; row menu. |
| C13 | Inside P3, with the default above. |
| C14 | Right end of the selected backup panel; Delete; row menu. |
| C15 | Activity log. |
| P1 | Removed: Back up now puts the cursor in the Label field. |
| P2 | Removed: the Label field. |
| P3 | Own dialog with the pre-restore check box. |
| P4 | Log line. |
| P5 | Own dialog, Cancel focused. |
| P6 | Columns, change markers, `temp` notes, inline error. |
| P7 | Log line; the new backup is selected. |
| P8 | Shared text viewer with find, Jump to and the N3 options. |
| P9 | Message box and log line, except as listed in Activity log and feedback. |
| P10 | Unchanged. |

Every current action stays:

| Action | Reached by |
|---|---|
| Back up | Back up now, Ctrl+B |
| Restore | Restore…, Ctrl+R, Enter, double-click, row menu |
| Edit stats | Edit stats…, Ctrl+E, row menu |
| Keep | Keep, Ctrl+K, row menu |
| Rename | Label field, F2, row menu |
| Delete | Delete…, Delete key, row menu |
| Stats report | Stats…, Ctrl+T, Stats for this backup… |
| Open save file | Open save file, Ctrl+O |

The safety rules stay as the brief lists them: Restore is blocked while the game runs or the check fails, Restore and Delete ask first, Edit stats makes a new Edited backup, and the app deletes only Auto backups beyond the newest 10.

## Workflows

Counts are clicks or keys, not typing; a double-click counts as 2.

| ID | New steps | Today → new |
|---|---|---|
| W1 | Back up now (Ctrl+B). To label it, type and press Enter. | 2 → 1 |
| W2 | Start any game with the window open, whichever game it shows (after T81). | 0 → 0 |
| W3 | Select the Auto row, Keep (Ctrl+K). | 2 → 2 |
| W4 | Quit the game. Double-click the row (or select and press Enter), then Restore in P3, whose box is already set. | 5 → 3 |
| W5 | Select, Edit stats… (Ctrl+E), edit, label, Ctrl+Enter. The new backup is selected: Restore…, Restore. | 9 → 5 |
| W6 | Select, click the Label field (F2), edit, Enter. | 3 → 3 |
| W7 | Select, Delete… (Delete key), Delete. | 3 → 3 |
| W8 | Quit the game, Open save file (Ctrl+O), edit and save, Back up now. | 3 → 2 |
| W9 | Stats… (Ctrl+T); Ctrl+F to search. | 1 → 1 |
| W10 | Click the game, or Ctrl+1 to Ctrl+5. | 2 → 1 |
| W11 | The Live row is bold; Ctrl+L selects it. | scan → 0 or 1 |
| W12 | Refresh (F5). | 1 → 1 |

## Tkinter notes

| Part | Widgets |
|---|---|
| Theme | `ttk.Style().theme_use("clam")`; a larger `Treeview` row height; bold heading fonts from `TkDefaultFont` |
| Layout | Vertical `ttk.Panedwindow` (main area over the log); `grid` inside |
| Games sidebar | One `ttk.Radiobutton` (style `Toolbutton`) per game for the name, a `ttk.Label` with `wraplength` for the status; Up/Down bound by hand |
| Save folder | Read-only `ttk.Entry` |
| Show filter | `ttk.Radiobutton`s, style `Toolbutton` |
| Backup list | `ttk.Treeview` with row tags `live` and `auto` |
| Selected backup panel | `ttk.Entry`, `ttk.Label`, `ttk.Button` |
| Log | `tk.Text` in state `disabled`, with tags for errors |
| P3, P5, spoiler warning | One dialog helper: `tk.Toplevel` with `transient`, `grab_set`, `wait_window` |
| P6 | `ttk.Spinbox` in a `tk.Canvas`, as today |
| P8, N2 | One viewer: `tk.Text` (`TkFixedFont`, `wrap="none"`), two `ttk.Scrollbar`s, a find bar using `Text.search` with `count` |
| N2 values | `ttk.Treeview` in a horizontal `ttk.Panedwindow` |
| Background work | `threading.Thread` and a queue polled with `after`, as `on_stats` does today |

Things to get right:

- The Label field remembers which backup it shows. Clicking another row can select it before the field loses focus, so saving on focus-out must write to the backup the field showed, not the newly selected one.
- A list refresh, such as one after an auto backup, must not overwrite the Label field while it holds unsaved text.
- `ttk.Treeview` styles whole rows, not cells, which is why Live is a bold row. It cuts long text with no `…`, which the Label field makes up for.
- Disabled ttk widgets get no events, and Tk has no tooltips. The hint line, the info lines and the P6 reasons list carry that text instead.
- A disabled `tk.Text` allows mouse selection only, so bind Ctrl+A and Ctrl+C.
- Tests replace `App.ask_label`, `confirm`, `info`, `error` and `open_path` today. The new dialogs and the Label field need the same kind of seam so `tests/test_gui.py` can drive them.
- Widgets are touched only on the Tk thread. T81 (Watch every game for auto backups) decided that the watcher needs no worker thread: each poll reads a hidden game's save folder only while that game runs or owes its quit backup, and save folders are small.
- `choicesaves/gui.py` is about 760 lines and would pass 2,000. Split it into modules for the main window, dialogs, the text viewer, Edit stats and Current page.

## Build order

T80 (Plan the redesign tasks) turns these steps into tasks. Each step leaves the app working, updates `tests/test_gui.py`, and updates the README text for what it changes.

The redesign milestones, before M26:

1. Split `choicesaves/gui.py` into modules with no change in behaviour.
2. `clam` theme, 900 × 560 window, games sidebar with every game's running state (C1 and C2 go), toolbar row and save folder row.
3. Selected backup panel: Label field (P2 goes), info line, buttons and hint line. Back up now without P1. C13 stays beside Restore… until step 4.
4. Own P3 with the pre-restore rule (C13 goes) and own P5.
5. Activity log replaces the status bar. P4 and P7 become log lines, own-action errors also log, and repeated errors log once.
6. Backup list: dates, chapter numbers, grey Auto rows, bold Live row, Show filter, Ctrl+L, selection after Delete.
7. Shortcuts, row right-click menu, double-click and Enter.
8. Shared text viewer with find and Jump to; P8 moves onto it and opens at once.
9. P8's Read from and `--all` options, and Stats for this backup…; close D06.
10. Edit stats: columns, change markers, `temp` notes, Reset, inline error, Ctrl+Enter.
11. Review of each milestone.

T80 split the steps into M29 (New main window, steps 1–7) and M30 (Stats and Edit stats windows, steps 8–10), each with its own review. M30 also has T100 (Try the new window with the user).

Later milestones:

- M26, T81 (Watch every game for auto backups): adds `· N new`, `⚠ Auto backup failed` and the title prefix to the sidebar, and names the game in each auto backup log line.
- M27, T86 (Current page window): builds N2 on the shared viewer, with the Current page… button, Ctrl+P, the row menu item and the spoiler warning.

## Left out

These ideas from the proposals are not in the design. Each could become a deferred item.

| Idea | From | Why not now |
|---|---|---|
| Menu bar | Claude | The buttons, row menu and shortcuts reach every action, and the row menu shows the shortcuts. |
| Sorting by column, text search, day shading, `…` for long labels | Claude, Gemini | 20 to 40 rows newest first, with the Show filter and the Label field, are easy to scan. |
| Reload when the window gets focus | Claude | Refresh and F5 cover W12; focus events fire often in Tk. |
| Banner when no backup holds the current saves | Claude | P3's line says so where it matters. |
| Notification banners, tooltips | Gemini | The log and sidebar show the same, and Tk has no tooltips. |
| Separate Activity window | ChatGPT | The log pane shows the same without opening anything. |
| One P6 group at a time, stat search, changed-only toggle | ChatGPT, Gemini | The columns show all 43 stats at once. |
| P8 zoom, command field, only-matching-lines, wrap toggle | Claude, Gemini | The window resizes, and the find bar covers search. |
| N2 "Follow newest backup" during play | Claude | Useful, but it adds state to N2; add it after T86 if wanted. |
| N2 more-lines button | ChatGPT, Gemini | The window shows the rest of the scene and scrolls. |
| `choice-saves page` command | Claude | T84 tests the reader directly; a command can come later. |
| Remembered window size, sash and filter; log file | Claude | Not needed for the brief's problems. |
| Amber for Running | Gemini | Green with the word `Running`; red stays for errors. |
