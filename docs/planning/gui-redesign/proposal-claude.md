# Proposal by Claude Opus 5.5

## Q1 Summary

New: a game sidebar shows every installed game with its running state and auto backup news (N1); the right pane shows the chosen game's backups, with a details panel under the list for the selected backup. The crowded button row splits: game actions above the list, backup actions in the details panel, and every action also in New: a menu bar, a right-click menu and a shortcut. New: the status bar becomes an activity log that keeps the whole session, so most message boxes go away and nothing is overwritten. Dialogs remain only where something is at stake, and the pre-restore choice moves into the Restore dialog. P6 gets columns, and P8 and N2 share one text viewer with search.

## Q2 Main window

New: default size 900 × 560, minimum 760 × 480 (today 720 × 380). The sidebar takes about 180 px; the extra height keeps about 13 rows visible above the details panel.

```
Window title: Choice Saves – Lords of Infinity
+--------------------------------------------------------------------------------------------------+
| Game  Backup  View  Help                                        (a)                              |
+-------------------------+------------------------------------------------------------------------+
| GAMES (b)               | Show: (All 10) (Kept 5) (Auto 5)         [Back up now]  [Stats…]       |
|                         |  (e)                                      (f)            (g)           |
| > Lords of Infinity     | +-(h)----------------------------------------------------------------+ |
|   Not running           | |      Date                Label              Chapter    Kind        | |
|                         | | Live Today 20:43:12                         Chapter 4  Auto        | |
|   Blood Money           | |      Today 20:40:12                         Chapter 4  Auto        | |
|   * Running · 2 new     |>|      Today 20:37:12                         Chapter 4  Auto        | |
|                         | |      Today 20:34:12                         Chapter 4  Auto        | |
|   Wayhaven Chronicles:  | |      Today 20:31:12                         Chapter 4  Auto        | |
|   Book One              | |      Yesterday 22:05:02  Council vote       Chapter 3  Manual      | |
|   ! Auto backup failed  | |      2026-12-12 19:45:31 before restoring … Chapter 3  Pre-restore | |
|                         | |      2026-12-12 19:40:10 More funds         Chapter 3  Edited      | |
|   Wayhaven Chronicles:  | |      2026-12-11 21:02:44 Before the duel    Chapter 3  Manual      | |
|   Book Two              | |      2026-12-10 20:14:05 Start of chapter 2 Chapter 2  Manual      | |
|   Not running           | |                                                                    | |
|                         | |                                                                    | |
|   Wayhaven Chronicles:  | |                                                                    | |
|   Book Three            | +--------------------------------------------------------------------+ |
|   Not running           | Label [                                                     ]  (i)     |
|-------------------------| 2026-12-14 20:37:12 · Chapter 4 · Auto, deleted after 8 more  (j)      |
| Save folder (c)         | [Restore…]  [Keep]  [Edit stats…]  [Current page…]     [Delete…]       |
|   ~/.local/share/Steam/ |  (k)         (l)     (m)            (n)                 (o)            |
|   userdata/12345678/    | Restore replaces the saves in the save folder with this     (p)        |
|   2169120/remote        | backup.                                                                |
| [Open state file] (d)   |                                                                        |
+-------------------------+------------------------------------------------------------------------+
| 19:58:40  Wayhaven Chronicles: Book One  Error: auto backup failed: <reason>                     |
| 20:41:07  Blood Money        Created auto backup 2026-12-14 20:41:07.                            |
| 20:43:12  Lords of Infinity  Created auto backup 2026-12-14 20:43:12.          (q)               |
+--------------------------------------------------------------------------------------------------+
```

`>` marks the selected game and row. `*` is a green dot and `!` a red warning sign; every state also has words.

| Tag | Control | From |
|---|---|---|
| a | New: menu bar | — |
| b | New: game sidebar with a status line per game | C1, C2, N1 |
| c | Save folder, wrapped, home as `~` | C4 |
| d | Open state file | C6 |
| e | New: Show filter with counts | — |
| f | Back up now | C8 |
| g | Stats… | C3 |
| h | Backup list | C7 |
| i | New: Label field | C10 |
| j | New: info line; for Auto it reads "deleted after 8 more auto backups unless you keep it" | — |
| k–o | Restore…, Keep, Edit stats…, Current page…, Delete… (set apart) | C12, C9, C11, N2, C14 |
| p | New: Restore hint line | C2 |
| q | New: activity log under a draggable sash | C15 |

Larger window: extra height goes to the list, extra width to the Label column; the sidebar and log keep their size unless the user drags the sash. New: size, position and sash are remembered.

## Q3 Control map

| ID | Where it goes |
|---|---|
| C1 | New: game sidebar (Q5); still opens on the last game. |
| C2 | New: sidebar status lines; for the shown game also the Restore hint line (Q7). |
| C3 | Above the list; Game menu; Ctrl+I. New: P8 opens at once and fills in. |
| C4 | New: bottom of the sidebar, wrapped. |
| C5 | New: Game ▸ Reload backups, F5, and automatic reload when the window gets focus. Button removed. |
| C6 | New: "Open state file" under the save folder; Ctrl+O. |
| C7 | Right pane (Q6). |
| C8 | Above the list. New: no P1; the backup is taken at once and its Label field gets focus. |
| C9 | Details panel; Ctrl+K. Auto only, as today. |
| C10 | New: Label field (F2); Enter or leaving the field saves, Escape undoes. |
| C11 | Details panel; Ctrl+E. |
| C12 | First details button; Ctrl+R. New: Enter or double-click on a row. |
| C13 | New: inside P3, with a default per restore (Q7). |
| C14 | Right end of the details panel. New: Delete key. |
| C15 | New: activity log (Q11). |
| P1, P2 | Removed: label typed in the Label field. |
| P3 | New: own dialog with the pre-restore check box and Restore/Cancel buttons. |
| P4 | New: a log line; the restored row shows Live. |
| P5 | New: own dialog with Delete/Cancel; Cancel has focus. |
| P6 | New: columns and info line (Q8). |
| P7 | New: a log line; the new Edited backup is selected. |
| P8 | New: shared text viewer with search, plus N3 (Q9). |
| P9 | New: red log lines; Restore failed stays a box; Edit not saved shows in P6, Cannot show stats in P8. |
| P10 | Unchanged. |

## Q4 Workflows

Clicks or keys, not typing; a double-click counts as 2.

| ID | New steps | Today → new |
|---|---|---|
| W1 | Back up now (Ctrl+B). Optionally type a label in the focused field, Enter. | 2 → 1 |
| W2 | Start any game while the window is open, whichever game it shows. | 0 → 0 |
| W3 | Select the Auto row, Keep (Ctrl+K). | 2 → 2 |
| W4 | Quit the game. Select and press Enter, or double-click. P3 has the box set; Restore. | 5 → 3 |
| W5 | Select, Edit stats… (Ctrl+E), edit, label, Save as new backup (Ctrl+Enter). The new backup is selected: Restore…, Restore. | 9 → 5 |
| W6 | Select, click the Label field (F2), edit, Enter. | 3 → 3 |
| W7 | Select, Delete… (Delete key), Delete (Alt+D). New: selection moves to the next row. | 3 → 3 |
| W8 | Quit the game, Ctrl+O, edit and save, return. New: the window reloads; a banner says no backup holds the current saves; Back up now. | 3 → 2 |
| W9 | Stats… (Ctrl+I); Ctrl+F searches. | 1 → 1 |
| W10 | Click the game, or Ctrl+1 to Ctrl+5. | 2 → 1 |
| W11 | The Live row is bold, "Live" in the first column. New: Ctrl+L selects it. | scan → 1 |
| W12 | F5. New: also automatic on focus. | 1 → 1 or 0 |

## Q5 Games

The sidebar lists installed games in config order; pick one by click, Up/Down, or Ctrl+1 to Ctrl+5. Names wrap, so the three Wayhaven books never cut off to the same text. Each status line follows the 2-second running check:

- "Not running" (grey) or "● Running" (green).
- New: "· 2 new" when auto backups arrived while another game was shown; cleared when shown.
- "⚠ Auto backup failed" or "⚠ Cannot tell if running" (red); the second blocks that game's Restore, as today.

The shown game's list updates live; others load when shown. New: a failure flag stays until a later auto backup of that game succeeds or the user shows it. While another game is flagged, the window title starts with "⚠ ", visible in the taskbar while the game covers the window.

## Q6 Backup list

- **Columns**: Live, Date, Label (stretches), Chapter, Kind: today's order with Live at the front. Newest first; New: click a header to sort.
- **Date**: New: "Today 20:43:12", "Yesterday 22:05:02", older "2026-12-12 19:45:31". Seconds stay because Pre-restore labels quote them.
- **Days**: New: alternate days get alternating light shading, grouping by day without spending rows on headings.
- **Label**: New: shortened with "…" instead of cut off; full text in the Label field.
- **Chapter**: New: "chapter4" and "4" show as "Chapter 4"; other values (scene names) as they are, under a "Scene" header.
- **Kind**: same words. New: Auto rows grey, so Manual, Edited and Pre-restore stand out.
- **Live**: "Live" in the first column, row bold. New: when no backup is Live and the game is not running, a banner above the list says "The current saves are not in any backup. Back up now (Ctrl+B) keeps them."
- **Filter**: New: All, Kept or Auto with counts. Kept means the kinds the app never deletes, matching the Keep button. Remembered.
- New: selection and scroll position survive auto backups and reloads.

## Q7 Restore

New: the pre-restore choice moves into P3, beside the facts that decide it:

```
Restore backup
+------------------------------------------------------------------------+
|                                                                        |
|  (!)  Replace the saves of Lords of Infinity with this backup?         |
|                                                                        |
|       2026-12-11 21:02:44 – Before the duel                            |
|       Manual · Chapter 3                                               |
|                                                                        |
|       Save folder: ~/.local/share/Steam/userdata/12345678/2169120/     |
|       remote                                                           |
|                                                                        |
|       The current saves are only in an auto backup                     |
|       (2026-12-14 20:43:12), which the app deletes after 10 more       |
|       auto backups.                                                    |
|                                                                        |
|       [x] Back up the current saves first (Pre-restore backup)         |
|                                                                        |
|                                        [ Restore ]  [ Cancel ]         |
|                                                                        |
+------------------------------------------------------------------------+
```

New: the box is ticked unless a kept backup (Manual, Edited or Pre-restore) already holds the current saves. The line above it names the case: "already in the kept backup <date – label>" (unticked), "only in an auto backup (<date>), which the app deletes after N more" (ticked), or "not in any backup" (ticked). Restore has focus; Escape cancels.

New: the hint line under the details buttons always explains Restore:

- Blocked, red, Restore… disabled: "Blocked: Lords of Infinity is running. Quit the game to restore." or "Blocked: cannot tell whether Lords of Infinity is running: <error>."
- Allowed: "Restore replaces the saves in the save folder with this backup.", or for the Live row "This backup is live: the save folder already holds these files.", or for an Edited row "Restore this backup to use the edited stats in the game."

New: Enter, double-click or Ctrl+R on a blocked backup log "Restore blocked: …" rather than doing nothing silently.

## Q8 Edit stats

```
Edit stats – Lords of Infinity
+--------------------------------------------------------------------------------------------------+
| Backup: 2026-12-11 21:02:44 – Before the duel (chapter 3)                                        |
| Values are from 'state', the save the game loads. A changed stat is written to 'state'           |
| and 'statetemp'. The original backup is not changed.                                             |
|                                                                                                  |
| ATTRIBUTES                      INFLUENCE                       RELATIONS (cont.)                |
| Charisma       [   26] *        Club           [   57]          Emile d'al Ha… [   28]           |
| Current Funds… [ 6000] was 1500 Grenadier Squ… [   64]          Johannes d'al… [   35]           |
| Health         [   40]          Royal Tierran… [   45]          Katarina d'al… [   42]           |
| Intellect      [   47]          Royalist Fact… [   78]          Louis-Auguste… [   49]           |
| Reputation     [   54]          Wulframite Fa… [   25]          Marcus d'al H… [   56]           |
| Soldiering     [   61]                                          Ouais Jeanne … [   63]           |
|                                 PERSONALITY                     Victor d'al R… [   70]           |
| ESTATE                          Idealism / Cy… [   32]          William d'al … [   77]           |
| Contentment    [   68]          Ruthlessness … [   39]          Winthrop d'al… [   24]           |
| Prosperity     [   75]                                                                           |
| Respectability [   22]          RELATIONS                       SECOND SQUADRON                  |
|                                 Caius d'al Ca… [   46]          Discipline     [   31]           |
| FIRST SQUADRON                  Cassius vam H… [   53]          Loyalty        [   38]           |
| Discipline     [   29]          Cedric Lewes   [   60]          …                                |
| Loyalty        [   36]          Daniel d'al L… [   67]                                           |
| Morale         [   43]          Edmund Garing  [   74]          (8th group …)                    |
| Strength       [   50]          Eleanora d'al… [   21]                                           |
|                                                                                                  |
| Charisma: 0 to 100. * statetemp: 29 (the current page changes this stat again                    |
| when it replays).                                                                                |
+--------------------------------------------------------------------------------------------------+
| Label for the new backup [More funds again                       ]   1 changed                   |
|                                        [Reset]  [Save as new backup]  [Cancel]                   |
+--------------------------------------------------------------------------------------------------+
```

Names are shortened only in this wireframe.

- New: stats flow like newspaper columns in config order. A group continuing in the next column repeats its heading with "(cont.)"; a heading never sits alone at a column's foot. The window uses the fewest columns that fit 80 % of the screen height: one for 15 stats, three for 43. Without groups, no headings. On a small screen the area scrolls.
- New: the statetemp note shrinks to `*` after the box; the info line shows the full note, the config range and any lock reason for the focused stat.
- New: a changed stat gets a bold name and "was 1500"; a change count and Reset sit by the label.
- New: Ctrl+Enter saves; Escape asks only if something changed. Edit not saved shows in red above the buttons, keeping the user's values.

## Q9 Stats window

```
Stats – Test Game
+--------------------------------------------------------------------------------------------------+
| Read [Live saves                              v]   [x] Show text and true/false stats            |
| Command  choice-saves stats testgame --all            Jump to [Stat table       v]  [Rebuild]    |
+--------------------------------------------------------------------------------------------------+
| Test Game (testgame)                                                                          ^  |
| Game files: ~/.local/share/Steam/steamapps/common/Test Game/scenes (8 scenes, 5 played)       |  |
| Save:       ~/.local/share/Steam/userdata/12345678/999/remote (storePStestgamePS: state, stat |  |
| Declared:   17 stats: 14 numeric, 1 text, 2 true/false (--all shows text and true/false)      |  |
|                                                                                               |  |
| Stat          Screen                     Start  State  Temp  Suggested  Config    Marks       |  |
| chapter       Chapter (text)                 0      2        0 to 3     -                     |  |
| forceful      Forceful (percent)            20     20        0 to 100   0 to 100              |  |
| devious       Devious (percent)             20     20        0 to 100   0 to 100              |  |
| MYSTICAL      Mystical / Mundane (pair)     20     35    41  0 to 100   0 to 100              |  |
| mood          Happy / Sad (pair)            50      -        0 to 100   -         amount      |  |
| …                                                                                             v  |
| <                                                                                           >    |
+--------------------------------------------------------------------------------------------------+
| Find [mystical            ]  [Previous] [Next]  1 of 3   [ ] Match case                          |
|                                                          [ ] Only matching lines                 |
+--------------------------------------------------------------------------------------------------+
```

Capitals mark highlighted text in these wireframes.

- New: P8 opens at once with "Building stats for <game>…" and fills in; errors show in the text area with Rebuild. New: one window per game.
- Text as the command prints it: fixed width, unwrapped, selectable.
- New: find bar (Ctrl+F, Enter, Shift+Enter), all matches highlighted and counted; "Only matching lines" works like grep.
- New: Jump to lists sections, taken from lines at column 0 after a blank line.
- New: Ctrl+plus/minus/0 zoom, so 198-character lines can fit.
- N3: Read picks Live saves or any backup (`--save-dir`); a check box adds `--all`; changes rebuild in the background. New: the Command field shows the equivalent command for the terminal. New: "Stats for this backup…" in the row's right-click menu.

## Q10 Current page window

Opens from Current page…, the Backup menu, the row's right-click menu or Ctrl+P, for the selected backup. One window per game; opening it again switches its backup and raises it.

A spoiler cover hides the content each time the window opens:

```
Current page – Test Game
+------------------------------------------------------------------------------+
|                                                                              |
|   Spoiler warning                                                            |
|                                                                              |
|   This window shows the game's own code, from the page this save is on       |
|   to the end of its scene. The code can reveal choices you have not          |
|   seen yet, the stats they check and what they lead to.                      |
|                                                                              |
|   [ ] Don't warn me again for Test Game                                      |
|                                                                              |
|                                          [Show the code]  [Close]            |
|                                                                              |
+------------------------------------------------------------------------------+
```

It does not return while the window stays open. "Don't warn me again" is stored per game; New: View ▸ "Warn before showing game code" turns it back on.

```
Current page – Test Game
+--------------------------------------------------------------------------------------------------+
| Backup [Today 20:43:12 · Auto                v]   [x] Follow newest backup                       |
| Scene 1-intro, line 6 to the end of the scene                                                    |
+------------------------------------------------------------------+-------------------------------+
|                                                                  | Values in this save           |
|  6  *choice                                                      |                               |
|  7      #Push through.                                           | Variable   Value  Lines       |
|  8          *set forceful %+20                                   | forceful   20     8           |
|  9          *set TRUST +1                                        |>trust      0      9 11 13     |
| 10          *goto next                                           | otavia     20     12          |
|>11      *selectable_if (TRUST >= 1) #Ask Otavia.                 | rival      2      15 16       |
| 12          *set otavia %+15                                     |                               |
| 13          *set TRUST -1                                        |                               |
| 14          *goto next                                           |                               |
| 15      *disable_reuse *if (rival > 0) #Mock the rival.          |                               |
| 16          *set rival -1                                        |                               |
| 17          *goto next                                           |                               |
| …                                                                |                               |
+------------------------------------------------------------------+-------------------------------+
| Line 11 uses: trust 0                                                                            |
| Find [              ]  [Previous] [Next]   [ ] Match case   [ ] Only matching lines              |
+--------------------------------------------------------------------------------------------------+
```

- **Lines**: from the save's line to the end of the scene, the save's line at the top, with the scene's line numbers. Running to the end lets the user follow `*goto` targets.
- **Values**: the side list shows each variable the lines use, in order of first use, with its `state` value and lines. Names in the code are coloured; selecting a variable highlights its uses; clicking a line shows "Line 11 uses: trust 0". The window does not evaluate conditions.
- New: "Follow newest backup" switches to each new backup of the game, so during play it shows the current page seconds after each page turn. Ticked when opened on the newest backup.
- Find, zoom and copy as in P8.

## Q11 Feedback

Stays a dialog: P3 and P5; Restore failed (the folder may be half restored and the user must know before starting the game); P10. The N2 warning is a cover inside its window.

Moves into the window, New:

- Every result and error is a log line with time, game and full message, wrapped. Errors are red and start "Error:". The log keeps the session, autoscrolls unless the user scrolled up, and offers Copy and Clear.
- P4 becomes "Restored … and checked every file. Written: 2, removed: 0, already identical: 1. Previous saves: <Pre-restore backup>."
- P7 becomes "Created Edited backup …: Current Funds (Crown) 1500 → 6000. Restore it to use it in the game."
- P9 becomes log lines; Restore blocked also uses the hint line.

Games not shown: auto backups appear as "· 2 new" and log lines; failures as a red status, a red log line and the "⚠ " title prefix (Q5).

## Q12 Keyboard and mouse

All New.

| Key | Action |
|---|---|
| Ctrl+B | Back up now |
| Enter, Ctrl+R | Restore… |
| Ctrl+K / F2 / Ctrl+E / Ctrl+P | Keep / Edit label / Edit stats… / Current page… |
| Delete | Delete… |
| Ctrl+L | Select the Live backup |
| Ctrl+I / Ctrl+O | Stats… / Open state file |
| F5 | Reload backups; in P8 and N2 rebuild |
| Ctrl+1 … Ctrl+5 | Show game 1 to 5 |
| Shift+F10, Menu key | Row's right-click menu |
| Ctrl+Q | Quit |
| Escape | Undo label edit; close P6, P8, N2 or a dialog |
| Ctrl+F, Enter, Shift+Enter | Find, next, previous (P8, N2) |
| Ctrl+plus/minus/0 | Text size (P8, N2) |
| Ctrl+Enter | Save as new backup (P6) |

Mouse: double-click a row to restore (via P3). Right-click a row for Restore…, Keep, Edit label, Edit stats…, Current page…, Stats for this backup…, Delete…; a game for Show, Back up now, Stats…, Open state file; the log for Copy and Clear.

Tab order: games, Open state file, filter, Back up now, Stats…, list, Label, Restore…, Keep, Edit stats…, Current page…, Delete…, log. The list has focus at start.

## Q13 Tkinter

| Part | Widgets |
|---|---|
| Menus | `tk.Menu`; `tk_popup` for right-click; accelerators also bound on the root |
| Layout | vertical `ttk.Panedwindow` (main over log), `grid` |
| Sidebar | `ttk.Frame` per game with two `ttk.Label`s (`wraplength`); path in a read-only `ttk.Entry` |
| Filter | `ttk.Radiobutton`s, style `Toolbutton` |
| List | `ttk.Treeview`, column `#0` for Live, row tags `live`, `auto`, `dayA`/`dayB` |
| Details | `ttk.Entry`, `ttk.Label`, `ttk.Button` |
| Log | disabled `tk.Text` with tags |
| P3, P5 | `tk.Toplevel` with `transient`, `grab_set`, `wait_window` |
| P6 | `ttk.Spinbox` with `validatecommand`; `tk.Canvas` scroll fallback |
| P8, N2 | New: shared viewer: `tk.Text` (`TkFixedFont`, `wrap="none"`), `ttk.Scrollbar`s, find bar, `Text.search` with `count` |
| N2 values | `ttk.Treeview` in a horizontal `ttk.Panedwindow` |
| Background | `threading.Thread` + `queue.Queue`, polled with `after` |

Hard in Tkinter:

- Treeview styles rows, not cells, and clips without "…": shorten labels with `tkinter.font.Font.measure` on resize. Save and restore selection and `yview` around reloads. Some 8.6 builds (8.6.9) ignore tag colours until the `Treeview` style map is fixed.
- `tkinter.messagebox` cannot rename Yes and No, hence own P3 and P5.
- The hand-made sidebar needs its own focus, selected style and arrow keys.
- No tooltips, and disabled ttk buttons get no events: the info and hint lines replace both.
- N1 copying on the Tk thread would freeze the window: copy in one worker thread, one game at a time; only the main thread touches widgets.
- A disabled Text allows mouse selection only; bind Ctrl+A and Ctrl+C.
- New: the window file will pass 2,000 lines; split it into main window, dialogs, viewer, edit stats and current page modules.

## Q14 Build order

1. New: menu bar, shortcuts, right-click menu, double-click.
2. New: activity log replaces C15.
3. P4, P7 and P9 boxes into the log (Restore failed and P10 stay).
4. List display: Live first, dates, chapter names, grey Auto, bold Live, day shading, sorting, shortening.
5. New: details panel with info line and Label field (P2 goes); buttons move there. C13 stays beside Restore… for now.
6. New: own P3 with the check box rule (C13 goes) and own P5; hint line.
7. Back up now without P1. New: no-Live banner, reload on focus, Ctrl+L.
8. New: Show filter.
9. New: sidebar replaces C1 with running states; save folder and Open state file move into it.
10. N1: watcher for every game in a worker thread; log lines name the game.
11. Sidebar news: new counts, failure flags, title prefix.
12. New: shared text viewer; P8 moves onto it, opening at once.
13. N3 options, Command field, "Stats for this backup…".
14. P6: columns, info line, change markers, Reset, inline error.
15. N2 logic as a module. New: a `choice-saves page <game>` command printing the page text, so the logic is tested without the window.
16. N2 window: spoiler cover, values list, line info.
17. N2: Follow newest backup.
18. New: remember sizes, sash, filter and zoom; Help ▸ Keyboard shortcuts.

## Q15 Trade-offs

Gives up or makes harder:

- A larger minimum window (760 × 480) takes more room beside the game; the sidebar costs width even with one game installed.
- Back up now no longer asks for a label, so unlabelled backups get likelier.
- Results no longer stop the user; one who looks away may miss one, though the log keeps it.
- Double-click restores (P3 still confirms); some users expect it to rename.
- Leaving the Label field saves the edit.
- N2 shows more than one page, so it can spoil more.
- The window code roughly triples and gains threads and own dialogs.

Choices where the brief is open: sidebar over tabs or drop-down; the check box rule in Q7 instead of "off at every start"; relative dates for today and yesterday only; a filter instead of grouping rows; N2 to the end of the scene with `state` values and no evaluation; spoiler cover per opening with an undoable per-game opt-out; N3 included; a session-only log.

Principle: each report window shows text a command can print, P8 for `stats` and N2 for the New `page` command, with parsing in modules the CLI shares. Left out to keep the window to its job: backup search, desktop notifications, a log file, and evaluating ChoiceScript.

Questions for the user:

1. Do you dock the window in a narrow column? If so, a collapsible sidebar may be worth it.
2. Should the check box follow the Q7 rule or stay off at every start?
3. Should double-click restore or edit the label?
4. Should N2 stop at the next `*page_break` instead of the scene's end?
5. Do you want the `choice-saves page` command?
6. Should the log also go to a file?
