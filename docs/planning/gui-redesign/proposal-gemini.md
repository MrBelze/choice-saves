# Proposal by Gemini 4

## Q1 Summary

This redesign replaces the single-game drop-down and crowded bottom toolbar with a two-pane companion layout: a compact left Games sidebar for watching every installed game (N1) paired with a structured backup workspace styled on ttk's `clam` theme. Actions are separated by scope so game-level tasks (`Back up now` with an inline label box, `Open save file`, `Stats…`) sit above the backup list while selected-backup actions (`Restore…`, `Edit stats…`, `Current page…`, `Keep`, inline `Rename`, `Delete…`) sit inside a detail panel below it that shows full unwrapped metadata. Routine popups (P1, P2, P4, P7, and most of P9) move inline into non-blocking banners and a collapsible Activity Log, while the pre-restore checkbox (C13) moves into a redesigned Restore confirmation dialog (P3) where the user makes that decision. The secondary windows scale cleanly for real game sizes: `Edit stats` (P6) uses a searchable two-column grouped grid with compact `statetemp` badges, `Stats` (P8) adds N3 source and `--all` options plus search, and `Current page` (N2) opens behind a spoiler gate as a split code-and-values inspector. Every piece uses Python 3.12, Tk 8.6, and ttk standard-library widgets and builds in eleven small, always-working steps.

## Q2 Main window

Default size: **920 × 540** pixels (fits beside a game on half of a 1080p screen). Minimum size: **780 × 440** pixels.

```text
+------------------------------------------------------------------------------------------------+
| GAMES (3 watched)   | Lords of Infinity   ○ Idle · Restore ready           [Stats…] [Live ↗]   |
+---------------------+--------------------------------------------------------------------------+
| > Lords of Infinity | Save: …/Steam/userdata/12345678/2169120/remote    [Open save file] [↻]   |
|   ○ Idle            | [ Optional label for new backup…                 ] [ + Back up now ]     |
|                     |--------------------------------------------------------------------------|
|   Blood Money       | ▲ Blood Money: Auto backup failed (disk full)         [View] [Log] [×]   |
|   ● Running +2 auto |--------------------------------------------------------------------------|
|                     | [All 28][Manual][Edited][Auto][Pre-restore]  [Filter label or chapter… ] |
|   Wayhaven:         |--------------------------------------------------------------------------+
|   Book One          | When           | Label                 | Chapter   | Kind        | Live  |
|   ▲ Backup failed   |----------------+-----------------------+-----------+-------------+-------|
|                     | Today 20:50:03 | before restoring 202… | Chapter 4 | Pre-restore |       |
|                     | Today 20:43:12 |                       | Chapter 4 | Auto        |       |
|                     | Today 20:40:12 |                       | Chapter 4 | Auto        |       |
|                     | Dec 13, 22:05  | Council vote          | Chapter 3 | Manual      |       |
|                     | Dec 12, 19:40  | More funds            | Chapter 3 | Edited      |       |
|                     | Dec 11, 21:02  | Before the duel       | Chapter 3 | Manual      | ● Live|
|                     | Dec 10, 20:14  | Start of chapter 2    | Chapter 2 | Manual      |       |
|                     +--------------------------------------------------------------------------+
|                     | +----------------------------------------------------------------------+ |
|                     | | Before the duel    [● Live]  [Manual]  [Chapter 3 (chapter3)]        | |
|                     | | Taken 2026-12-11 21:02:44  (full label wraps cleanly up to 2 lines)  | |
|                     | | [Restore…] [Edit stats…] [Current page…] [Keep] [Rename]  [Delete…]  | |
|                     | +----------------------------------------------------------------------+ |
+---------------------+--------------------------------------------------------------------------+
| Restored "Before the duel" (2 written, 0 removed, 1 identical).                 [ Log (12) ▲ ] |
+------------------------------------------------------------------------------------------------+
```

Control labels in the wireframe:
- **Left sidebar (`GAMES`)**: replaces C1 and expands C2 for N1; one clickable card per installed game showing status (`○ Idle`, `● Running`, `▲ Check failed` / `▲ Backup failed`) and unread background auto-backup count (`+2 auto`).
- **Game header**: active game title, detailed C2 state pill (`○ Idle · Restore ready`, `● Running · Restore blocked`, or `▲ Check failed · Restore blocked`), C3 (`Stats…`), and `New:` `Live ↗` button (jumps to the Live backup).
- **Save & Quick Backup strip**: C4 (left-truncated save folder path with full-path tooltip), C6 (`Open save file`), C5 (`↻` Refresh), inline optional label entry replacing P1, and C8 (`+ Back up now`).
- **Notification banner** (hidden when inactive): replaces P4, P7, and most P9 boxes; shows persistent errors or dismissible success summaries without cutting off text.
- **Filter bar**: `New:` Kind filter toggles (`All`, `Manual`, `Edited`, `Auto`, `Pre-restore`) and `New:` text filter box.
- **Backup table**: C7 (`ttk.Treeview`) with vertical scrollbar.
- **Selected Backup Panel**: full unwrapped label, timestamp, formatted + raw chapter, Kind, Live badge, C12 (`Restore…`), C11 (`Edit stats…`), N2 (`Current page…`), C9 (`Keep`), C10 (inline `Rename`), and C14 (`Delete…`).
- **Footer bar**: upgraded C15 showing the latest event and `New:` `[ Log (N) ▲ ]` toggle that expands a 5-line Activity Log drawer above the footer.

**When the window grows larger**:
- The Games sidebar stays fixed at ~205 px wide; all extra horizontal space goes to the right workspace.
- In the backup table, the `Label` column stretches to absorb extra width while `When`, `Chapter`, `Kind`, and `Live` keep fixed widths.
- The Quick Backup label entry, Filter input, banner wrap width, and Selected Backup label wrap width stretch horizontally.
- All extra vertical space goes to the backup table (showing 18–30+ rows on tall screens); the header, detail panel, and footer keep fixed heights.

## Q3 Control map

| ID | Current control / popup | Destination in new design |
|---|---|---|
| C1 | Game drop-down | Replaced by Left Games Sidebar showing all installed games at once (still remembers last selected game). |
| C2 | Running state text | Per-game state badge on every sidebar card (N1) plus detailed status pill in the active game header. |
| C3 | Stats… | Active game header (`Stats…`); also in backup right-click menu for N3. |
| C4 | Save folder path | Compact strip below game header; left-truncated (`…/2169120/remote`) with full-path tooltip and `New:` copy/open-folder context menu. |
| C5 | Refresh | Compact `↻` button on the save strip (and `F5`). |
| C6 | Open save file | Save strip next to C4, grouped with game-level live-save actions. |
| C7 | Backup list | Centerpiece `ttk.Treeview`, upgraded with `New:` filters, search, sortable columns, formatted chapters, and row color tags. |
| C8 | Back up now | Quick Backup strip above C7 as the primary accent button, paired with an inline label entry. |
| C9 | Keep | Selected Backup Panel (and context menu / `K`); enabled only for Auto backups. |
| C10 | Rename… | Selected Backup Panel (and context menu / `F2`); swaps the detail label into an inline edit box. |
| C11 | Edit stats… | Selected Backup Panel (and context menu / double-click / `Ctrl+E`). |
| C12 | Restore… | First action in Selected Backup Panel (and context menu / `Ctrl+R`); disabled with inline reason when blocked. |
| C13 | Back up current saves first | Moved out of the main window into the Restore confirmation dialog (P3), defaulted ON. |
| C14 | Delete… | Far right of Selected Backup Panel, separated from safe actions (and context menu / `Delete`). |
| C15 | Status bar | Slim footer showing the latest event plus a `New:` collapsible multi-game Activity Log drawer. |
| P1 | Back up now dialog | Removed; replaced by the inline label entry next to C8 so W1 needs no popup. |
| P2 | Rename backup dialog | Removed; replaced by inline label editing inside the Selected Backup Panel. |
| P3 | Restore backup dialog | Redesigned custom `Toplevel` dialog with unwrapped details, embedded C13 checkbox, and `[Restore]` / `[Cancel]`. |
| P4 | Restored info dialog | Removed; replaced by a dismissible green inline banner in the main window plus Activity Log entry. |
| P5 | Delete backup dialog | Redesigned custom `Toplevel` dialog with clear backup details, "cannot be undone" warning, and `[Cancel]` focused by default. |
| P6 | Edit stats window | Redesigned with a two-column grouped grid, `New:` search/group filter, compact `statetemp` badges, change highlights, and pinned footer. |
| P7 | Edited backup created dialog | Removed; replaced by an inline green banner listing `old → new` changes plus a `New:` `[Restore now…]` button. |
| P8 | Stats window | Redesigned with N3 options (source selector, `--all`), `New:` section jump buttons, `Ctrl+F` search, `Copy all`, and `Wrap`. |
| P9 | Error message boxes | `Restore failed` stays modal; `Edit not saved` shows inline inside P6; all others move to a persistent red inline banner + Activity Log. |
| P10 | Startup errors | Kept as modal error message boxes before exit (main window cannot initialize without configs or games). |

## Q4 Workflows

| ID | Workflow | Steps in new design | Clicks / keys |
|---|---|---|---|
| W1 | Back up now | *Unlabeled:* click `Back up now`. *Labeled:* click inline label box (or `Ctrl+B`), type label, press `Enter`. | 1 click (or 1 click + typing + 1 key) |
| W2 | Auto backups while playing | Leave window open on any game (N1). Auto backups appear automatically in that game's list, update its sidebar badge if hidden, and log in the Activity Log. | 0 clicks |
| W3 | Keep an Auto backup | Select Auto row in C7, click `Keep` (or press `K`). Works while the game runs. | 2 clicks (or 1 click + 1 key) |
| W4 | Restore | Quit game. Select backup row, click `Restore…` (or `Ctrl+R`), adjust C13 in P3 if needed (ON by default), click `Restore` (or `Enter`). Inline banner confirms; no P4 modal. | 3 clicks (4 if unchecking C13) |
| W5 | Edit stats | Select backup, double-click row (or click `Edit stats…`), edit stats and label in P6, click `Save as new backup`. On the inline confirmation banner, click `Restore now…`, then `Restore` in P3. | 4 clicks + typing to save; +2 clicks to restore |
| W6 | Rename | Select backup, click `Rename` (or `F2`), edit inline in detail strip, press `Enter`. | 2 clicks + typing + 1 key |
| W7 | Delete | Select backup, click `Delete…` (or `Delete`), click `Delete` in P5. | 3 clicks (or 3 keys) |
| W8 | Hand edit | Quit game. Click `Open save file` (C6), edit and save externally, return and click `Back up now` (W1). | 2 clicks in app |
| W9 | Stats report | Click `Stats…` (or `Ctrl+T`), wait for in-window loader, use section jumps or `Ctrl+F`. (Or right-click backup → `Stats for this backup…`.) | 1 click (2 for a backup) |
| W10 | Switch game | Click another game card in the Left Games Sidebar (or `Ctrl+1`–`Ctrl+5`). | 1 click (or 1 shortcut) |
| W11 | Find backup of current saves | Spot the green `● Live` row, or click `Live ↗` in the game header to scroll to and select it. | 0–1 click |
| W12 | Reload list | Click `↻` in the save strip (or press `F5`). | 1 click (or 1 key) |

## Q5 Games

The user picks a game by clicking its card in the **Left Games Sidebar** (1 click, or `Ctrl+1`–`Ctrl+5`). Because the app supports at most five games, every installed game is visible simultaneously with no scrolling or truncated tab titles, and the app reopens on the last selected game.

To support **N1 (Watch every game)**, the 2-second poller monitors all installed games regardless of which game is selected, and each sidebar card displays:
- **Running state**: `○ Idle` (muted grey) when not running; `● Running` (warm amber) when running; `▲ Check failed` (red) when the running check fails. Amber distinguishes normal gameplay from actual failures, reserving red for errors.
- **Unseen Auto backups**: when a non-selected game creates Auto backups, its card displays a blue badge such as `+1 auto` (incrementing as more arrive) until the user selects that game.
- **Background errors**: if a non-selected game hits an auto-backup or watch failure, its card displays a persistent red `▲ Backup failed` or `▲ Check failed` badge with a hover tooltip summarizing the error, and a top banner alerts the user immediately (see Q11).

The selected game has a blue left accent bar and bold title; clicking a hidden game immediately refreshes its list and clears its unseen `+N auto` badge.

## Q6 Backup list

- **Columns (left to right)**: `When` (135 px), `Label` (stretches to fill width), `Chapter` (100 px), `Kind` (95 px), `Live` (62 px).
- **Order**: newest first by default. `New:` clicking any column header sorts ascending/descending with a direction arrow (`▾` / `▴`).
- **Date (`When`)**: compact scannable format — `Today 20:43:12` (keeps seconds for rapid auto backups), `Yesterday 22:05`, `Dec 11, 21:02` (current year), or `2025-12-11 21:02` (prior years). Full `YYYY-MM-DD HH:MM:SS` always shows in the Selected Backup Panel.
- **Label**: blank for unlabeled Auto rows so deliberate Manual/Edited labels visually stand out. Long labels show cleanly without awkward truncation in the Selected Backup Panel below (wrapping up to two lines).
- **Chapter**: `New:` display-only humanization formats `chapter4` → `Chapter 4`, `4` → `Chapter 4`, `1-intro` → `1: Intro`, while the Selected Backup Panel shows both formatted and raw values (`Chapter 4 (chapter4)`).
- **Kind & Live visual hierarchy**:
  - **Live row**: soft green row tint, bold dark-green ink, and `● Live` in the `Live` column. `New:` A `Live ↗` link in the game header selects and scrolls to it even if it is off-screen or hidden by filters (clearing the filter if clicked).
  - **Manual**: standard dark ink (highest non-live contrast).
  - **Edited**: subtle indigo tint/ink so edited branches stand out.
  - **Auto**: muted grey ink so the 10 rolling auto snapshots recede visually behind intentional saves.
  - **Pre-restore**: muted slate ink.
- **Scanning 40 backups**: `New:` a single-row filter bar above the table provides one-click Kind filter buttons (`All (N)`, `Manual`, `Edited`, `Auto`, `Pre-restore`) and a live search entry matching `Label` or `Chapter`. Switching games resets filters to `All` so backups are never unexpectedly hidden.

## Q7 Restore

- **Where C13 goes**: `Back up current saves first` moves off the main window into the redesigned **Restore confirmation dialog (P3)**. Keeping it in P3 eliminates main-window clutter (Problem 1) and lets the user decide right as they confirm restoring.
- **Default state**: checked **ON** by default for safety. `New:` If the live save folder already matches an existing backup, a muted hint directly under the checkbox notes it (e.g., *"Current saves already match Manual backup 'Before the duel'"* or *"Current saves match Auto backup 20:43 (Auto backups rotate after 10)"*) so the user can uncheck it with full context.
- **Dialog details (P3)**: shows the backup's full date, unwrapped label, formatted chapter, and kind; shows the full save folder path cleanly without mid-word breaks; offers `[Cancel]` and `[Restore]`.
- **Showing and explaining Restore blocked**:
  1. In the **game header**, the state pill reads `● Running · Restore blocked` (amber) or `▲ Check failed · Restore blocked` (red, with hover tooltip showing the exact check error).
  2. In the **Selected Backup Panel**, `Restore…` is disabled AND an inline explanation appears right beneath the action row (e.g., *"Close Lords of Infinity to restore a backup."* or *"Restore blocked: cannot verify whether game is running — <error>."*), so the user never wonders why the button is greyed out.
  3. Triggering `Ctrl+R` while blocked pulses/highlights that inline explanation instead of failing silently.

## Q8 Edit stats

P6 opens as a resizable window (default **800 × 580**, min **680 × 440**) using a **two-column grouped grid** inside a scrollable canvas so 15 stats fit without scrolling and 43 stats (Lords of Infinity) take roughly half the vertical height.

```text
+----------------------------------------------------------------------------------------+
| Edit stats — Lords of Infinity                                                         |
| Source: 2026-12-11 21:02:44 – Before the duel (Chapter 3) · Original backup unchanged  |
| [Filter stats…               ]  Group: [All groups ▾]   [ ] Changed only (2)           |
| Note: ⚠ temp: N means statetemp holds another value (replayed on current page load).   |
+----------------------------------------------------------------------------------------+
| Attributes                                                                           ^ |
|  Charisma               [   40 ↕ ] ←26 ↺ ⚠29   Current Funds (Crown) [ 6000 ↕ ]←1500↺| |
|  Health                 [   40 ↕ ]             Intellect             [   47 ↕ ]      | |
|  Reputation             [   54 ↕ ]             Soldiering            [   61 ↕ ]      | |
| Estate                                                                               | |
|  Contentment            [   68 ↕ ]             Prosperity            [   75 ↕ ]      | |
|  Respectability         [   22 ↕ ]             Unavailable Stat      [  --  ] (read) | |
| Relations (15)                                                                       | |
|  Caius d'al Cazarosta   [   46 ↕ ]             Cassius vam Holt      [   53 ↕ ]      v |
+----------------------------------------------------------------------------------------+
| Changed (2): Charisma 26→40, Current Funds (Crown) 1500→6000                           |
| Label for new backup: [ More funds again           ] [Reset all] [Cancel] [Save new]   |
+----------------------------------------------------------------------------------------+
```

- **Grouping**: each config group renders as a titled section whose stats flow across two aligned columns (`label` + `Spinbox` + compact status indicators). Games with 0 groups render a single two-column grid.
- **`statetemp` note**: instead of repeating a long sentence on every differing row, differing stats show a compact amber badge **`⚠ 29`** (`temp: 29` on hover with the full explanation), paired with a single concise legend line in the header shown only when at least one stat differs.
- **Disabled stats**: spinbox disabled with the reason shown muted beside or on a tight sub-line beneath the label (full reason in tooltip).
- **Editing aids**: `New:` live stat search box, group filter dropdown (when ≥2 groups exist), `Changed only` toggle, soft blue highlight + original value (`←26`) + per-stat `↺` reset button on modified stats, range tooltip (`0–100`) with a subtle inline `"Clamped to min–max"` hint if clamped, and a pinned footer summarizing all edits (`Save as new backup` disabled until ≥1 stat changes).

## Q9 Stats window

P8 opens as a non-modal resizable window (default **960 × 620**, min **720 × 440**) keeping the exact CLI report text while adding **N3** options and navigation aids:

```text
+----------------------------------------------------------------------------------------+
| Read from: [Live save folder                    ▾]  [ ] Text & true/false (--all)      |
|                                                             [Copy all]  [ ] Wrap lines |
+----------------------------------------------------------------------------------------+
| Jump: [Summary] [Table] [Config check] [Uncertain]   Find: [health        ] [▲][▼] 2/4 |
+----------------------------------------------------------------------------------------+
| Test Game (testgame)                                                                 ^ |
| Game files: ~/.local/share/Steam/steamapps/common/Test Game/scenes (8 scenes, 5 play | |
| Save:       ~/.local/share/Steam/userdata/12345678/999/remote                        | |
| ...                                                                                  v |
+----------------------------------------------------------------------------------------+
| <============================================>                                         |
| 1,792 lines · max 198 chars · Live save folder                            Esc to close |
+----------------------------------------------------------------------------------------+
```

- **N3 options**:
  - `Read from` selector defaults to `Live save folder` (or pre-selects a backup when opened from that backup's right-click menu) and lists every backup of the current game (`--save-dir`).
  - `Show text & true/false stats (--all)` checkbox rebuilds the report with `--all`.
  - Rebuilding runs in a background thread with an inline `"Building stats report…"` indicator inside P8 rather than blocking the main window or spamming C15.
- **Navigation & readability**:
  - `New:` **Section jump buttons** parsed from the report's headings (`Summary`, `Table`, `Config check`, `Uncertain`) scroll the `Text` widget straight to that line without altering report text.
  - `New:` **Inline Find bar** (`Ctrl+F`) highlights all matches, steps with `Enter` / `Shift+Enter`, and shows `current/total`.
  - `New:` **Copy all** copies the full report to the clipboard; **Wrap lines** defaults OFF to preserve 198-character table alignment (with horizontal scrollbar) and toggles ON for reading long warnings.

## Q10 Current page window

- **Where it opens from**: `Current page…` in the Selected Backup Panel, `Current page (spoilers)…` in the backup right-click menu, or `Ctrl+P`. Opens as a non-modal `Toplevel` (default **920 × 540**) so the user can view stat checks side-by-side with `Edit stats` or the game.
- **Spoiler warning**:
  > **Spoilers ahead**
  >
  > This window shows raw ChoiceScript code from scene `1-intro` starting at line 6, including hidden stat checks, locked options, and the immediate consequences of each choice. It can spoil upcoming outcomes.
  >
  > `[ ] Don't warn again during this session`
  > `[ Cancel ]`  `[ Show current page ]`
- **Frequency**: shown **every time by default**; the user may tick the unchecked session-only box to suppress it until Choice Saves closes (never persisted to disk, so fresh sessions always warn).
- **Lines and values**: displays the current page/choice block starting at the save's line (default **40 lines**, capped cleanly so later scenes are not casually spoiled), with a `New:` `[+25 more lines]` button (and `[Full scene]` behind a confirmation note) to expand if needed. Values used in the displayed lines appear in a synchronized right-hand table instead of one wrapped line; `New:` clicking a variable in the table highlights all its occurrences in the code (and vice versa), and differing `statetemp` values show as `20 (temp: 29)`.

```text
+----------------------------------------------------------------------------------------------+
| Current page — Test Game · 2026-12-11 21:02:44 – Before the duel                             |
| Scene: 1-intro, line 6 · Showing lines 6–45   [+25 more lines]   Find: [trust     ] [▲][▼]   |
+--------------------------------------------------------------+-------------------------------+
|  Code (ChoiceScript)                                       ^ | Values in this save         ^ |
|►  6  *choice                                               | | Variable      | Value       | |
|   7      #Push through.                                    | |---------------+-------------| |
|   8          *set forceful %+20                            | | forceful      | 20          | |
|   9          *set trust +1                                 | | trust         | 0           | |
|  10          *goto next                                    | | otavia        | 20          | |
|  11      *selectable_if (trust >= 1) #Ask Otavia.          | | rival         | 2           | |
|  12          *set otavia %+15                              | |               |             | |
|  13          *set trust -1                                 | |               |             | |
|  14          *goto next                                    | |               |             | |
|  15      *disable_reuse *if (rival > 0) #Mock the rival.   | |               |             | |
|  16          *set rival -1                                 | |               |             | |
|  17          *goto next                                    v | (Click a var to highlight)  v |
+--------------------------------------------------------------+-------------------------------+
| Highlighted: trust (3 matches in shown lines)                 [Edit stats…]        [ Close ] |
+----------------------------------------------------------------------------------------------+
```

## Q11 Feedback

- **Stays a modal message box**:
  - **P10 (Startup errors)**: fatal; app exits after dismissal.
  - **P3 (Restore confirm)**, **P5 (Delete confirm)**, and **N2 (Spoiler warning)**: intentional safety/consent gates.
  - **`Restore failed` (from P9)**: critical filesystem failure during overwrite where the user must pause and verify save state.
- **Moves into the window**:
  - **Dismissible green/blue inline banner** (above C7, wraps cleanly): replaces **P4** (restore file counts + pre-restore name) and **P7** (`old → new` stat summary + `New:` `[Restore now…]` button).
  - **Persistent red inline error banner** (separate slot so routine messages never overwrite errors): replaces `Backup failed`, `Keep failed`, `Rename failed`, `Delete failed`, `Cannot edit this backup`, `Restore blocked`, `Cannot open save file`, `Cannot show stats`, and auto-backup/watch failures. Inside P6, `Edit not saved` shows as an inline red strip above P6's footer so typed edits are preserved.
  - **`New:` Collapsible Activity Log drawer** (footer `[Log (N) ▲]`): stores the last ~50 timestamped events across all watched games (with unread error indicator dot), solving Problem 7.
- **Hidden-game auto backups & failures (N1)**:
  - *Auto backup for hidden game*: increments `+N auto` on that game's sidebar card, updates the footer text (`Blood Money: auto backup 20:45:10`), and logs an entry in the Activity Log — no modal interruption while playing.
  - *Failure for hidden game*: places a persistent red `▲ Backup failed` / `▲ Check failed` badge on that game's sidebar card, raises the red inline banner (`▲ Blood Money: Auto backup failed — <reason> [View] [Log] [×]`), and logs full error details in the Activity Log.

## Q12 Keyboard and mouse

- **`New:` Keyboard shortcuts (Main window)**:
  - `Ctrl+1`–`Ctrl+5`: switch installed game 1–5 (W10).
  - `Ctrl+B`: focus inline Quick Backup label box (W1); `Enter` inside it creates the backup.
  - `Ctrl+R`: `Restore…` selected backup (W4).
  - `Ctrl+E`: `Edit stats…` selected backup (W5).
  - `Ctrl+P`: `Current page…` for selected backup (N2).
  - `Ctrl+T`: open `Stats…` window (W9).
  - `Ctrl+F`: focus backup filter box (also focuses search in P6, P8, N2).
  - `Ctrl+L`: toggle Activity Log drawer.
  - `F2`: start inline `Rename` on selected backup (W6).
  - `K` (when C7 has focus): `Keep` selected Auto backup (W3).
  - `Delete` (when C7 has focus): `Delete…` selected backup (W7).
  - `F5`: refresh backup list (W12).
  - `Escape`: cancel inline rename, clear active filter, or close secondary windows/dialogs.
- **`New:` Double-click**: double-clicking a backup row opens `Edit stats…` (P6) — completely safe, works while the game runs, and acts as an instant stat inspector.
- **`New:` Right-click context menus**:
  - *Backup row* (selects row first): `Restore…`, `Edit stats…`, `Current page (spoilers)…`, `Stats for this backup…` (N3), separator, `Keep`, `Rename`, separator, `Delete…`.
  - *Game sidebar card*: `Stats…`, `Open save file`, `Open save folder`, `Copy save folder path`, `Refresh`.
  - *Save folder path*: `Open save file`, `Open save folder`, `Copy path`.
- **Tab order (Main window)**: Games sidebar → `Stats…` → `Live ↗` → `Open save file` → `↻` → Quick Backup label → `Back up now` → Filter buttons → Filter search → Backup table (arrow keys move rows) → Selected Backup actions (`Restore…` through `Delete…`) → Footer `Log` toggle.

## Q13 Tkinter

- **Theme & styling**: `ttk.Style` with built-in `clam` theme, custom button styles (`Primary.TButton`, `Danger.TButton`, `Filter.TButton`, `FilterActive.TButton`), increased `Treeview` `rowheight`, and font derivatives of `TkDefaultFont` / `TkFixedFont`.
- **Main layout**: `ttk.Frame` grid (fixed-width sidebar column, `weight=1` main column/table row); banners and Activity Log drawer use `grid()` / `grid_remove()` to avoid layout jitter.
- **Games sidebar**: stack of custom `tk.Frame` cards with `tk.Label` children (allows per-card colored status dots, wrapped titles, and independent `+N auto` / `▲ Error` badges cleanly for ≤5 games).
- **Backup list**: `ttk.Treeview` (`selectmode="browse"`, `show="headings"`) with vertical `ttk.Scrollbar`, row `tag_configure` for `live`/`manual`/`edited`/`auto`/`prerestore`, and `tk.Menu` for context menus.
- **Selected Backup Panel & inline rename**: `ttk.Frame` card; `Rename` swaps a `ttk.Label` with a `ttk.Entry` + `Save`/`Cancel` buttons via `grid_remove()` / `grid()`.
- **Dialogs (P3, P5, N2 gate)**: modal `tk.Toplevel` with `transient`, `grab_set`, and keyboard bindings.
- **Edit stats (P6)**: `tk.Canvas` + `ttk.Scrollbar` + inner `ttk.Frame` with two-column grouped `ttk.Frame` sections, `ttk.Spinbox` widgets, `ttk.Entry` search, `ttk.Combobox` group filter.
- **Stats (P8) & Current page (N2)**: non-modal `tk.Toplevel`; P8 uses `ttk.Combobox`, `ttk.Checkbutton`, and read-only `tk.Text` with dual `ttk.Scrollbar`s; N2 uses horizontal `ttk.PanedWindow` with `tk.Text` (left) and `ttk.Treeview` (right).

**What is genuinely hard in Tk 8.6 (and how to handle it)**:
1. **Linux scroll wheel on `Canvas` & `Spinbox` (P6)**: X11 uses `<Button-4>`/`<Button-5>`, and hovering a `ttk.Spinbox` while scrolling can silently change its number. Unbind mouse-wheel increment on `Spinbox` and route `<Button-4>`/`<Button-5>` cleanly to the outer `Canvas`.
2. **No native tooltips**: requires a small reusable `ToolTip` helper (`overrideredirect` `tk.Toplevel` + `after` delay) for `statetemp` badges, full paths, and sidebar errors.
3. **Whole-row `Treeview` tags**: Tk cannot style one cell differently from its row, so `Live` uses whole-row green tinting rather than a cell-only highlight.
4. **Dynamic label wrapping**: `ttk.Label` needs a small `<Configure>` handler updating `wraplength` so banners and long backup labels rewrap cleanly on resize.
5. **Thread safety (N1 & P8)**: polling all 5 games and building stats reports must run off the Tk thread and post results via `queue.Queue` + `root.after`.
6. **Code size**: splitting dialogs and secondary windows (P6, P8, N2) into small sibling UI modules keeps the ~760-line GUI file maintainable.

## Q14 Build order

Each step is sized for one coding task and leaves the app fully working:

1. **Theme & helpers**: apply `clam` theme, palette, fonts, `Treeview` row height, plus reusable `ToolTip` and dynamic-wraplabel helpers.
2. **Games sidebar shell (C1)**: replace the C1 dropdown with the Left Games Sidebar wired to the existing single-game watcher.
3. **Multi-game watcher (N1)**: move 2-second polling to a thread-safe worker watching all installed games; wire per-game `Idle`/`Running`/`Check failed` states, unseen `+N auto` badges, and error indicators on sidebar cards.
4. **Banners & Activity Log (C15, P4, P7, P9)**: add separate inline info/error banners and the collapsible Activity Log drawer; migrate P4, P7 (with `Restore now…`), and non-fatal P9 errors into them.
5. **Quick Backup strip & Selected Backup Panel (C4, C6, C8–C12, C14, P1, P2)**: place Quick Backup (`Label` + `Back up now`) and `Open save file` / `↻` above C7; build the Selected Backup Panel with unwrapped metadata and inline `Rename` below C7.
6. **Custom Restore & Delete dialogs (C13, P3, P5)**: replace `messagebox` P3 and P5 with custom `Toplevel` dialogs; move C13 into P3 (default ON + live-match hint).
7. **Backup list polish (C7)**: add Kind filter buttons, search entry, sortable headers, display-only Chapter humanization, Kind/Live tags, and the header `Live ↗` button.
8. **Keyboard & mouse**: add all shortcuts, double-click (`Edit stats…`), right-click context menus, and verified tab order.
9. **Redesign Edit stats (P6)**: two-column grouped layout, search/group filter, compact `⚠ temp` badges + legend, change highlights/resets, `Spinbox` scroll-wheel safety fix, and pinned diff footer.
10. **Redesign Stats window (P8 + N3)**: add source selector, `--all` toggle, in-window async loader, section jump buttons, `Ctrl+F` search, `Copy all`, and `Wrap`.
11. **Current page window (N2)**: implement the spoiler warning gate (with session opt-out) and the non-modal split code-and-values inspector with `+25 more lines`, variable cross-highlighting, and `Edit stats…` shortcut.

## Q15 Trade-offs

**What the design gives up or makes harder**:
- **Larger minimum footprint**: increases default window size from 720 × 380 to 920 × 540 (min 780 × 440) to fit the Games sidebar, filter bar, and Selected Backup Panel cleanly.
- **No pre-backup modal gate (P1)**: clicking `Back up now` creates an unlabeled backup immediately with no Cancel step; this is safe because creating a backup is non-destructive and easily renamed or deleted.
- **More UI code**: custom `Toplevel` dialogs, clickable `tk.Frame` game cards, inline rename, and three richer secondary windows roughly double GUI code volume compared to the current 760-line file, making a split into 2–4 UI modules worthwhile.
- **Whole-row Live highlight**: due to Tk `Treeview` limits, the Live backup row is tinted green across all columns rather than only in the `Live` cell.

**Design choices made where the brief left things open**:
- **Default C13 state in P3**: changed from off-at-start to **ON by default** (with a hint when live saves already match an existing backup) to prevent accidental loss of unsaved progress.
- **Running indicator color**: changed from red to **amber** (`● Running`) so red is reserved exclusively for actual errors (`Check failed`, `Backup failed`).
- **Double-click action**: assigned to **Edit stats (P6)** rather than Restore so double-clicking is always safe and works even while the game runs.
- **Spoiler warning persistence (N2)**: shows every time by default with an unchecked **session-only** opt-out that resets when the app closes.
- **Current page line count (N2)**: defaults to **40 lines** (covering the current choice block without over-spoiling later scenes) with an explicit `[+25 more lines]` expander.
- **Stats window N3**: included both `Read from` (live or any backup) and `--all`.
- **Feedback split**: kept only P10, P3, P5, N2 gate, and `Restore failed` as modal dialogs; moved all other confirmations and errors inline plus into an Activity Log.
- **Single-file structure**: recommended splitting the GUI into small modules while leaving all save/backup backend modules untouched.

**Questions for the user**:
1. Do you want the Games sidebar always visible even when only one game is installed, or auto-hidden when there is only one game?
2. Are you happy with `Back up current saves first` (C13) defaulting to ON inside P3, or do you prefer keeping it OFF by default?
3. Would you rather double-clicking a backup row open `Edit stats…` or `Restore…` (when not blocked)?
4. Do you prefer the GUI to stay in one Python file, or is splitting dialogs/windows into a small `ui/` package welcome?
