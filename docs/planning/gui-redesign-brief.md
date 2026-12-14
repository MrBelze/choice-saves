# GUI redesign brief

Status: approved by the user on 2026-12-14, for T77 (Write the redesign brief). The text below the line goes unchanged to Claude, ChatGPT and Gemini for T78 (Collect three design proposals).

To give the brief to a model:

1. Start a new chat with no other context. Claude's chat must not see this repo's plan.
2. Attach the 11 PNG files in `docs/planning/gui-redesign/current-window/`.
3. Paste everything below the line.
4. Save the answer unedited in `docs/planning/gui-redesign/`, for example as `proposal-chatgpt.md`.

The screenshots come from the code at `009ac3d`, run with made-up saves and backups and a fake Steam account ID, and with the home folder shown as `/home/player`. No real paths, account IDs or saves are in them. The Stats window shows the made-up test game from `tests/fixtures/`.

---

# Brief: redesign the Choice Saves window

## Your task

Propose a new design for the window of Choice Saves, a small desktop app for Linux. Two other AI models get this same brief. The user's coding agent will compare the three proposals, pick one or merge them, and then build the result in Tkinter in small steps.

The user wants a new look and smoother workflows, with room for the three new features in "New features". The design may change everything the user sees: layout, wording, dialogs and how each action is reached. It does not change what the app does to files.

Answer every question in "Questions to answer", in the format in "Format of your answer". Do not ask questions first. Where this brief leaves something open, choose, and list the choice under Q15.

## The app

Choice Saves backs up, restores and edits saves for ChoiceScript games installed through Steam on Linux. ChoiceScript games are interactive novels: the player reads a page of text, picks an option, and the game changes stats such as `charisma` or `wealth`. The app supports five games: Blood Money, Lords of Infinity, and Wayhaven Chronicles Books One, Two and Three. It is a personal tool, shared as open source, with one user on one PC. It has no accounts and no network access.

The window is often open next to the game while the user plays, so it can take auto backups.

Sizes in real use:

- About 20 to 40 backups per game.
- 15 to 43 editable stats per game, in 0 to 8 groups.
- Stats reports of 71 to 1,792 lines, up to 198 characters wide.

## Words used in this brief

| Word | Meaning |
|---|---|
| Game | One supported game. Only installed games are shown. |
| Save folder | The folder where Steam keeps the game's save files. "Live saves" are the files in it now. |
| `state` | The save file the game loads on start. Other files in the save folder include `statetemp`, the game's copy for its stats screen, and chapter checkpoints. |
| Backup | A copy of the whole save folder kept by the app, with a date, an optional label and a kind. |
| Kind | Manual (made with Back up now or kept with Keep), Auto (taken while the game runs), Pre-restore (taken just before a restore, if asked for) or Edited (made by Edit stats). |
| Chapter | The value of the game's chapter stat in the backup, or its scene name for games without one, such as `chapter4`. |
| Live | The backup holds exactly the files in the save folder now. |
| Scene, line | A game is a set of text files called scenes. A save records the scene and line the player is on. |

Auto backups work like this: while the game runs, the app reads the save folder every 2 seconds. It makes an Auto backup when the folder has changed and then stays the same for one check, and at once when the game quits. It skips files that a backup already holds. It keeps the newest 10 Auto backups per game and deletes older ones; it never deletes other kinds by itself.

## Screenshots

The screenshots show window contents without the title bar. Lords of Infinity is shown because it has the most stats.

| File | Window title | Shows |
|---|---|---|
| `01-main.png` | Choice Saves | Main window, game not running, newest Auto backup selected |
| `02-main-game-running.png` | Choice Saves | Main window while the game runs: red state text, Restore disabled |
| `03-back-up-now.png` | Back up now | P1 |
| `04-rename.png` | Rename backup | P2 |
| `05-restore-confirm.png` | Restore backup | P3 |
| `06-restored.png` | Restored | P4 |
| `07-main-after-restore.png` | Choice Saves | Main window after a restore: the restored backup is Live, a Pre-restore backup is new, the status text is cut off |
| `08-delete-confirm.png` | Delete backup | P5 |
| `09-edit-stats.png` | Edit stats – Lords of Infinity | P6 with 43 stats in 8 groups (scrolled to the top) |
| `10-edited-backup-created.png` | Edited backup created | P7 |
| `11-stats-window.png` | Stats – Test Game | P8 for a small test game |

## Current window: every control

Main window (screenshots 01, 02 and 07):

| ID | Control | What it does |
|---|---|---|
| C1 | Game drop-down | Lists the installed games. Picking one shows its backups, and the app opens on it next time. |
| C2 | Running state text | Green "<game> is not running", red "<game> is running – restore is blocked", or red "Restore blocked: <error>" when the check fails. Checked every 2 seconds. |
| C3 | Stats… | Builds the stats report in the background, with "Building stats for <game>…" in the status bar, then opens P8. |
| C4 | Save folder path | Shows the game's save folder. |
| C5 | Refresh | Reads the backup list from disk again. |
| C6 | Open save file | Opens the live `state` file in the desktop's default app, for hand edits that Edit stats does not cover. |
| C7 | Backup list | One row per backup, newest first. Columns: Date, Label, Chapter, Kind, Live ("Yes" or empty). One row can be selected. |
| C8 | Back up now | Asks for a label (P1), then backs up the save folder. |
| C9 | Keep | Turns the selected Auto backup into a Manual one, so it is never deleted by the app. Enabled only for Auto backups. |
| C10 | Rename… | Changes the selected backup's label (P2). |
| C11 | Edit stats… | Opens P6 for the selected backup. |
| C12 | Restore… | Makes the save folder match the selected backup, after P3. Disabled while the game runs or when the running check fails. |
| C13 | Back up current saves first | Check box for C12: take a Pre-restore backup before restoring. Off at every start. |
| C14 | Delete… | Deletes the selected backup after P5. |
| C15 | Status bar | One line with the result of the last action, including auto backups ("Created auto backup …") and their errors ("Auto backup failed: …"). The next message replaces it. |

Popup windows and dialogs:

| ID | Title | What it does |
|---|---|---|
| P1 | Back up now | Asks for an optional label. |
| P2 | Rename backup | Asks for a new label; blank clears it. |
| P3 | Restore backup | Yes/No: names the save folder and the backup, and says whether a Pre-restore backup is taken first. |
| P4 | Restored | Says how many files were written, removed or already the same, and names the Pre-restore backup if one was taken. |
| P5 | Delete backup | Yes/No: names the backup and says it cannot be undone. |
| P6 | Edit stats – <game> | One number box per stat in the game's config, under group headings. A typed number outside the config's min and max is set to the nearest limit. A grey note shows when `statetemp` holds a different value, and a stat that cannot be edited is disabled with the reason. Then "Label for the new backup", and Save as new backup or Cancel. The original backup never changes. |
| P7 | Edited backup created | Lists each changed stat as old → new and says to restore the new backup to use it. |
| P8 | Stats – <game> | Read-only, scrolling, fixed-width text, the same as the command `choice-saves stats <game>` prints: a table of every numeric stat with its start value, save values and suggested limits, then checks and warnings. Escape closes it. |
| P9 | Error message boxes | No screenshot. Titles: Backup failed, Keep failed, Rename failed, Cannot edit this backup, Restore blocked, Restore failed, Cannot open save file, Delete failed, Cannot show stats for <game>, Edit not saved. |
| P10 | Startup errors | No screenshot. "Cannot load game configs" and "None of the supported games is installed on this PC". The app closes after them. |

## Workflows

| ID | Workflow | Steps today |
|---|---|---|
| W1 | Back up now | C8, type an optional label in P1, OK. The new backup is selected and C15 confirms. |
| W2 | Auto backups while playing | Start the game with the window open and showing that game. Auto backups appear in C7 as the user plays and when the game quits. |
| W3 | Keep an Auto backup | Select it in C7, C9. Works while the game runs. |
| W4 | Restore | Quit the game. Select the backup, tick C13 to keep the current saves, C12, Yes in P3, read P4. Start the game; it loads the restored save. |
| W5 | Edit stats | Select a backup, C11, change values in P6, type a label, Save as new backup, read P7. Then W4 with the new Edited backup. |
| W6 | Rename | Select a backup, C10, edit the label in P2, OK. |
| W7 | Delete | Select a backup, C14, Yes in P5. |
| W8 | Hand edit | Quit the game, C6, edit and save in the editor, then W1 to keep the result. |
| W9 | Stats report | C3, wait for P8, scroll. |
| W10 | Switch game | Pick another game in C1. |
| W11 | Find the backup of the current saves | Look for "Yes" in the Live column. |
| W12 | Reload the list | C5, after backup folders were changed outside the app. |

## New features

These are planned for the next version, and the design must place them.

### N1 Watch every game

Today the window watches only the game it shows, so switching games while one runs can lose that game's last auto backup. In the next version the app takes auto backups for every installed game while the window is open, whichever game it shows. Restore still works on one game at a time and stays blocked while that game runs.

The design must show what happens to games the window does not show: which game is running, its new Auto backups, and any failure.

### N2 Current page window

A window that shows the page a backup's save is on, as the game's ChoiceScript code: the lines of the save's scene starting at the save's line, with the save's value of each variable those lines use. It lets the user see the stat checks behind the current choice. It can reveal later choices and their outcomes, so it opens only after a spoiler warning that the user accepts.

An example from the made-up test game, with made-up values:

```
Scene 1-intro, line 6

 6  *choice
 7      #Push through.
 8          *set forceful %+20
 9          *set trust +1
10          *goto next
11      *selectable_if (trust >= 1) #Ask Otavia.
12          *set otavia %+15
13          *set trust -1
14          *goto next
15      *disable_reuse *if (rival > 0) #Mock the rival.
16          *set rival -1
17          *goto next

Values in this save: forceful 20, trust 0, otavia 20, rival 2
```

Here the values show that "Ask Otavia" cannot be picked, because `trust` is 0. How many lines to show, and how to show the values, is open.

### N3 Stats window options (optional)

The stats report names command-line options that the window cannot set, such as `--all` (show text and true/false stats too) and `--save-dir` (read another save folder, for example a backup's). A design may give P8 its own options, such as "Show text and true/false stats" or "Read the selected backup". The report text stays the same as the command prints.

## Constraints

- Python 3.12 and Tkinter 8.6 with ttk, standard library only. The app runs from a cloned folder with no install step, so it cannot add packages.
- Linux desktop. The window opens at 720 × 380 pixels today; propose a new minimum if the design needs one.
- The window code is one file of about 760 lines that calls the save logic in other modules. The save logic, the backup format and the auto backup rules stay as they are.
- These safety rules stay:
  - Restore is blocked while the game runs or when the running check fails.
  - Restore and Delete ask for confirmation.
  - Edit stats never changes the backup it reads; it makes a new Edited backup.
  - The app deletes backups without asking only to keep the newest 10 Auto backups.

## Problems seen in the current window

1. The button row holds seven controls and fills the minimum width. C13, which belongs to Restore, sits between Restore… and Delete….
2. Long labels and status messages are cut off at the window edge (screenshot 07).
3. The Chapter column shows the raw value of the game's chapter stat, such as `chapter4`.
4. The main window has no keyboard shortcuts, double-click action or right-click menu.
5. P6 lists up to 43 stats in one scrolling column, which fills most of the screen height.
6. P8 shows up to 1,792 lines of plain text, up to 198 characters wide, with no search.
7. Most results, and auto backup errors, show only in the one-line status bar, and the next message replaces them. Other errors open message boxes.
8. The window shows one game at a time, picked from a drop-down.

## Questions to answer

1. **Summary**: the design's main idea in at most five sentences.
2. **Main window**: a wireframe at the default size with every control labeled, and what changes when the window is larger.
3. **Control map**: a table with one row for each of C1 to C15 and P1 to P10: where it goes in the new design, or why it goes away.
4. **Workflows**: for each of W1 to W12, the steps in the new design and the number of clicks or keys.
5. **Games**: how the user picks a game, and how the window shows each game's running state and auto backups now that every game is watched (N1).
6. **Backup list**: the columns, order, grouping or filters; how kind, label, chapter and Live show; how a list of 40 backups stays easy to scan.
7. **Restore**: where the pre-restore choice goes, and how the window shows and explains that Restore is blocked.
8. **Edit stats**: the layout for 15 to 43 stats in up to 8 groups, and how the `statetemp` note shows.
9. **Stats window**: the layout, and the options if you include N3.
10. **Current page window** (N2): where it opens from, the spoiler warning text and whether it shows every time, and a wireframe.
11. **Feedback**: what stays a message box, what moves into the window, and how the user learns of an auto backup or a failure for a game the window does not show.
12. **Keyboard and mouse**: shortcuts, double-click, right-click menus and tab order.
13. **Tkinter**: the Tk 8.6 or ttk widgets for each part, and anything that is hard to do in Tkinter.
14. **Build order**: the changes in the order to build them. Each one is small enough for one coding task and leaves the app working.
15. **Trade-offs**: what the design gives up or makes harder, the choices you made where this brief leaves things open, and questions for the user.

## Format of your answer

- Markdown. The first line is `# Proposal by <model name and version>`.
- One `##` heading per question, numbered and named as in the list, for example `## Q1 Summary`.
- Wireframes as plain text in code blocks, at most 100 characters wide.
- Refer to current controls, popups, workflows and new features by their IDs, such as C12, P3, W4 or N1.
- Start anything that is not in the current app or in N1 to N3 with "New:", so it stands out.
- At most about 3,000 words, not counting wireframes.
- No code.
