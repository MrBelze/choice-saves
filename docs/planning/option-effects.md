# Option effects: design

Design for T111 (Design the option effects view) in M27 (Current page view). Status: decided on 2026-12-16; T112, T113 and T116 are built (`choicesaves/expression.py`, `choicesaves/option_effects.py`), T114 and T115 are not yet. T112 (Evaluate ChoiceScript expressions), T113 (Read what each option changes), T116 (Walk past checks that change nothing) and T114 (Show option effects in the Current page window) build it. T115 (In-game check: option effects) checks it against the game.

The Current page window ([gui-redesign.md, Current page window](gui-redesign.md#current-page-window-n2)) shows a save's page as code and saved values. This design adds a list of the page's options above the code. For each option the list says whether the game shows it and which values it changes before the next choice, worked out with the save's values.

## Decisions

All decided by the user on 2026-12-16.

- **Follow each option up to the next choice.** A walk crosses page breaks, `*goto`, `*gosub` and scene changes, and stops at the next `*choice`, `*fake_choice` or input.
- **Options above the code.** The code area and the Values table stay as T86 (Current page window) built them.
- **Every option is listed and followed, including the ones the game hides or greys out.** A column says why the game hides one, for example `no: needs reyes >= 45`. This helps before editing stats, at the cost of more spoilers.
- **A walk stops at a value it cannot know.** It shows the changes up to that line and says why it stopped. It does not follow both branches. It passes over a check whose branch changes nothing either way, such as the checks before an `*achieve` (see [Checks that change nothing](#checks-that-change-nothing)).
- **A walk that leaves the scene follows the game into the next scene.** Changes to the old scene's temps are dropped there, because the game starts each scene with new temps.
- **The app runs the game's rules in Python.** The rules below follow `deploy/scene.js` in the game's `resources/app.asar`, as `choicescript.py` and `current_page.py` already do. The app never runs the game's JavaScript and never writes a file.

## How the game saves a page

These facts come from the game's `deploy/scene.js` (Lords of Infinity, read 2026-12-16) and T85 (In-game check: current page).

- The game writes `state` when the player picks an option or clicks a page's button, before it runs the new page (`Scene.prototype.standardResolution` and `resetPage`). So `lineNum` is the 0-based index of the page's first line, and the save's values are from before that page's `*set` lines run. T85 saw a page that starts with `*set fief_prosper%-10`.
- `temps.choice_used` holds the options picked under `*hide_reuse` or `*disable_reuse`, keyed by the 0-based index of the option's own line (`standardResolution`).
- `temps.choice_reuse` is the scene's default reuse mode: `allow`, `hide` or `disable`. A `*hide_reuse`, `*disable_reuse` or `*allow_reuse` line on its own sets it.
- `temps.choice_substack` holds the return points of `*gosub`, and `stats.choice_subscene_stack` those of `*gosub_scene`.
- `temps._choiceEnds` tells the game where an option's lines end (`Scene.prototype.printLoop`). Some games also keep `temps._fakeChoiceDepth`; see [Two versions of the game's rules](#two-versions-of-the-games-rules).
- `temps._looplimit` (1000 by default) is how often one line may run before the game stops with an error.

## The walk

A walk runs scene lines from a start line with a copy of the save's values, as the game's `Scene.prototype.printLoop` does, but prints nothing. It follows indentation, `*if` chains and jumps as the game does. There are two kinds:

1. **The page walk** starts at the save's line, `lineNum` + 1 counted from 1. It stops at the first choice it reaches, which is the page's choice. Its changes are shown as "before the choice", from the save's values.
2. **An option walk** starts at the first line of an option's body with the values the page walk had at the choice. It first does what the game does when an option is picked: it marks the option in `choice_used` when its reuse mode is not `allow`, and deletes the `choice_purchased_` temps. Each option of the page's choice gets one walk, in scene order.

When the page walk stops somewhere other than a choice, there are no options. The window says where it stopped and why (see [Where a walk stops](#where-a-walk-stops)).

### What the game shows

The walk decides each option's status with the values at the choice, following `Scene.prototype.parseOptions`:

| Status | When |
|---|---|
| `yes` | The game shows the option and it can be picked. |
| `no: picked before` | The option's reuse mode is `hide` and `choice_used` holds its line. |
| `no: needs <condition>` | An enclosing `*if` or `*elseif` in the choice is false, or the option's own `*if (<condition>)` is false. The condition is shown as written. |
| `no: line <N> runs instead` | The option sits in an `*elseif` or `*else` branch, and the earlier branch at line N runs. |
| `greyed: picked before` | The option's reuse mode is `disable` and `choice_used` holds its line. |
| `greyed: needs <condition>` | The option's `*selectable_if (<condition>)` is false. |
| `unknown: needs <condition>` | A condition that decides whether the option shows reads a value the app cannot know. |

The walk checks in the game's order and shows the first status that applies: enclosing branches, the option's own `*if`, reuse, then `*selectable_if`. An option's reuse mode is its own `*hide_reuse`, `*disable_reuse` or `*allow_reuse` modifier, or else `temps.choice_reuse`. A choice with groups, such as `*choice colour size`, is not read: the window says so and lists no options. No installed game uses grouped choices (survey of all five on 2026-12-16).

### Running lines

| Lines | What the walk does |
|---|---|
| Text, blank lines, `*comment`, `*label`, `*line_break`, `*print`, `*image`, `*text_image`, `*sound`, `*youtube`, `*link`, `*link_button`, `*stat_chart`, `*share_this_game`, `*more_games`, `*show_password`, `*advertisement`, `*track_event`, `*achieve` | Nothing. It goes to the next line. |
| Startup-only commands: `*create`, `*create_array`, `*scene_list`, `*title`, `*author`, `*achievement`, `*product`, `*ifid`, `*config` | Nothing. |
| `*set`, `*setref`, `*temp`, `*temp_array`, `*delete`, `*delete_array`, `*params`, `*looplimit` | Changes values as the game does. |
| `*rand` | Gives the variable an unknown value. |
| `*hide_reuse`, `*disable_reuse`, `*allow_reuse` on their own | Set `temps.choice_reuse`. |
| `*if`, `*elseif`, `*else` | Run the branch the game runs. |
| `*goto`, `*gotoref`, `*gosub`, `*return` | Jump as the game does, with `temps.choice_substack`. |
| `*goto_scene`, `*finish`, `*finish_advertisement`, the end of a scene | Enter the target scene with new temps. `*finish` and the end of a scene go to the next scene in startup's `*scene_list`. |
| `*gosub_scene`, and `*return` from it | Enter the scene, and come back with the caller's temps, using `stats.choice_subscene_stack`. |
| `*page_break`, `*page_break_advertisement`, `*delay_break` | Count a page when text came before it on the same page, then go on. Text here is a text line or a `*print`, `*image`, `*text_image`, `*link`, `*link_button` or `*stat_chart`. The game skips a page break on an empty page. Also delete the `choice_purchased_` temps, as `resetPage` does. |
| `*feedback`, `*subscribe` | Count a page: the game asks for a rating or an email address, then starts a new page. `*feedback` also sets the `choice_feedback_requested` stat. |
| `*save_checkpoint` | Sets the `choice_saved_checkpoint` stat the game sets. |
| `*check_purchase`, `*restore_purchases`, `*purchase`, `*purchase_discount`, `*check_achievements`, `*check_registration`, `*login` | Give every value the command sets an unknown value. |
| `*choice`, `*fake_choice`, `*input_text`, `*input_number` | Stop. |
| `*ending`, `*restart`, `*abort`, `*end_trial`, `*delay_ending` | Stop: the game ends. |
| `*bug` | Stop: the game stops with an error here. |
| `*restore_checkpoint`, `*restore_game`, `*save_game`, `*script`, `*goto_random_scene`, `*redirect_scene`, `*ai`, `*timer`, and any command not in this table | Stop: the app cannot follow the line. |

A `*fake_choice` reached by a walk is a choice, so the walk stops there. When the page's choice is a `*fake_choice`, each option walk goes on after the choice once the option's own lines end, as the game does. When the save's line is inside a `*fake_choice` option, the walk uses the saved `temps._choiceEnds` to do the same, as `printLoop` does. Reaching the next `#option` line from the body of a `*choice` option is an error in the game ("It is illegal to fall out of a *choice statement"), so the walk stops there.

### Two versions of the game's rules

The installed games use two versions of `deploy/scene.js` (checked 2026-12-16). They differ in how `temps._choiceEnds` marks where an option's lines end:

| Games | `temps._choiceEnds` |
|---|---|
| Lords of Infinity, Wayhaven 1 and 2 | Holds the choice's last line for each option of a `*fake_choice` (or of any choice with `implicit_control_flow`) and for each `*if` line among a choice's options. `printLoop` jumps there only while `temps._fakeChoiceDepth` is above 0 or with `implicit_control_flow`. |
| Blood Money, Wayhaven 3 | Holds an entry for each option of every choice: the choice's last line where the option may end without a `*goto`, else 0. `printLoop` jumps at any non-zero entry and stops with "It is illegal to fall out of a *choice statement" at a 0. There is no `_fakeChoiceDepth`. |

The walk uses one rule for both, so it needs no way to tell the versions apart: at a line with an entry, 0 stops the walk with that error, and any other entry makes the walk go on after the choice's last line. At the page's choice the walk adds entries only for a `*fake_choice` or with `implicit_control_flow`. Both versions give the same result on every path except one: an option of a plain `*choice` whose lines run on into an `*if` line of that choice. Lords of Infinity's rules then run the `*if` line, and Blood Money's stop with an error; the walk runs it. No backup in [docs/evidence/T113-option-effects.md](../evidence/T113-option-effects.md) reaches that case.

### Values

- The walk looks a name up in lowercase, first in temps and then in stats, as `Scene.prototype.getVar` does.
- When the game loads a save, enters a scene or starts a page, it gives each stat that startup's `*create` and `*create_array` lines declare, and that is missing or null, its `*create` value (`SceneNavigator.repairStats`). The walk does the same, so a save that lacks such a stat still reads it. The values where the page walk starts are those after this repair.
- Operators, functions and comparisons follow `Scene.operators` and `Scene.tokens`. T112 (Evaluate ChoiceScript expressions) built the evaluator, `choicesaves/expression.py`. For example, Lords of Infinity saves `time_remain` as the text `"4"`. The game reads it as 4, so `*set time_remain - 1` gives the number 3.
- Some names have no saved value. The game works them out in `getVar` instead:

| Names | Value in a walk |
|---|---|
| `choice_randomtest`, `choice_quicktest` | `false` |
| `choice_subscribe_allowed` | `true` |
| `choice_scene`, `choice_linenum` | The walk's scene, and its 0-based line |
| `choice_saved_checkpoint`, `choice_saved_checkpoint_<slot>` | The stat as `true` or `false` (JavaScript's `!!stat`), so `false` when the save has none |
| `implicit_control_flow` | The saved value, or `false` when the save has none |
| Every other name `getVar` works out, such as `choice_is_steam`, `choice_prerelease`, `choice_release_date` and `choice_time_stamp` | Unknown, because it depends on the device, the store or the clock |

A value is unknown when it comes from `*rand`, from the table above, from a command that asks the store, or from an expression that needs an unknown value. `and` and `or` do not need their right side when the left one decides, and an error in a known value of the expression still stops the walk; the module docstring of `choicesaves/expression.py` gives the rules. A `*set` with an unknown result makes the variable unknown, and the walk goes on. A line that needs an unknown value to decide where to go stops the walk. These lines are a condition, a computed jump target (`{...}` or `*gotoref`) and a `*setref` name. A condition whose branch changes nothing is the one exception; see [Checks that change nothing](#checks-that-change-nothing).

When the game would stop with an error, the walk stops and gives the game's reason. Examples are a name the save lacks ("Non-existent variable"), dividing by zero, fairmath on a value outside 0 to 100, and a missing label. A label that `*goto` or `*gosub` reaches more than `temps._looplimit` times in one scene also stops the walk, as it stops the game. The count goes on from the page walk into each option walk, because the game keeps one count per scene. As a guard against slow pages, any walk also stops after 100,000 lines.

### Checks that change nothing

A walk passes over an `*if` or `*elseif` whose condition it cannot know when the game goes on at the same line with the same values whichever way the condition goes. That holds when both of these are true:

- The branch has only `*achieve` lines for achievements that startup declares, and `*comment` lines. All of them are at the branch's indent, except that a `*comment` may sit deeper.
- No `*elseif` or `*else` follows the branch.

Any other branch stops the walk as before. Text counts toward a page (see `*page_break` in [Running lines](#running-lines)), and `*set` or a jump changes values or the line. The game stops with an error at an `*achieve` for an achievement startup does not declare, and at uneven indents when it skips the branch. When an `*elseif` or `*else` follows, the game falls into it after the branch runs and stops with "It is illegal to fall in to an *else statement", unless the game sets `implicit_control_flow`, which no installed game does.

Lords of Infinity and Blood Money check `choice_achieved_<name>` before most `*achieve` lines, after `*check_achievements` gives those temps values the app cannot know. 149 of their 158 checks pass this rule. The other 9, all in Blood Money, also `*set` a value, `*gosub_scene` or show text ([docs/evidence/T116-achievement-checks.md](../evidence/T116-achievement-checks.md)).

### Changes

- A change is a variable whose value where the walk stops differs from its value where the walk started. Values compare with the game's `=`, so `"4"` and `4` are the same.
- Changes are listed in the order the walk last set them. Each change shows the name, the value before, the value after and the line of the last command that set it. A line in another scene shows as `scene:line`. Values use the Values table's format (`statcli.value_text`). A variable that did not exist before, or that `*delete` removed, shows `-`. An unknown value shows `?`.
- Temps show `(temp)` after the name, because they last only until the scene ends.
- Only stats and the temps of the scene the walk starts in are shown. When a walk leaves that scene with `*goto_scene` or `*finish`, the scene's temp changes are dropped, and temps of later scenes are not shown. Temps of a scene entered with `*gosub_scene` are not shown either.
- Names the game keeps for itself are left out: `sceneName`, `param`, and names that start with `choice_` or `_`.

### Where a walk stops

Each option ends with one "Then" row. The page walk's stop shows in the line above the list.

| The walk stops at | Then row |
|---|---|
| The page's choice again | `then this choice again` |
| Another choice in the page's scene | `then the choice at line 575` |
| A choice in another scene | `then the choice at chap_7 line 40` |
| `*input_text` or `*input_number` | `then asks for text at line N` or `then asks for a number at line N` |
| A command that ends the game, or `*finish` after the last scene | `then the game ends at line N` |
| A line it cannot follow | `stops at line N: <reason>`, for example `stops at line 88: needs roll, which is random (line 80)` |

When the walk turned pages, the row adds how many: `then the choice at line 575, 3 pages on`. A page is a counted `*page_break`, a `*finish` after text, a `*feedback` or a `*subscribe`, each of which the player clicks or answers to go on.

## Window

### Layout

The options list sits above the code, in a vertical `ttk.Panedwindow` so the user can drag the split. It is a `ttk.Treeview` with one parent row for each option and its change rows and Then row as children. Every parent starts open. The example is the worked example below.

```
Current page – Lords of Infinity
+--------------------------------------------------------------------------------------------------+
| Backup: 2026-12-16 19:22:27 · Manual                                                             |
| Scene chap_6b, line 196 to the end of the scene                                                  |
| Choice at line 194, on this page. Nothing changes before it.                                     |
+--------------------------------------------------------------------------------------------------+
| Option or value                                          Before  After  Line  Shown              |
| v "Why would rebellious elements come here?"                            195   no: picked before  |
|     then this choice again                                                                       |
| v "What possible grievances could justify rebellion…"                   224   yes                |
|     then this choice again                                                                       |
| v "I trust you are not the only one the Intendancy…"                    262   yes                |
|     then this choice again                                                                       |
| v "How might I help?"                                                   328   yes                |
|     investigate (temp)                                   false   true   434                      |
|     reyes_support (temp)                                 false   true   435                      |
|     time_remain (temp)                                   4       3      493                      |
|     then the choice at line 575, 3 pages on                                                      |
+=================================== drag to resize ===============================================+
|> 196      *if reyes >= 45                                      | Variable   Value  Lines         |
|  197        "If these agents chose your fief for a reason…     | reyes      100    196 208 …     |
| …                                                               | …                               |
+------------------------------------------------------------------+-------------------------------+
| Line 196 uses: reyes 100                                                                         |
| Find [              ]  [Previous] [Next]   [ ] Match case                                        |
+--------------------------------------------------------------------------------------------------+
```

- **Choice line**: under the scene line. It says where the page's choice is and how many pages on, then the page walk's changes, for example `Choice at line 93, 1 page on. Before it: fief_prosper 50 → 45 (line 36).` When the page walk stops elsewhere, the line says why and the list stays empty, for example `No choice: line 120 asks for text.`
- **Option rows**: the option's text as written after the `#`, its line and its status. An option with no changes has only its Then row.
- **Selecting a row** whose line is in the code area scrolls the code to that line and marks it, as a click on a code line does. Rows for lines in another scene, or above the page's first line, do not move the code.
- **Before** is the value at the choice. The Values table still shows the saved values, which can differ when the page changes values before its choice.
- **Following**: a window that follows the game (T107) reads the options again with each new page.
- The page reader and the walks run together in the window's worker thread. When the reader fails, the code area shows the error as it does now and the list stays empty.

### Spoiler warning

The warning keeps T86's dialog, check box and keys. Only the text and the first button change:

```
Spoiler warning
+------------------------------------------------------------------------------+
|  This window shows what each option on this save's page changes, and the    |
|  game's own code from the page to the end of its scene.                      |
|                                                                              |
|  It can reveal choices you have not seen yet, options the game hides from   |
|  you, the stats they check and what they lead to.                            |
|                                                                              |
|  [ ] Don't ask again until Choice Saves closes                               |
|                                                                              |
|                                           [Show the page]  [Cancel]          |
+------------------------------------------------------------------------------+
```

## Worked example

Lords of Infinity backup `2026-12-16_192227` ("before T85"). Its `state` is in scene `chap_6b` with `lineNum` 195, so the page starts at line 196, inside the option at line 195 that the player just picked. Line numbers are the scene file's, from 1.

Values the walks read, from the save:

| Variable | Value | Where |
|---|---|---|
| `reyes` | `"100"` | stats |
| `intellect`, `charisma` | 100 | stats |
| `idealism` | 69 | stats |
| `reputation` | 99 | stats |
| `lewes_kill` | `false` | stats |
| `fief_anchorage_type` | `"none"` | stats |
| `fiancee_status`, `fiancee` | `"married"`, 77 | stats |
| `investigate`, `reyes_support`, `investigate_leader`, `investigate_action` | `false` | temps |
| `time_remain` | `"4"` | temps |
| `choice_reuse` | `"allow"` | temps |
| `choice_used` | `{"43": 1, "81": 1, "117": 1, "194": 1}` | temps |

**Page walk.** Line 196 `*if reyes >= 45` is true, so its text runs. Line 208 `*if reyes < 45` is false. Line 223 `*goto chap6_2` leads to the label at 193 and the `*choice` at 194. Nothing changes, and no page is turned, so the choice is on the page the game shows.

**Options.**

| Line | Option | Shown | Path | Changes | Then |
|---|---|---|---|---|---|
| 195 | "Why would rebellious elements come here?" | no: picked before (`*hide_reuse`, and `choice_used` holds 194) | 196 true, 208 false, 223 `*goto chap6_2` | none | this choice again |
| 224 | "What possible grievances could justify rebellion against the Crown?" | yes | 225 true (228 true, 238 false), 249 false, 261 `*goto chap6_2` | none | this choice again |
| 262 | "I trust you are not the only one the Intendancy sent on this enterprise." | yes | 263 true (270 false, 281 true, 285 true, 293 false, 295 true, 299 true), 303 false, 327 `*goto chap6_2` | none | this choice again |
| 328 | "How might I help?" | yes, reuse `allow` | 329 `*goto chap6_2a`, 331 true, page break at 358, 359 true, 382 true, 415 `*goto chap6_3a`, page break at 433, `*set` at 434 and 435, page break at 475, 490 false, `*set time_remain - 1` at 493, 494, 551 and 572 false, `*choice` at 575 | `investigate` false → true (434), `reyes_support` false → true (435), `time_remain` 4 → 3 (493) | the choice at line 575, 3 pages on |

This matches T85: the game showed "What possible grievances could justify rebellion against the Crown?" as the page's first option. It also matches T113's expected result: only "How might I help?" changes values.

## Left out

| Idea | Why not now |
|---|---|
| Following both branches of an unknown condition | The user chose to stop and say why. Only a branch that changes nothing is passed over. |
| Passing over a branch that changes nothing when an `*elseif` or `*else` follows it | Without `implicit_control_flow` the game stops with an error when such a branch runs, and no installed game sets it. No achievement check in the installed games has a later branch. |
| Achievements from `*achieve` | They are not values the player can edit. They could be added as rows later. The walk passes over `*achieve` lines. |
| Option text with `${...}` filled in | The window shows code, and the option's line in the code shows the same text. |
| Temps of scenes after the page's scene | The game drops them at the next scene change, and the next choice's own page shows them. |
| Grouped choices (`*choice a b`) | No installed game uses them. |
| Marking in the code which lines a walk runs | Useful, but it changes the code area. It can come after T114. |
