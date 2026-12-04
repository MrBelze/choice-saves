Evidence for T29 (Real-game check of the stats tool), v1

Date: 2026-12-01. Tool at commit `4d321ad` (T28). The configs in `games/` were not changed.

## Method

- Ran `./cog-saves stats <id> --all` and `./cog-saves stats <id> --draft` for `bloodmoney`, `wayhaven1`, `wayhaven2` and `wayhaven3`, and `--stat` for the details below.
- Recounted every configured counter's increases in the played scenes other than `startup.txt` with a plain regex (`*set <stat> +N`, any spacing and case, times the call sites of scenes reached only by `*gosub_scene`). All recounts equal the tool's figures.
- Recomputed the best path through `startup.txt` separately for each option of the recap menu, so each start value below names the option it comes from.
- Read-only check: the hash, mode, modification time and size of all 401 files and folders in the four install folders, the four save folders and `games/` were the same before and after the runs.

Verdicts follow the task's rule: limits come from the game's own files, without save import. "Tool" means the tool follows that rule and the config does not. "Config" means the tool is wrong.

## Summary

| Game | Stats whose limits differ | Tool right | Config right |
|---|---|---|---|
| Blood Money | 0 of 19 | - | - |
| Book One | 2 of 15 | captainr, adamr | - |
| Book Two | 15 of 21 | the max of all 15 | the min of adamf |
| Book Three | 15 of 20 | all 15 | - |

One tool error: the best path through `startup.txt` ignores guards (Book Two adamf min). It is now task T31. No suggested max was found too low: every save value above a suggestion came from an edit or from outside the game's scenes.

## Blood Money

No differences. All 19 configured stats are fairmath, 0 to 100 in both, and the `state` and `statetemp` values are inside.

Fairmath in the game's `deploy/scene.js` (`fairAdd`, `fairSubtract`) keeps every result within 1 to 99. It stops the game with an error ("Can't fairAdd to non-percentile value") when it is applied to a value outside 0 to 100. So 0 to 100 is a safe range for fairmath stats, and a config must not allow more than 100.

Note on `boardroom` (mark `mixed`): besides fairmath it has one plain step, `5-border:1186 *set boardroom +5`. From at most 99, that step can reach 104, and a later fairmath step on boardroom would then stop the game. The mark is right to flag it. The config's 0 to 100 keeps edited values safe, and the live save has 90.

## Book One

### captainr: config 0 to 8, tool 0 to 5. Verdict: tool

- `startup.txt:388` is one `*choice` whose options give `+2` (line 396), `+2` (line 406) or `+1` (line 413). One path gets at most +2. T19 added all three (+5).
- Chapters add +3: `chaptertwo:1150`, `chaptertwo:1155` and `chapterseven:135`.
- The decreases (`chaptertwo:1142`, `1168`, `1180` and `chapterseven:157`) are all guarded by `> 0`, so both give a min of 0.
- The live save's 8 came from the "stat bump" edit (`wayhaven1/2026-11-29_212824`, 6 to 8). The earlier 6 came from T17's edit from 2 to 4 (`wayhaven1/2026-11-29_145206_2`) plus play.

### adamr: config 0 to 26, tool 0 to 27. Verdict: tool

The played chapters have 27 steps of +1 on adamr. 26 read `*set adamr +1`, and one, `chapterfive:1015`, reads `*set adamr+1` without a space. T18's count missed that one; T21 found the same form for natef.

### The other 13 match

This includes mayor 0 to 4: +1 on the best path through `startup.txt` and three +1 steps in the chapters.

### Save values above the configured caps

adamf 31 (cap 28), natef 73 (68), felixf 51 (46) and masonf 47 (44). The "stat bump" edit `wayhaven1/2026-11-29_212824` set them to their caps, and play raised them from there.

## Book Two

The chapter increases in the table equal the independent recount and the increases T20 used. Only the start value differs. T20 started from the Book One cap, as in an imported save. The tool starts from the best path through the recap menu in `startup.txt`. "Imported start" is the config's max minus the chapter increases.

Best path per menu option, in menu order: full recap, no recap, short recap, premade with short recap, premade without recap.

| Stat | Config | Tool | Imported start | Tool start | Per menu option (low..high) | Chapter increases | Verdict |
|---|---|---|---|---|---|---|---|
| adamf | 0 to 102 | -1 to 81 | 28 | 7 | -1..6, 0..6, 0..6, 5..7, 5..7 | 74 | max: tool; min: config |
| felixf | 0 to 153 | 0 to 114 | 46 | 7 | 0..7, 0..7, 0..7, 5..7, 5..7 | 107 | tool |
| masonf | 0 to 161 | 0 to 123 | 44 | 6 | 0..5, 0..6, 0..6, 4..6, 4..6 | 117 | tool |
| natef | 0 to 149 | 0 to 88 | 68 | 7 | 0..7, 0..7, 0..7, 5..7, 5..7 | 81 | tool |
| agency | 0 to 30 | 0 to 18 | 12 | 0 | 0 on every option | 18 | tool |
| bobbynewr | 0 to 11 | 0 to 5 | 7 | 1 | 0..1, then 0 | 4 | tool |
| captainr | -1 to 21 | -1 to 14 | 8 | 1 | -1..1, then 0 | 13 | tool |
| mayor | 0 to 10 | 0 to 8 | 4 | 2 | 0..2, then 0 | 6 | tool |
| motherr | 0 to 10 | 0 to 4 | 10 | 4 | 0..4 on every option | 0 | tool |

The premade paths set the Friend counters in one of four alternatives each, for example adamf `+5`, `+6`, `+5` or `+7` at `startup:7586`, `7647`, `7709` and `7769`. That is why their best start is 7, where summing every recap path gives +159. The min of captainr agrees with the config: `chapterone:965`, `1202` and `1257` are guarded by `>= 0`, so −1 can be reached.

### adamf min: config 0, tool −1. Verdict: config

The full recap's only decrease of adamf, `startup:3213 *set adamf -1`, is inside `startup:3212 *if (adamf > 0)`. adamf therefore cannot go below 0 there. The tool's best path ignores conditions, guards included, so it lets the path skip every `+1` and still take the `-1`. That is a tool error. T31 (Guard floors in the startup best path) fixed it on 2026-12-01: the suggestion is now 0 to 81. The same applies to `startup:2280 *set captainr -1`, which has floor 0, but there the chapter guards still allow −1, so the result does not change.

### Not changed by any played scene: adamr, felixr, masonr, nater, verdar, teamunity. Verdict: tool

No played scene sets them; only an imported Book One save gives them values. The configs keep their imported ranges (0 to 26, 19, 19, 26, 13 and 100). With the tool's 0 to 0, the editor could not change them.

### Save values above the configured caps

Eight counters: adamf 109, felixf 162, masonf 169, natef 153, agency 31, bobbynewr 12, captainr 24 and mayor 12. The "stat bump" edit `wayhaven2/2026-11-30_131414` set every configured stat to its cap at the start of Book Two, and play raised them from there. These are not config errors.

## Book Three

As in Book Two, the chapter increases match T21's. The imported start is the Book Two cap. Best path per menu option, in menu order: short recap, no recap, premade with short recap, premade without recap.

| Stat | Config | Tool | Imported start | Tool start | Per menu option (low..high) | Chapter increases | Verdict |
|---|---|---|---|---|---|---|---|
| adamf | 0 to 126 | 0 to 36 | 102 | 12 | 0..12, 0..12, 6..12, 6..12 | 24 | tool |
| felixf | 0 to 186 | 0 to 44 | 153 | 11 | 0..11, 0..11, 7..11, 7..11 | 33 | tool |
| masonf | 0 to 181 | 0 to 33 | 161 | 13 | 0..13, 0..13, 6..13, 6..13 | 20 | tool |
| natef | 0 to 181 | 0 to 42 | 149 | 10 | 0..9, 0..9, 7..10, 7..10 | 32 | tool |
| agency | 0 to 41 | 0 to 12 | 30 | 1 | 0..0, 0..0, 0..1, 0..1 | 11 | tool |
| bobbynewr | 0 to 30 | 0 to 19 | 11 | 0 | 0 on every option | 19 | tool |
| captainr | -1 to 26 | 0 to 8 | 21 | 3 | 0..0, 0..0, 0..3, 0..3 | 5 | tool |
| mayor | 0 to 17 | 0 to 10 | 10 | 3 | 0..0, 0..0, 0..3, 0..3 | 7 | tool |
| motherr | 0 to 10 | 0 to 4 | 10 | 4 | 0..4 on every option | 0 | tool |
| nater | 0 to 27 | 0 to 1 | 26 | 0 | 0 on every option | 1 | tool |

captainr's min: Book Three has no decrease of captainr. The config's −1 is Book Two's min, carried over through import.

Not changed by any played scene: adamr, felixr, masonr, verdar, teamunity. As in Book Two, the verdict is tool, and only an imported save gives them values.

### Save values above the configured caps or the suggestions

- Configured stats: the "stat pump" edit `wayhaven3/2026-12-01_153352` set them to their caps.
- `scombat` (not configured): the save has 100; suggested 0 to 2. Book Three changes it only by five `+1` steps (`startup:2300`, `3137`, `3557`, `3979` and `chapeight:9975`). Book Three has no computed `*set` targets, and `screenshots.txt` is never reached. So 100 came from outside Book Three's scenes. The two backups from the start of Book Three (`2026-12-01_153106`, `2026-12-01_153352`) show 0, and they do not show whether the value came from an imported Book Two save or a hand edit. Not a tool error.
- `falk` (not configured): the save has 13; suggested 0 to 10. `startup:2306` is one `*choice` with `+10` (line 2309), `+4` (line 2313) or nothing. The premade paths give `+7` or set 0 (for example lines 2839 and 3148), and no chapter changes falk. 13 cannot be reached this way, so it also came from outside Book Three's scenes. Not a tool error.

## Drafts

All four drafts pass the config loader's stat checks. They contain every configured stat except those no played scene changes. Their labels come from the stats screen, while the configs use names the user chose, such as "Ava du Mortain Flirt" for adamr. That difference is by design.
