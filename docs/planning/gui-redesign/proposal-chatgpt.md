# **Proposal by GPT-6.2**

## **Q1 Summary**

Replace the game drop-down with a persistent game sidebar and make the backup history the main workspace. Separate game-level actions from actions that operate on a selected backup, with Restore remaining prominent. New: Introduce an activity history that preserves action results and makes background failures visible across games. Reorganize the stat editor around groups and give the stats report searchable, independently scrollable content. Retain a compact, native desktop appearance using standard ttk widgets rather than attempting to imitate a web application.

## **Q2 Main window**

**New: Default size: 940 × 500 pixels. Minimum size: 760 × 420 pixels.**

The design has three main areas: a game sidebar, a backup workspace and a shared status area.

```
+---------------------+--------------------------------------------------------------------------+
| CHOICE SAVES        | Lords of Infinity                                                        |
|                     | Not running · Restore available                                          |
| GAMES               |                                                                          |
|                     | [Back up now...] [Stats...] [Refresh]                                    |
|   Blood Money       |                                                                          |
|   Stopped           | Save folder: [/home/player/.../2169120/remote       ] [Open save file]   |
|                     |                                                                          |
| > Lords of Infinity | BACKUPS (10)                  [All kinds v] [Find live]                  |
|   Stopped           | +---------------------+---------------------+----------+------------+----+|
|                     | | Date                | Label               | Chapter  | Kind       |Live||
|   Wayhaven Book 1   | +---------------------+---------------------+----------+------------+----+|
|   Running · 2 new   | | 2026-12-14 20:43:12 |                     | 4        | Auto       |Yes ||
|                     | | 2026-12-14 20:40:12 |                     | 4        | Auto       |    ||
|   Wayhaven Book 2   | | 2026-12-14 20:37:12 |                     | 4        | Auto       |    ||
|   Stopped           | | 2026-12-14 20:34:12 |                     | 4        | Auto       |    ||
|                     | | 2026-12-13 22:05:02 | Council vote        | 3        | Manual     |    ||
|   Wayhaven Book 3   | | 2026-12-12 19:45:31 | before restoring... | 3        | Pre-restore|    ||
|   Backup failed (!) | | 2026-12-12 19:40:10 | More funds          | 3        | Edited     |    ||
|                     | | 2026-12-11 21:02:44 | Before the duel     | 3        | Manual     |    ||
|                     | +---------------------+---------------------+----------+------------+----+|
|                     |                                                                          |
|                     | SELECTED: 2026-12-11 21:02:44 · Manual · Chapter 3                        |
|                     | Before the duel                                                          |
|                     |                                                                          |
|                     | [Restore...] [Edit stats...] [Current page...] [Keep] [More v]           |
+---------------------+--------------------------------------------------------------------------+
| Restored Before the duel.                                      [Activity · 1 failure]          |
+------------------------------------------------------------------------------------------------+
```

The wireframe shows the available controls, not exact pixel proportions.

- **Game sidebar:** C1, running states from C2, and background activity from N1.
- **Game toolbar:** C8, C3 and C5, followed by C4 and C6.
- **Backup workspace:** C7, with New: kind filtering, Find live and a selected-backup detail area.
- **Selection actions:** C12, C11, N2, C9 and New: More menu containing C10 and C14.
- **Status area:** C15 and New: Activity.

The selected-backup detail area displays the complete label, wrapping longer text within a bounded, scrollable area. The save folder is a read-only, selectable entry so the entire path remains accessible.

When the window grows, the backup table gains most of the additional space. The sidebar, toolbar and selected-backup actions retain their positions. At minimum size, the table shows fewer rows rather than hiding controls.

New: Use consistent spacing, restrained status colors, native fonts and clearer visual hierarchy. Support the desktop's available ttk theme without introducing a custom theme engine.

## **Q3 Control map**

| ID  | Proposed location or replacement                                              |
| --- | ----------------------------------------------------------------------------- |
| C1  | Persistent game sidebar.                                                      |
| C2  | Per-game sidebar state and selected game's header.                            |
| C3  | Game toolbar: Stats…                                                          |
| C4  | Read-only save folder entry.                                                  |
| C5  | Game toolbar: Refresh.                                                        |
| C6  | Open save file, beside C4.                                                    |
| C7  | Central backup history table.                                                 |
| C8  | Game toolbar: Back up now…                                                    |
| C9  | Selected-backup toolbar: Keep.                                                |
| C10 | More menu and backup context menu: Rename…                                    |
| C11 | Selected-backup toolbar: Edit stats…                                          |
| C12 | First action in selected-backup toolbar: Restore…                             |
| C13 | Inside P3, beside the restore confirmation.                                   |
| C14 | More menu and backup context menu: Delete…                                    |
| C15 | Short status message and New: Activity history.                               |
| P1  | Compact optional-label dialog.                                                |
| P2  | Compact rename dialog, existing label selected.                               |
| P3  | Restore confirmation incorporating C13.                                       |
| P4  | New: Non-modal success feedback, with complete result in Activity.            |
| P5  | Explicit destructive-action confirmation dialog.                              |
| P6  | New: Group-based stat editor.                                                 |
| P7  | New: Non-modal success feedback, with changed-stat details in Activity.       |
| P8  | New: Searchable report window, including N3 options.                          |
| P9  | Retained for foreground operation failures; background failures use Activity. |
| P10 | Retained as blocking startup error dialogs.                                   |

No existing operation is removed.

## **Q4 Workflows**

Counts are application clicks, starting from the main window with the intended game selected. Selecting a backup counts as one click. Typing, scrolling and actions in Steam or an external editor are excluded unless stated.

| ID  | Proposed workflow                                                                                       | Clicks                 |
| --- | ------------------------------------------------------------------------------------------------------- | ---------------------- |
| W1  | Back up now → optional label → Create backup.                                                           | 2                      |
| W2  | Leave Choice Saves open while playing any installed game.                                               | 0                      |
| W3  | Select Auto backup → Keep.                                                                              | 2                      |
| W4  | Quit game → select backup → Restore → confirm.                                                          | 3                      |
| W5  | Select backup → Edit stats → change values and optional label → Save as new backup → Restore → confirm. | 5 + field interactions |
| W6  | Select backup → More → Rename → enter label → Save.                                                     | 4                      |
| W7  | Select backup → More → Delete → confirm.                                                                | 4                      |
| W8  | Quit game → Open save file → edit externally → Back up now → Create backup.                             | 3                      |
| W9  | Stats → report opens when ready.                                                                        | 1                      |
| W10 | Click another game in sidebar.                                                                          | 1                      |
| W11 | New: Find live selects and reveals the matching backup.                                                 | 1                      |
| W12 | Refresh.                                                                                                | 1                      |

W4 assumes the default pre-restore choice is accepted. Changing that choice adds one click. W5 assumes the newly created Edited backup is selected automatically.

New: W6 and W7 also have keyboard and context-menu alternatives. P4 and P7 no longer require a separate dismissal click, and no success notification automatically initiates a restore.

## **Q5 Games**

The sidebar lists every installed game in a stable order. The selected game remains visually distinct from games that happen to be running.

Under N1, each game has its own running state and backup monitoring state, independent of which game is selected.

| Sidebar state   | Meaning                                                    |
| --------------- | ---------------------------------------------------------- |
| Stopped         | Game is not running.                                       |
| Running         | Game is running and being watched.                         |
| Running · 2 new | Two new Auto backups since the game was last viewed.       |
| Check failed    | Running state could not be determined.                     |
| Stopped · Error | A background backup operation failed.                      |
| Running · Error | Game is running, but a background backup operation failed. |

The running state must remain visible alongside any backup failure indicator.

New: Selecting a game clears its unseen-backup count, but does not dismiss its failure indicator. Failures are handled through Activity.

Additional behavior:

- Remember the selected game across application restarts, as today.
- New: Remember each game's selected backup during the session, provided it still exists.
- Do not switch games automatically when an Auto backup appears.
- Do not steal focus or change the selected backup when new rows appear.
- Restore availability depends only on the relevant game's running check, not whether another game is running.

N1 must continue operating while dialogs, the stat editor and report windows are open.

## **Q6 Backup list**

Retain a flat, newest-first table. With 20–40 backups, grouping by date or chapter would introduce unnecessary navigation and make the chronological history harder to follow.

| Column  | Presentation                                                     |
| ------- | ---------------------------------------------------------------- |
| Date    | Full date and time, including seconds.                           |
| Label   | User-supplied label, empty if absent.                            |
| Chapter | New: Display `chapter4` as `4`; preserve unfamiliar scene names. |
| Kind    | Auto, Manual, Pre-restore or Edited.                             |
| Live    | Yes when the backup exactly matches the current saves.           |

New: Provide an All kinds filter with individual choices for each backup kind. Default to All kinds when switching games.

New: Find live clears the filter, selects the newest matching backup and scrolls it into view. If no backup matches, report that explicitly. If several match, retain their individual Live indicators.

New: The selected-backup detail area displays the full timestamp, kind, chapter and label, resolving clipped labels without making every table row taller.

Selection is tracked by backup identity, not row number. If an Auto backup is pruned while selected, clear the selection and explain what happened. Never silently select a different restore target.

Use text rather than color alone to distinguish backup kinds and Live status. Avoid custom row graphics and alternating chapter groups.

## **Q7 Restore**

Move C13 into P3. The decision belongs to the operation being confirmed, not the main window.

New: Check **Back up current saves first** by default every time P3 opens.

```
+------------------------------------------------------------+
| Restore backup                                             |
|                                                            |
| Lords of Infinity                                          |
| 2026-12-11 21:02:44                                        |
| Before the duel                                            |
| Chapter 3 · Manual                                         |
|                                                            |
| This replaces the current save files with this backup.     |
|                                                            |
| Save folder:                                               |
| /home/player/.local/share/Steam/userdata/                   |
| 12345678/2169120/remote                                     |
|                                                            |
| [x] Back up current saves first                            |
|     Keep a Pre-restore backup of the current saves.         |
|                                                            |
|                            [Cancel] [Restore backup]       |
+------------------------------------------------------------+
```

If C13 is unchecked, replace its explanation with a warning that no Pre-restore backup will be created.

Use Cancel as the initial keyboard focus. Recheck the target game's running state immediately before invoking the restore operation, and retain the existing file-operation safety checks.

When restoration is blocked, C12 remains visible but disabled. The header explains the reason:

| Condition        | Header message                               |
| ---------------- | -------------------------------------------- |
| Game stopped     | Not running · Restore available              |
| Game running     | Running · Quit the game to restore a backup  |
| Check failed     | Restore blocked · Cannot check running state |
| Nothing selected | Select a backup to restore                   |

Full error details remain accessible through Activity or P9. A blocked restore must never depend solely on a tooltip or red text for its explanation.

## **Q8 Edit stats**

New: Replace P6's single long form with a group navigator and a scrollable form showing one group at a time.

**Default size:** 800 × 540 pixels.

```
+----------------------------------------------------------------------------+
| Edit stats - Lords of Infinity                                             |
| Before the duel · 2026-12-11 21:02:44 · Chapter 3                           |
| Changes create a new backup. The original remains unchanged.               |
+---------------------+------------------------------------------------------+
| GROUPS              | Attributes                                           |
|                     |                                                      |
| > Attributes (6)    | Stat               Value    Note                     |
|   Estate (3)        | Charisma           [26 ^v]  Page value: 29           |
|   First Squadron    |                             May change on replay.   |
|   Influence         | Current Funds      [1500^v]                          |
|   Personality       | Health             [40 ^v]                           |
|   Relations         | Intellect          [47 ^v]                           |
|   Second Squadron   | Reputation         [54 ^v]                           |
|   Third Squadron    | Soldiering         [61 ^v]                           |
|                     |                                                      |
|                     |                                                      |
+---------------------+------------------------------------------------------+
| Label for new backup: [More funds again                                  ] |
| 1 stat changed                               [Cancel] [Save as new backup]|
+----------------------------------------------------------------------------+
```

New: Show the number of stats in each group and indicate which groups contain unsaved changes. Maintain one edit session across all groups; navigating between them never discards changes.

For games without groups, show one group called All stats and retain vertical scrolling. A large group can also scroll independently.

Preserve P6's existing semantics:

- The editable value comes from `state`.
- The `statetemp` value is displayed separately when it differs, with the original replay explanation.
- Non-editable stats remain disabled, with their reasons visible.
- Configured minimum and maximum values continue to apply.
- Saving creates a new Edited backup without changing the source.

New: Make clamped values visibly apparent and display the total number of changed stats in the footer.

After saving, select the newly created Edited backup in the main window. P7 becomes a concise status message directing the user to Restore, with the complete old-to-new value list stored in Activity.

If the source backup disappears during editing, retain the draft and report the failure rather than substituting another backup.

## **Q9 Stats window**

Retain P8 as a separate, resizable, read-only window. Unlike P6, this window is primarily a diagnostic tool, so the fixed-width report remains appropriate.

Include N3.

**Default size:** 920 × 600 pixels.

```
+----------------------------------------------------------------------------+
| Stats - Lords of Infinity                                                  |
|                                                                            |
| Read from: [Live saves                         v]                          |
| [ ] Show text and true/false stats                       [Build report]    |
|                                                                            |
| Find: [charisma                     ] [Previous] [Next]       1 of 3        |
+----------------------------------------------------------------------------+
| Lords of Infinity                                                          |
| Game files: ...                                                            |
| Save: ...                                                                  |
|                                                                            |
| Stat          Screen       Start  State  Temp  Suggested  Config  Marks    |
| charisma      Charisma        20     26    29   0 to 100   0 to 100        |
| ...                                                                        |
|                                                                            |
|                                                                          ^ |
|                                                                          v |
| <------------------------------------------------------------------------> |
+----------------------------------------------------------------------------+
| Report ready · 1,792 lines                              [Copy all] [Close] |
+----------------------------------------------------------------------------+
```

N3 options:

| Option                         | Behavior                                     |
| ------------------------------ | -------------------------------------------- |
| Live saves                     | Default; read the current save folder.       |
| Selected backup                | Read the backup selected when P8 was opened. |
| Show text and true/false stats | Equivalent to `--all`; unchecked by default. |
| Build report                   | Regenerate using the selected options.       |

The report initially builds automatically using the defaults. Subsequent builds occur in the background when requested.

New: Include case-insensitive literal search, next and previous matches, match highlighting and Copy all. Disable word wrapping to preserve the report's column alignment, with both horizontal and vertical scrollbars.

The generated report text remains unchanged. Identify which source the displayed report belongs to, and do not silently change it when the user switches games in the main window.

## **Q10 Current page window**

Open N2 from **Current page…** in the selected-backup toolbar or the backup context menu. It always operates on the selected backup, never implicitly on the live saves.

### **Spoiler warning**

> **This may reveal spoilers**
>
> The current page contains the game's source code, including hidden stat checks, later choices and their possible outcomes.
>
> Do you want to view it?

Buttons: Cancel and Show current page.

Show this warning every time a new current page window is opened. Do not provide a permanent suppression setting.

```
+----------------------------------------------------------------------------+
| Current page - Test Game                                                   |
| Backup: 2026-12-14 20:43:12 · Auto                                         |
| Scene: 1-intro                    Saved line: 6                            |
+-----------------------------------------------+----------------------------+
| CHOICESCRIPT SOURCE                           | VALUES IN THIS SAVE        |
|                                               |                            |
|  6  *choice                                   | forceful         20        |
|  7      #Push through.                         | trust             0        |
|  8          *set forceful %+20                 | otavia           20        |
|  9          *set trust +1                      | rival             2        |
| 10          *goto next                        |                            |
| 11      *selectable_if (trust >= 1) #Ask ...   |                            |
| 12          *set otavia %+15                   |                            |
| 13          *set trust -1                      |                            |
| 14          *goto next                        |                            |
| 15      *disable_reuse *if (rival > 0) #...    |                            |
| 16          *set rival -1                      |                            |
| 17          *goto next                        |                            |
|                                               |                            |
+-----------------------------------------------+----------------------------+
| Showing lines 6-45                   [Show 40 more lines] [Close]          |
+----------------------------------------------------------------------------+
```

**Default size:** 900 × 520 pixels.

Show 40 source lines beginning at the saved line, or fewer if the scene ends. Allow another 40 lines to be appended on request.

The variable panel lists saved values for variables referenced in the displayed code and updates when additional lines are shown. Use `state` values where available; identify unresolved variables explicitly rather than guessing.

Do not attempt to execute ChoiceScript, simulate outcomes or determine whether a choice is available. The feature is a source-and-save inspector, not a game interpreter.

Both panels scroll independently. Source code preserves indentation and original line numbers.

## **Q11 Feedback**

New: Introduce a session-based Activity window covering every installed game.

```
+----------------------------------------------------------------------------+
| Activity                                     Game: [All games v]           |
+----------+----------------------+---------+--------------------------------+
| Time     | Game                 | Level   | Event                          |
+----------+----------------------+---------+--------------------------------+
| 20:52:40 | Lords of Infinity    | Success | Edited backup created          |
| 20:50:03 | Lords of Infinity    | Success | Backup restored                |
| 20:47:21 | Wayhaven Book 3      | Error   | Auto backup failed             |
| 20:46:12 | Wayhaven Book 1      | Info    | Auto backup created            |
+----------+----------------------+---------+--------------------------------+
| EVENT DETAILS                                                              |
| Full result or error message for the selected event.                       |
|                                                                            |
|                                               [Mark errors read] [Close]   |
+----------------------------------------------------------------------------+
```

| Event                           | Feedback                                                |
| ------------------------------- | ------------------------------------------------------- |
| Manual operation succeeds       | Status bar and Activity.                                |
| Restore succeeds (P4)           | Status bar and complete file counts in Activity.        |
| Edited backup created (P7)      | Status bar and changed-stat list in Activity.           |
| Foreground operation fails (P9) | Message box and Activity.                               |
| Startup fails (P10)             | Blocking message box.                                   |
| Auto backup succeeds            | Activity and sidebar indication for an unselected game. |
| Auto backup fails               | Persistent sidebar error indication and Activity.       |
| Running-state check fails       | Persistent blocked state and Activity.                  |

New: Retain the latest 200 activity entries in memory, coalescing repeated identical background errors with an occurrence count and last occurrence time. Keep unread failures and active error states separately so routine backup activity cannot evict them.

Acknowledging an error marks it as read but does not imply recovery. A subsequent successful relevant operation clears the active error state.

Background events never open modal message boxes or overwrite the result of the user's most recent foreground operation.

## **Q12 Keyboard and mouse**

New: Provide the following shortcuts.

| Shortcut      | Action                                    |
| ------------- | ----------------------------------------- |
| Ctrl+B        | Back up now                               |
| F5            | Refresh                                   |
| Ctrl+L        | Find live                                 |
| Ctrl+E        | Edit selected backup's stats              |
| Ctrl+P        | Current page, including spoiler warning   |
| Ctrl+K        | Keep selected Auto backup                 |
| F2            | Rename selected backup                    |
| Delete        | Delete selected backup, with confirmation |
| Ctrl+Shift+R  | Restore, with confirmation                |
| Alt+1–5       | Select game by installed-game position    |
| Ctrl+F        | Find in the stats report                  |
| F3 / Shift+F3 | Next / previous report match              |
| Esc           | Cancel dialog or close secondary window   |

Selection-dependent shortcuts respect the corresponding button's enabled state. Main-window shortcuts must not operate on backups while the user is typing in another window.

New: Double-clicking a backup opens P6. It never restores, deletes or modifies files directly.

New: Right-clicking a backup selects it and opens a menu containing Restore, Edit stats, Current page, Keep, Rename and Delete. Disabled states match the main toolbar.

The main tab order follows the visual layout: games, game toolbar, save folder, backup filters, backup table, selection actions and Activity. In destructive confirmations, initial focus is on Cancel.

## **Q13 Tkinter**

The proposal is achievable with Python 3.12, Tk 8.6 and the standard library.

| Area                     | Widgets or mechanism                                     |
| ------------------------ | -------------------------------------------------------- |
| Main layout              | `ttk.Frame`, `grid`, row and column weights              |
| Game sidebar             | `ttk.Radiobutton` or `ttk.Button`, `ttk.Label`           |
| Backup history           | `ttk.Treeview`, `ttk.Scrollbar`                          |
| Kind filter              | Read-only `ttk.Combobox`                                 |
| Save folder              | Read-only `ttk.Entry`                                    |
| Selected-backup details  | Read-only `tk.Text`                                      |
| Action menus             | `ttk.Menubutton`, `tk.Menu`                              |
| Confirmations            | `tk.Toplevel`, `ttk.Checkbutton`, `ttk.Button`           |
| Stat groups              | `tk.Listbox` or `ttk.Treeview`                           |
| Scrollable stat form     | `tk.Canvas` containing a `ttk.Frame`                     |
| Stat inputs              | `ttk.Spinbox`, `StringVar`                               |
| Report and source viewer | `tk.Text`, `TkFixedFont`, scrollbars                     |
| Report search            | `Text.search`, text tags                                 |
| Current page split       | `ttk.Panedwindow`                                        |
| Activity                 | `ttk.Treeview`, read-only `tk.Text`                      |
| Monitoring               | `after`, worker threads where appropriate, `queue.Queue` |

The main implementation difficulties are:

- **Treeview limitations:** no wrapped cells or reliable per-cell styling. The details area deliberately compensates for this.
- **Scrollable forms:** canvas sizing, mouse-wheel handling and keyboard focus require care.
- **N1 concurrency:** maintain independent monitoring state per game and prevent conflicting file operations for the same game.
- **Background work:** all widget updates must occur on the Tk main thread. A slow game check or report build must not freeze the window.
- **N2 variable extraction:** ChoiceScript expressions and variable indirection may complicate identification of referenced variables. Uncertainty must remain visible.

New: Separate the expanding GUI into small modules or view classes as features are implemented. Keep file operations in the existing save-logic modules.

Avoid custom-drawn controls, third-party themes, icon libraries and complex responsive layout systems.

## **Q14 Build order**

Each task should leave the application usable.

| Step | Coding task                                                           | Completion check                                                       |
| ---- | --------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| 1    | Reorganize the main layout into game and backup actions.              | All current operations work.                                           |
| 2    | Move C13 into P3 and replace the restore dialog.                      | Restore safety and optional Pre-restore behavior remain correct.       |
| 3    | New: Add selection details and preserve selection by backup identity. | Long labels remain readable; updates preserve the intended target.     |
| 4    | New: Add kind filtering and Find live.                                | Hidden and missing Live matches are handled.                           |
| 5    | New: Implement Activity recording and its window.                     | Full action results and errors remain accessible.                      |
| 6    | Replace C1 with the game sidebar.                                     | Installed-game selection and persistence work.                         |
| 7    | Implement N1 using independent per-game monitoring.                   | Switching games does not interrupt monitoring or lose final backups.   |
| 8    | Connect N1 events to sidebar counts and failure indicators.           | Background success and failure are visible for unselected games.       |
| 9    | Reorganize P6 around group navigation.                                | Draft values survive group changes; original backups remain unchanged. |
| 10   | New: Add P8 search, scrolling improvements and copying.               | Large reports remain readable and responsive.                          |
| 11   | Implement N3 report options.                                          | Each source and option produces the corresponding CLI report.          |
| 12   | Implement N2, including spoiler confirmation.                         | Correct backup, scene, line and available values are displayed.        |
| 13   | New: Add keyboard shortcuts and context menus.                        | All actions obey the same safety and enabled-state rules.              |
| 14   | Review spacing, resizing, focus and error handling.                   | Verify all W1–W12 and N1–N3 at minimum and default sizes.              |

Keep each task isolated from unrelated save-logic changes. In particular, test N1 against the existing ten-Auto-backup retention rule and test deletion or pruning of a selected backup.

## **Q15 Trade-offs**

### **Advantages and costs**

| Decision                   | Advantage                                 | Cost                                                 |
| -------------------------- | ----------------------------------------- | ---------------------------------------------------- |
| Persistent game sidebar    | Immediate switching and N1 visibility.    | Less horizontal space for backup labels.             |
| Flat chronological history | Predictable ordering and easy comparison. | No chapter-based grouping.                           |
| More menu                  | Fewer crowded primary controls.           | Rename and Delete require an additional mouse click. |
| Group-based stat editor    | Less scrolling and clearer organization.  | Comparing stats across groups requires navigation.   |
| Non-modal success feedback | Fewer interruptions.                      | Detailed results require opening Activity.           |
| Native ttk appearance      | Portable and maintainable.                | Less visual customization than a modern web UI.      |
| Separate report windows    | Main window stays compact.                | More desktop windows to manage.                      |

### **Choices made where the brief leaves things open**

- New: Main window defaults to 940 × 500, with a 760 × 420 minimum.
- New: Pre-restore backup is checked by default for each confirmation. This intentionally changes the current unchecked default, but still requires explicit confirmation before any restore.
- New: Activity is session-only, with a bounded history and separately retained failure state.
- New: Backup history has kind filtering but no general-purpose search or sorting controls.
- New: Double-click opens the stat editor rather than restoring.
- New: Successful manual and Edited backup creation selects the resulting backup.
- N2 displays 40 source lines initially, with incremental expansion and a spoiler warning for every new window.
- N3 is included, with live saves as the default report source.
- New: No persistent theme configuration, notification system or additional dependency is introduced.

### **Questions for the user**

These are preferences to resolve before implementation, not blockers for the proposal.

1. Is the larger minimum window size acceptable when Choice Saves is open beside a game?
2. Should creating a Pre-restore backup be the default, as proposed?
3. Should Activity remain session-only, or should errors survive application restarts?
4. Is Edit stats the preferred double-click action, or would Current page be more useful?

### **Validation and limitations**

The proposal is based on the supplied brief and eleven screenshots. All C1–C15, P1–P10, W1–W12 and N1–N3 are accounted for. The stated safety rules and backup retention policy are preserved.

The actual Python implementation was not supplied or inspected. Window dimensions, widget behavior across Linux themes, monitoring concurrency and N2 variable extraction require implementation-level validation. The wireframes are illustrative rather than pixel-accurate mockups.

**Overall recommendation:** Prioritize the game sidebar, restore workflow, selection stability and Activity history. Together, they establish the foundation for N1 and address the most consequential usability problems without requiring an extensive rewrite of the existing application.
