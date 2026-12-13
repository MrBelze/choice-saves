# Stats tool: design

Design for M09 (Stats tool), tasks T22 to T30 in `TODO.md`. Status: decided on 2026-12-01, not yet built.

`choice-saves stats` reads a ChoiceScript game's scene files and a save. It lists every declared stat with its values and suggests a min and max for each. It can also draft the `stats` list for a `games/<id>.json` config and compare an existing config with its suggestions. It works for any ChoiceScript game, with or without a config, and it never writes a file.

## Decisions

- **Interface: a CLI subcommand.** The output is a report that the user reads, copies from (the draft JSON) and redirects to a file. It must work for games with no config, and the GUI only knows configured games. It needs no display or Tk. The analysis returns plain data, so a GUI button can call it later. The GUI does not change.
- **Start values: the best single path through `startup.txt`.** `startup.txt` can hold alternative recap and premade paths (Wayhaven Books Two and Three) or a whole chapter (Book One), so summing its increases overstates start values. Other scenes used the sum rule from T18-T21 until T38 (Best path through every played scene) applied the best path to every scene; see [Walking the scenes](#walking-the-scenes-t38).
- **Save import only through `imports_from`.** `*restore_game` ends a path, so a game's own import is not followed. Until T40, limits came from the game's own files only and gave lower caps than `games/wayhaven2.json` and `games/wayhaven3.json`, which were based on imported saves. Now a config's `imports_from`, or `--import-from`, carries the earlier game's limits; see [Imported saves](#imported-saves-t40). The tool reports differences from configs and does not change them.
- **Read only.** The new modules open files only for reading (`"rb"`, `read_bytes`) and print to stdout. Tests snapshot every input folder before and after a run.

## Facts from the real games

Read-only check of Blood Money and Wayhaven Books One to Three on 2026-12-01:

- All four builds are Electron apps with `resources/app.asar`. Scenes are in `deploy/scenes/` as `.txt` files plus compiled `.txt.json` files (`{"crc", "lines", "labels"}`). Only `node_modules/steamworks.js` is unpacked.
- Number of `.txt` scenes: Blood Money 17, Book One 26, Book Two 28, Book Three 36.
- `deploy/scene.js` is the game's own interpreter. The `*create`, `*set` and `*stat_chart` rules below follow `Scene.prototype.create`, `Scene.prototype.set`, `Scene.prototype.parseStatChart` and `Scene.tokens` there.
- Book Two's `startup.txt` (9,472 lines) offers five recap or premade paths and "Import character from Book One". Summing every `+N` in it gives adamf +159. Book One's `startup.txt` holds all of chapter one.
- In Book Two, no scene changes adamr, nater, felixr, masonr, verdar or teamunity. Their values come only from an imported Book One save.
- `choicescript_stats.txt` has a cheats menu with `*set` lines, and `screenshots.txt` sets stats to fixed values. Neither scene is reached from `*scene_list`.
- Guards look like `*if (captainr >=0)` on the line above `*set captainr -1` (Book Two, `chapterone`). Many decrements depend only on other stats, for example Blood Money `security` at `7-loyalty:1747` under `*if mystical >=50`.

## asar format

| Bytes | Content |
|---|---|
| 0-3 | uint32 little-endian, always 4 |
| 4-7 | uint32 `H`: size of the header pickle |
| 8-11 | uint32: size of the header pickle payload |
| 12-15 | uint32 `N`: length of the JSON index |
| 16 to 16+N | JSON index, UTF-8 |
| from 8+H | file data |

In the index, a folder is `{"files": {name: entry}}`. A file is `{"size": int, "offset": "<decimal string>"}`, where the offset counts from the start of the file data. A file with `"unpacked": true` is stored at `app.asar.unpacked/<path>` next to the asar. Entries with `"link"` are symlinks and are skipped. Other keys, such as `"executable"` and `"integrity"`, are ignored.

## Modules

New, all under `choicesaves/`:

| Module | Task | Role |
|---|---|---|
| `asar.py` | T22 | `read_index(path) -> dict[str, AsarEntry]` and `read_file(path, entry) -> bytes`. Checks that the header and every offset are inside the file. Refuses unpacked paths that leave `app.asar.unpacked/`. |
| `gamefiles.py` | T22 | `load_scenes(install_dir) -> GameSource(description, scenes)`, where `scenes` maps a scene name without `.txt` to its text. See "Finding scenes". |
| `choicescript.py` | T23 | Line parser and `parse_game(scenes) -> Game`: declared stats, `scene_list`, played and unplayed scenes, one `SetOp` per `*set` on a declared stat, `ChartRow` records and game-level warnings. `classify_set()` is shared with `flow.py`. |
| `flow.py` | T24 | Control flow of one scene. `start_ranges(game, scene="startup", starts=None, labels=()) -> dict[stat, PathRange(high, low, code, detail, top, bottom)]`; `starts` gives each stat's (high, low) on entering the scene, `labels` are other ways into the scene (T44), and `top`/`bottom` are the extremes at any point of the path (T38). `high` or `low` is `None` when the path analysis cannot bound it; `code` says why (`loop`, `flow`, `expr`, `fairmath`) and the caller falls back to the sum. `can_finish(lines) -> bool` (T45) says whether a scene can end as `*finish` does. |
| `statlimits.py` | T25, T28 | `suggest(game, start=None) -> dict[stat, Suggestion(stat, kind, min, max, start, basis, reasons)]`, where each reason is `Reason(code, text)`, and in T28 `compare_config(specs, declared, suggestions, saves) -> list[Finding(stat, kind, text)]` and `outside_suggested(suggestions, saves) -> list[Finding]`. `next_scenes(game) -> dict[scene, tuple[scene, ...]]` (T45) gives the walked scenes each walked scene can lead to, and `scenes_before(game)` (T46) the scenes the walk starts each one from; see Scene order. |
| `statcli.py` | T26-T28 | Arguments, game and save lookup, the report table, `--draft` and the config check section. |
| `cli.py` | T26 | If `argv[0] == "stats"`, runs `statcli.main(argv[1:])`, otherwise `gui.main(argv)`. Imports `gui` lazily, so `stats` needs no display. |

Changed:

- `choice-saves` and `choicesaves/__main__.py` call `choicesaves.cli.main`. `choice-saves` and `choice-saves --games-dir X` keep working as before.
- `savefile.py` gets a public `read_stats(raw, file_name) -> dict`, a wrapper over `_load`. It does not run the byte-exact check; the editor still does.
- `tests/conftest.py` gets `make_asar(path, files, unpacked=())`, which builds a small asar in `tmp_path`.
- `tests/fixtures/testgame_scenes/*.txt`: hand-written synthetic scenes. They are not in `tests/fixtures/testgame/`, because `tests/test_restore.py` reads every entry next to the save folder as a file. They declare the stats in the existing synthetic save (chapter, forceful, devious, mystical, health, otavia and others) plus counters that cover each rule below. In that save, mystical is 35 in `state` and 41 in `statetemp`, which tests the Temp column.

Unchanged: `config.py`, `backups.py`, `restore.py`, `editor.py`, `gui.py`, `fsutil.py`, `gamecheck.py` and `games/*.json`. The install folder of a configured game is `executable.parent`, so configs need no new field.

Tests never use real game files or saves. Local copies for comparison go in the gitignored `reference/` folder.

## Finding scenes

`load_scenes(install_dir)` tries these in order and uses the first that has a `startup` scene:

1. Electron builds use `resources/app.asar`: its root, or else its shallowest `scenes` folder that has a `startup` scene.
2. NW.js builds use `package.nw` in the install folder, by the same rule. The tool reads zip entries directly with `zipfile`. An unpacked `package.nw` folder follows the same depth and symlink rules as a plain folder.
3. Plain builds use the install folder itself or the shallowest `scenes` folder below it.
4. For single-file builds, the tool checks `.html` and `.htm` files directly in the install folder in filename order. It reads the JSON object assigned to `allScenes` in an inline script without executing JavaScript, and passes over assignments that are not JSON. Each key is a scene name and each value contains a `"lines"` list.

On disk the search goes at most 6 levels below each root and skips symlinked folders. For separate scene files, `.txt` wins over `.txt.json`. For a compiled-only scene, including `startup`, the tool reads the JSON `"lines"` list.

Scenes are found by listing, never by name, because scene names differ per game (`chapterfive.txt`, `1-casimira.txt`). If no `startup` scene is found, the error lists every place that was tried.

## CLI

```
choice-saves stats GAME_ID [--save-dir DIR] [--game-dir DIR] [--stat NAME]... [--all] [--draft] [--games-dir DIR]
choice-saves stats --game-dir DIR [--save-dir DIR] [--prefix PREFIX] [--stat NAME]... [--all] [--draft]
```

- With a game id, the install folder is the config's `executable.parent` and the save folder is its `save_dir`. Both can be overridden. For example, `--save-dir ~/.local/share/choice-saves/<id>/<backup>/remote` reads a backup.
- Without a config, the file prefix comes from the one file in the save folder named `<prefix>state` whose key line matches its name. If there is more than one, the error lists them and asks for `--prefix`. `--save-dir` is optional; without it, the value columns are empty.
- The table shows every numeric declared stat. Stats-screen rows come first, in screen order, then stats that played scenes change or the config lists, A to Z. Other stats that no played scene changes go in one short list below the table. The Temp column is filled only where `statetemp` differs from `state`. `--all` adds text and true/false stats and the save keys that are not declared, such as `choice_*` and `sceneName`.
- `--stat NAME` limits the report to the named stats and adds a "How the limits were found" section with each stat's kind and basis.
- `--draft` prints only JSON on stdout, one stat per line as in `games/*.json`. A note on stderr gives the number of entries and names the uncertain ones. With `--stat`, the draft holds exactly the named numeric stats, even ones the default rule leaves out.
- With a config, a "Config check" section follows the table. It lists configured stats the game does not declare or declares as text, limits that differ from the suggestions (rounded outward, as in the draft), save values the configured limits do not allow, and stats missing from a save. A config that matches says so in one line. An extra line names the numeric stats on the stats screen that the config leaves out. With `--stat`, the check covers only the named stats.
- "Save values outside the suggested limits" lists every numeric stat whose `state` or `statetemp` value is outside its suggestion, with or without a config. Such a value was either reached by the game, which means the suggestion is too low, or set by an edit.
- Then come "Uncertain suggestions" (one line per reason), "Warnings" (the game-level notes) and the lists of scenes used, not used and read for the stats screen. A save that is missing or cannot be read is reported under the Save line, and its columns show `-`.
- The exit code is 0 when the report is printed and 1 on input errors, such as no scenes found or an unknown game id.

## Parsing rules

### Lines

Split the text on `\n`, strip `\r` and remove a leading BOM. The indent is the number of leading whitespace characters. A command matches `^\s*\*(\w+)\s*(.*)$` and is lowercased. Blank lines and `*comment` lines are skipped. Stat names are not case-sensitive and are stored in lowercase (`*set Charming 67` sets `charming`).

### `*create`

Only in `startup.txt`. The arguments match `^(\w+)\s*(.*)$`. The value is one token:

- a number, with an optional `-`: kind number
- a `"string"` with `\` escapes: kind text
- `true` or `false`, any case: kind boolean

Any other value gives kind unknown and a warning.

### `*scene_list` and played scenes

The scene list is the indented lines after `*scene_list`, each stripped of a leading `$` (purchase marker) and whitespace.

Played scenes are the scene list plus every scene reached from a played scene by `*goto_scene`, `*gosub_scene` or `*redirect_scene` (the first word of the arguments) or listed under `*goto_random_scene` (each indented line, after any `*allow_reuse` and `*if (…)` prefixes), repeated until no new scene is found. A computed target (`{…}`) gives a game warning, and so does a target scene that does not exist. Only played scenes count for limits. The report lists the others as "not used for limits".

### `*set`

ChoiceScript has no token for a negative number, so `*set x -1` subtracts 1. An operator right after the target applies to the target's current value.

1. The target is the first token, a `\w+` name, lowercased. `{…}` and `name[…]` targets and `*setref` are computed targets. They give one game warning ("any stat may change at …") and no per-stat op.
2. The rest of the line, after optional whitespace (so `*set natef+1` also works):

   | Rest of line | Op |
   |---|---|
   | `%+ N`, `%- N` | fairmath; with a non-literal amount, fairmath with a computed amount |
   | `+ N`, `- N`, `N` a literal number | add or subtract N |
   | `+` or `-` followed by anything else | add or subtract a computed amount |
   | starts with `*`, `/`, `^`, `&` or `modulo` | other |
   | a literal number | absolute N |
   | a literal string, `true` or `false` | absolute non-number (a type change on a numeric stat) |
   | anything else, such as a variable or `(100 - delgados)` | expression |

3. `*input_number var a b` and `*rand var a b` with literal bounds are a range set [a, b]. With other bounds they are an expression.
4. If a scene declares `*temp` with a stat's name, sets in that scene change the temp. The op is skipped and the stat gets the `shadow` mark.
5. **Guard.** For a subtract, walk up the enclosing lines with less indent: `*if`, `*elseif`, and option conditions in `*if (c) #…` and `*selectable_if (c) #…`. Split each condition on top-level `and` and strip parentheses. Look for `stat > k`, `stat >= k`, `stat = k`, `k < stat` or `k <= stat`, where `k` is an integer. The floor is `k+1-d` for `>` and `k-d` for `>=` and `=`. The highest floor wins. An `or` part or no match gives no floor; with no floor from any enclosing line, the subtract is unguarded.
   - In an `*elseif` or `*else` branch, the earlier `*if` and `*elseif` conditions of the same chain are false (T53). Split each of them on top-level `or` instead, because every `or` part of a false condition is false; an `and` of two or more parts gives nothing. A false `stat < k` or `stat != k` gives the floor `k-d`, a false `stat <= k` gives `k+1-d`, and the mirrored forms `k > stat` and `k >= stat` count the same. The branch's own condition counts as above.
   - `d` is the most the stat can fall from the condition line through this subtract, because the game checks the condition once (T52). It counts every subtract of the stat in the condition's block that can run first, this one included. An `*if` chain counts as its largest branch and a `*choice` as its largest option. Earlier branches of the same chain and other options of the same choice are left out, because they cannot run on the same pass. Increases are left out, which can only lower the floor.
   - A change of the stat on the way that is not a literal add, such as a literal `*set`, `*rand` or `*input_number`, gives no floor from that condition.
6. **Subroutines.** An op in the label section of a `*gosub` target counts once per static `*gosub` call site of that label. The label section runs from `*label L` to the next label at the same or lower indent and must contain a `*return`. An op in a scene reached only by `*gosub_scene` counts once per call site. Both get the `subroutine` mark.

### `*stat_chart`

Read from `choicescript_stats` and from any unplayed scene it reaches by `*goto_scene` or `*gosub_scene`.

- Rows are the lines at the first indent level below `*stat_chart` and match `^(text|percent|opposed_pair)\s+(.*)`.
- `percent` and `text`:
  - No space in the rest: the variable and the label are the same.
  - The rest starts with `(`: the variable is the text up to the matching `)`. The label is what follows, or the variable when nothing follows.
  - Otherwise: the first word is the variable and the rest is the label.
  - A following line with more indent is a definition, not the label. `percent Faces` followed by an indented `Faces Strength` has the label "Faces".
- `opposed_pair var`:
  - One more-indented line: the left label is `var`, the right label is that line.
  - Two lines at the same indent: left label, then right label.
  - The second line indented deeper than the first: lines 1 and 3 are the labels, lines 2 and 4 their definitions.
- `[b]` and `[i]` tags are removed from labels. `${…}` is kept as written.
- A row inside an `*if` block is marked conditional. If a stat has several rows, the first one counts.
- A declared stat that appears on the stats screen only in an `*if` or `*elseif` condition gets bar `condition` and no label. Example: Book Two shows adamf only through `*if (adamf <= 3)`.
- A declared stat that appears only inside a row's parenthesized expression, such as `percent (forceful + legacy) Total`, gets bar `expression` and no label.
- Rows for variables that are not declared stats, such as `choice_purchased_cheats`, are dropped.

### Best path through one scene (`flow.py`)

First built for `startup.txt` (T24); since T38 it runs on every played scene.

The tool builds a tree from the indentation, then a graph with one node per executable line.

- `*if`, `*elseif` (also spelled `*elsif`, as the interpreter allows), `*else`: an edge to each branch. Without `*else`, also an edge past the chain. The end of a branch goes past the whole chain.
- `*choice`, `*fake_choice`: an edge to each `#` option. An option can be wrapped in `*if (c) #…`, `*selectable_if (c) #…`, `*hide_reuse`, `*disable_reuse` or `*allow_reuse`, or sit inside an `*if` block within the choice. The end of an option body goes past the choice block. This also covers `implicit_control_flow`.
- `*goto L`: an edge to `*label L`. A missing label, `*goto {…}` or `*gotoref` makes the flow unclear.
- `*gosub L`: one node whose effect is the best path from L to a `*return`, worked out once per label, and in the low pass of a stat with a guarded decrease once per value of the stat at the call (T54). Recursion makes the flow unclear.
- `*finish`, `*goto_scene`, `*goto_random_scene`, `*ending`, `*restart`, `*redirect_scene`, `*restore_game` and `*restore_checkpoint` end the path, and so does the end of the file. `*gosub_scene` returns to the next line, so the path goes on; the called scene's changes are counted with the other scenes.
- A `*gosub` whose subroutine can end the scene also leads into the subroutine, so paths that end there count too.
- A `*goto_scene` or `*redirect_scene` from a played scene to `<scene> <label>` is another way into the scene (T44). The path starts at the top and at each such label, and the result is the highest high and the lowest low of those starts. A label that does not exist makes the flow unclear.
- Conditions are ignored, so every branch counts as possible. Lines that no start of the scene can reach are ignored.
- Guards still count on the low side (T31). After a guarded decrease, the low value is the higher of the path's value and the guard floor, and a loop whose decreases are all guarded is bounded by those floors. A `*gosub` outside a loop runs its subroutine from the stat's lowest value at the call, so guards inside the subroutine count too (T54). A `*gosub` inside a loop has no single value at the call, so its subroutine's guards are left out, which can only make the low value lower.
- Effects, for each stat that the scene changes: add d, absolute c, range [a, b]. An expression makes the stat's result unknown, and the stat falls back to the sum.
- The tool finds strongly connected components without recursion, because the scene can be thousands of lines long. A cycle that contains a positive add makes the high value unbounded, and a negative add makes the low value unbounded. Either case falls back to the sum and gets the `loop` mark. Inside a loop, steps that move the stat in the safe direction are left out, so the other bound can be one or more steps looser than the true value. Otherwise a max-plus pass and a min-plus pass in topological order give the high and low values, starting from the `*create` value.

### Imported saves (T40)

`suggest(game, imported, source)` takes each stat's (min, max) in a save the game can import. The stats command gets them from the earlier game's config (`imports_from` or `--import-from`), whose own suggestions follow its own `imports_from` first; a loop is an error.

- The walk runs again over the walked scenes without `startup`, each imported stat starting at its imported min (low side) and max (high side). The suggestion is the wider of that and the normal walk, which covers a player who does not import.
- Fairmath stats keep 0 to 100. A stat this game never changes gets kind `imported` with the imported range, unless that range is just its start value.
- This is the rule T39 applied by hand; `games/wayhaven2.json` and `games/wayhaven3.json` match it.

## Limit rules (`statlimits.py`)

Only numeric declared stats get suggestions. Ops come from played scenes.

### Walking the scenes (T38)

Before T38, only `startup.txt` got a best path and every other scene was summed. That added up branches that exclude each other: Wayhaven Book Three `sin` came out 0 to 14, where one playthrough reaches at most 7.

- The walked scenes are the played scenes in `game.played` order (`*scene_list`, then scenes found by jumps), except those reached only by `*gosub_scene`.
- Each stat starts at its `*create` value. For each walked scene that changes it, `flow.py` gives the best path's end values (high, low), starting from the end values of the scenes that lead into it (see [Scene order](#scene-order-t45-t46)), and the extremes at any point of the path (top, bottom). A step can be undone later in the same scene, so the extremes, not the end values, become the limits.
- A scene whose path gives no bound for a side (a loop, unclear flow, an expression or computed amount) is summed on that side, as before T38: the max adds all its increases to the higher of the current value and its literal sets, and the min follows its guard floors, or subtracts all its decreases if one is unguarded.
- Scenes reached only by `*gosub_scene` are summed after the walk, each change counted once per call site. The sum starts from the highest high and the lowest low of the scenes the game can end in.
- A `*gosub_scene` into a walked scene (Blood Money calls `1-casimira` labels such as `silviancommit` from other scenes) runs code the walk does not reach from the top. The lines reachable from the called label are summed after the walk, once per call site, with the `subroutine` mark.
- If a `*goto_scene`, `*redirect_scene` or `*goto_random_scene` goes back to the same or an earlier walked scene, scenes could repeat, so every scene after `startup` is summed, marked `loop`.
- Checked on 2026-12-01 against every backup: no value of a stat that was never edited lies above the new max, except Book Three `falk` and `scombat`, which came from an imported save (see T29).

| Kind | When | Suggested min and max |
|---|---|---|
| fairmath | any `%+` or `%-` op | 0 and 100. The game's `fairAdd` and `fairSubtract` keep results within 1 to 99, and fairmath on a value outside 0 to 100 stops the game with an error, so a fairmath stat's max must not go above 100. Marked `mixed` if the stat also has plain add or subtract steps, a literal set or range outside 0-100, or a start value outside 0-100. A literal set inside 0-100 is not a mark. |
| counter | add, subtract, absolute or range ops, and no fairmath | the highest and lowest value at any point of the walk (see Walking the scenes). Summed scenes are marked with the path's reason, and their unguarded decreases with `unguarded`. |
| constant | no op in any played scene | the start value for both, with the note "not changed by this game's scenes (may come from an imported save)" |
| unknown | only expression, other or text ops | the start value for both, marked `expr`, `other` or `type` |

Each suggestion has a `basis` text that lists the scenes on the path to the extreme that moved it, such as `max 7 = start 0, chapthree +1, chapthirteen +3, chapeighteen +2, chapnineteen +1; min 0 = start 0`. A summed scene is followed by `(summed)`.

### Scene order (T45-T46)

Before T46, the walk chained the walked scenes in `game.played` order, as if every one were played. When a choice or a `*goto_random_scene` picks one of several scenes, a later alternative started from the end values of an earlier one, so the min could come out too high and the max too low. Found during T44 (Fix the code review findings) and deferred as D02.

Example: `*scene_list` is startup, ch1, a, b, ch2, and `x` starts at 10. ch1 offers `*goto_scene a` or `*goto_scene b`. a sets `x`, then `*goto_scene ch2`. b sets `x`, then `*finish`, which leads to ch2.

| a | b | Before T46 | Game reaches, and T46 suggests |
|---|---|---|---|
| `*set x +40` | `*set x -4` | 10 to 50 | 6 to 50 |
| `*set x -40` | `*set x +4` | -30 to 10 | -30 to 14 |

Which scene can follow which (T45, Find which scene can follow which): `statlimits.next_scenes(game)` gives, for each walked scene, the walked scenes the game can go to next.

- `*finish`, and running past the last line, lead to the next `*scene_list` entry. The engine maps each list entry to the one after it (`navigator.js`, `nextSceneName`) and calls `finish` when a scene runs past its last line (`Scene.prototype.execute`). `*finish` in the last entry or in a scene outside the list ends the game.
- `flow.can_finish(lines)` says whether a scene can finish: it has a `*finish` line, or a line that can run past the end of the file. A `*goto` the flow cannot follow counts as a way to the end.
- `*goto_scene`, `*redirect_scene` and `*goto_random_scene` lead to their targets. `*gosub_scene` comes back, so it leads to no new scene. `*ending`, `*restart`, `*restore_game` and the other ends lead nowhere.
- Every line counts, reachable or not, as in the played-scene and back-jump checks. An extra line can only add a next scene, so a scene can only start from a wider range.
- A walked scene that no path from startup reaches follows the scene before it in order, which is where the walk starts it today. This covers a scene entered only by a computed jump (`*goto_scene {…}`) or only from a scene reached by `*gosub_scene`. The first such scene in order is linked in first, so the scene before it is always reached.

Walking that order (T46, Walk the scene order):

- `statlimits.scenes_before(game)` gives, for each walked scene, the scenes the walk starts it from: the walked scenes that lead into it. After a back jump every scene follows the one before it in order, because the scenes after startup are summed anyway.
- The walk goes through the scenes in `game.played` order, which puts each scene after the scenes that lead into it. A scene starts from the highest high and the lowest low of the scenes before it, the first in order on a tie.
- A scene's values can only rise with a higher start and fall with a lower one, so starting from the highest high gives the highest value the scene can reach. The limits are the highest and lowest value in any scene.
- The basis traces the path from the first scene that reaches the extreme back to startup, through the scenes its entering values came from, and names each scene on that path that moved the extreme.
- With an imported save (T40), the import walk skips startup's changes, so the scenes startup leads to start from the imported values.

Checked on 2026-12-04: in Blood Money and Wayhaven Books One to Three, every walked scene is in `*scene_list` and `next_scenes` gives only the next walked scene. Their `choice-saves stats` reports are the same before and after T46.

## Uncertainty marks

| Mark | Meaning |
|---|---|
| `expr` | set from an expression or another variable |
| `amount` | fairmath, add or subtract with a computed amount |
| `other` | `*`, `/`, `^`, `&` or `modulo` |
| `mixed` | fairmath plus plain steps or sets |
| `unguarded` | a subtract without a guard in a summed scene |
| `subroutine` | changed by a `*gosub_scene` call, or inside a `*gosub` subroutine of a summed scene, counted per call site (not shown for fairmath stats) |
| `loop` | a cycle in a scene changes the stat, or a scene jump goes back, so the sum is used |
| `flow` | a scene's flow is unclear, so the sum is used for that scene |
| `shadow` | a `*temp` with the same name hides the stat in a scene |
| `type` | a string or boolean is set on a numeric stat |

Game-level warnings cover computed `*set` and `*goto_scene` targets and missing scenes.

## Known gaps

- Conditions are ignored, so a path can combine options that the story keeps apart (for example across chapters), and caps are upper bounds. Summed scenes and `*gosub_scene` calls (counted once per call site) can still be high.
- Expressions are not evaluated (`*set faces (100 - delgados)`).
- `*gosub` and `*gosub_scene` are counted once per static call site. Calls inside loops are not counted more often.
- In the best path through a scene, steps inside a loop that move a stat in the safe direction are left out, so the bound on that side can be loose.
- Computed targets (`*setref`, `{…}`, array indexes), `*create_array`, `*temp_array`, `@{}` and `*params` are not followed.
- Save import (`*restore_game` and the save scenes of earlier books) is not followed, by design. An imported save counts only when `imports_from` or `--import-from` names the earlier game (T40).
- Fairmath with a computed amount is assumed to stay in 0-100.
- Numbers declared as quoted strings count as text.
- The tool cannot read encrypted builds or HTML that constructs its scenes at runtime.
- On the stats screen, `${}` in labels is shown as written, definitions are ignored, and stats shown in other ways (plain text, pages chosen by `*if`) appear only when they are `*stat_chart` rows or conditions.
- In the best path through a scene, guards inside a `*gosub` subroutine called from inside a loop are left out. When the subroutine can lower the stat, the loop is unbounded and the scene is summed instead.
- Guards are found only in comparisons of the stat with a literal number, as `and` parts of a condition that holds or `or` parts of an earlier condition in the chain that does not. `not(…)` is not read.
- When a guard's floor counts the subtracts before it (T52), a `*gosub` inside the guarded block and a `*goto` back to an earlier line of the block are not followed, so the floor can be higher than the game allows.
- A checkpoint scene that every chapter jumps back to makes every later scene summed (see Walking the scenes), so counter limits come out far too high. Lords of Infinity has 35 back jumps: 32 from the chapters to `savegame`, which sends the player on to the next chapter or back to the start of the previous one with the stats it saved, and 3 to `startup`, from character creation and a bad ending. The report names only the first, `premade:405`. Skipping jumps to `startup` would not help; the walk would have to treat `savegame` as a checkpoint instead of a loop. Deferred as D07 (Checkpoint scene jumps sum every scene).

## Sample output

Blood Money, shortened. The values come from a hand scan of the real files and save on 2026-12-01, not from the tool.

```
$ choice-saves stats bloodmoney
Blood Money (bloodmoney)
Game files: ~/.local/share/Steam/steamapps/common/Blood Money/resources/app.asar (17 scenes, 12 played)
Save:       ~/.local/share/Steam/userdata/<account id>/886180/remote (storePSbloodmoneyPS: state, statetemp)
Declared:   420 stats: 125 numeric, 113 text, 182 true/false (--all shows text and true/false)

Stat              Screen                             Start  State  Temp  Suggested    Config     Marks
hotheaded         Hot-Headed / Cold-Blooded (pair)      50     29        0 to 100     -
cutthroat         Cutthroat / Principled (pair)         50     52        0 to 100     -
forceful          Forceful (percent)                    20    100        0 to 100     0 to 100
health            Health (percent)                      60     44        0 to 100     0 to 100
boardroom         Boardroom (percent)                   20     90        0 to 100     0 to 100   mixed
delgados          Delgados / Faces (pair)               70     81        0 to 100     -
faces             Faces (percent, conditional)           0      0        0 to 100     -          expr
inaciasupport     Inacia's Support (text)                0      4        0 to 74      -
security          Prison Security (text)                 0     -3        -26 to 26    -          unguarded
addicthealth      Addicts' Health (text)                 4      3        -13 to 4     -          unguarded
chapter           -                                      0     11        0 to 11      -
… more rows
Not changed by played scenes (start = save value unless shown): accounts_save, addicthealth_save, …

Config check (~/Projects/games/choice-saves/games/bloodmoney.json)
  Limits and save values match the config.
  On the stats screen but not configured: hotheaded, cutthroat, delgados, faces, election_ferro,
    chaos, ghosts_angry, ghosts_contained, addicthealth, attacksuccess, drinkblood, ch3cardgame,
    …

Uncertain suggestions
  boardroom     mixed      fairmath plus 1 plain step (+5 at 5-border:1186); 0 to 100 assumed
  faces         expr       set from an expression at 9-election:34 "(100 - delgados)"; 0 to 100 from fairmath
  security      unguarded  26 decrements with no "security > n" guard (first at 7-loyalty:1747)
  addicthealth  unguarded  13 decrements (17 in total) with no guard (first at 5-border:2277)

Scenes used for limits, best path in order: startup, 1-casimira, … 11-aftermath
Not used: choicescript_description, choicescript_stats, choicescript_upgrade, savegame, screenshots
```

`choice-saves stats bloodmoney --draft` prints a list that starts:

```
[
  {"name": "hotheaded", "label": "Hot-Headed / Cold-Blooded", "min": 0, "max": 100},
  {"name": "cutthroat", "label": "Cutthroat / Principled", "min": 0, "max": 100},
  {"name": "forceful", "min": 0, "max": 100},
  …
]
```

The draft includes numeric stats with at least one fairmath, add or subtract op, in stats-screen order and then A to Z. It writes `label` only when the label differs from `name.capitalize()`, and it has no groups. Limits are rounded outward to whole numbers (min down, max up), because configs need integers. With an import (T40), stats that only the imported save sets, such as Book Two adamr, are included too, with kind `imported`.

## Real-game check (T29)

The differences between the tool and `games/*.json` for the four games, each with a verdict and the scene lines behind it, are in `docs/evidence/T29-stats-tool-real-games.md`. In short: the tool is right for every difference except Book Two adamf's min, which T31 (Guard floors in the startup best path) fixed.
