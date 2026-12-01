Evidence for T39 (Recheck configs against the new limits), v1

Date: 2026-12-01. Tool at commit `7770de6` (T38). The configs in `games/` were changed as recorded below.

## Decision

T38 made the stats tool follow the best single path through every played scene, so its suggestions are now caps a playthrough can reach rather than sums. The user chose to put reachable caps in the configs:

- **Book One** has no import, so its caps are the tool's suggestions.
- **Books Two and Three** allow a save imported from the previous book. Their caps are the previous book's cap, plus the most this book's chapters can add on one path, starting from that cap. `startup.txt` is left out of that walk, because an import replaces the recap. Each cap is also at least the tool's own suggestion for the book, which covers a player who does not import.
- **Blood Money**: all 19 configured stats are fairmath and stay 0 to 100. No change.

The old configs came from summing every increase (T18 to T21), on top of the previous book's summed cap. That is why they were two to four times too high.

## Method

- Ran `./choice-saves stats <id>` for the four games, and `--stat` for the per-scene basis below.
- Books Two and Three: a one-off script (not committed) removed the `startup` ops, set each stat's start to the previous book's cap (min and max in separate runs), and ran the T38 walk (`statlimits._walk`) over the chapters. The previous book's cap is its new config value, or the tool's suggestion for stats it does not configure (Book One `verdar`, `agency`, `bobbynewr`, `motherr`).
- Hand check of one large drop, Book One `adamr` in `chaptertwelve` (sum +6, path +2): the scene's first choice at line 975 gives `+1` at line 977 or line 991, and both go to `chap12_af3`. The choice there gives `+1` at line 1205 or line 1228. The third option at line 1004 skips both and gives at most one `+1` (line 1023 or line 1046). So one path gains at most +2, as the tool says.
- Hand check of Book Three `sin` (0 to 7), traced before T38: see commit `6e5ee0b`.
- Backups: every value in every backup of the four games, for every stat no edit ever changed, is inside the new suggestions. The exceptions are Book Three `falk` and `scombat`, which came from an imported save (T29).

## Book One

| Stat | Config before | Config now | How the max is reached (tool basis) |
|---|---|---|---|
| mayor | 0 to 4 | 0 to 3 | startup +1, chapterfive +1, chaptersix +1 |
| captainr | 0 to 8 | 0 to 4 | startup +2, chaptertwo +1, chapterseven +1 |
| adamr | 0 to 26 | 0 to 11 | chapterthree +1, chapterfive +1, chaptersix +3, chapternine +1, chaptereleven +2, chaptertwelve +2, chapterthirteen +1 |
| nater | 0 to 26 | 0 to 9 | chapterthree +2, chapterfive +1, chaptersix +2, chapternine +1, chaptereleven +1, chaptertwelve +1, chapterthirteen +1 |
| felixr | 0 to 19 | 0 to 9 | chapterthree +1, chapterfive +1, chaptersix +2, chapternine +1, chaptereleven +1, chaptertwelve +2, chapterthirteen +1 |
| masonr | 0 to 19 | 0 to 8 | chapterfour +1, chapterfive +1, chaptersix +2, chapternine +1, chaptereleven +1, chaptertwelve +1, chapterthirteen +1 |
| adamf | 0 to 28 | 0 to 19 | chapterfive +2, chaptersix +2, chapterseven +2, chapternine +3, chapterten +1, chaptereleven +5 (summed), chaptertwelve +3, chaptersixteen +1 |
| natef | 0 to 68 | 0 to 25 | chapterthree +3, chapterfive +3, chaptersix +2, chapterseven +2, chapternine +3, chapterten +2, chaptereleven +5 (summed), chaptertwelve +3, chapterfourteen +1, chaptersixteen +1 |
| felixf | 0 to 46 | 0 to 24 | chapterthree +1, chapterfive +5, chaptersix +2, chapterseven +2, chapternine +3, chapterten +1, chaptereleven +4 (summed), chaptertwelve +2, chapterthirteen +3, chaptersixteen +1 |
| masonf | 0 to 44 | 0 to 19 | chapterthree +1, chapterfour +1, chapterfive +2, chaptersix +1, chapterseven +2, chapternine +2, chapterten +1, chaptereleven +4 (summed), chaptertwelve +4, chaptersixteen +1 |

`chaptereleven` has a loop (`chaptereleven:2315`) that changes the Friend stats, so that scene is summed (mark `loop`), which can only make those caps higher.

Stats Book One does not configure but Books Two and Three import: `verdar` 0 to 5, `agency` 0 to 3, `bobbynewr` 0 to 4, `motherr` 0 to 4.

## Book Two

| Stat | Config before | Config now | Book One cap | Added by Book Two's chapters | Book Two alone (tool) |
|---|---|---|---|---|---|
| adamr | 0 to 26 | 0 to 11 | 11 | +0 | 0 to 0 |
| felixr | 0 to 19 | 0 to 9 | 9 | +0 | 0 to 0 |
| masonr | 0 to 19 | 0 to 8 | 8 | +0 | 0 to 0 |
| nater | 0 to 26 | 0 to 9 | 9 | +0 | 0 to 0 |
| adamf | 0 to 102 | 0 to 33 | 19 | +14 | 0 to 21 |
| felixf | 0 to 153 | 0 to 41 | 24 | +17 | 0 to 24 |
| masonf | 0 to 161 | 0 to 37 | 19 | +18 | 0 to 24 |
| natef | 0 to 149 | 0 to 39 | 25 | +14 | 0 to 21 |
| agency | 0 to 30 | 0 to 7 | 3 | +4 | 0 to 4 |
| bobbynewr | 0 to 11 | 0 to 8 | 4 | +4 | 0 to 5 |
| captainr | -1 to 21 | -1 to 7 | 4 | +3 | -1 to 4 |
| mayor | 0 to 10 | 0 to 6 | 3 | +3 | 0 to 5 |
| motherr | 0 to 10 | 0 to 4 | 4 | +0 | 0 to 4 |
| verdar | 0 to 13 | 0 to 5 | 5 | +0 | 0 to 0 |

"Book Two alone" includes the recap and premade paths in `startup.txt`, which is why it can exceed the chapters' gain.

## Book Three

| Stat | Config before | Config now | Book Two cap | Added by Book Three's chapters | Book Three alone (tool) |
|---|---|---|---|---|---|
| adamr | 0 to 26 | 0 to 11 | 11 | +0 | 0 to 0 |
| felixr | 0 to 19 | 0 to 9 | 9 | +0 | 0 to 0 |
| masonr | 0 to 19 | 0 to 8 | 8 | +0 | 0 to 0 |
| nater | 0 to 27 | 0 to 10 | 9 | +1 | 0 to 1 |
| adamf | 0 to 126 | 0 to 45 | 33 | +12 | 0 to 24 |
| felixf | 0 to 186 | 0 to 55 | 41 | +14 | 0 to 25 |
| masonf | 0 to 181 | 0 to 45 | 37 | +8 | 0 to 21 |
| natef | 0 to 181 | 0 to 54 | 39 | +15 | 0 to 25 |
| agency | 0 to 41 | 0 to 10 | 7 | +3 | 0 to 4 |
| bobbynewr | 0 to 30 | 0 to 17 | 8 | +9 | 0 to 9 |
| captainr | -1 to 26 | -1 to 11 | 7 | +4 | 0 to 7 |
| mayor | 0 to 17 | 0 to 12 | 6 | +6 | 0 to 9 |
| motherr | 0 to 10 | 0 to 4 | 4 | +0 | 0 to 4 |
| verdar | 0 to 13 | 0 to 5 | 5 | +0 | 0 to 0 |

`sin` (0 to 7) is new in Book Three and already matched.

## Live saves above the new caps

The live saves of all three Wayhaven books hold values above the new caps, for example Book Three adamf 127 (cap 45). They all come from the "stat bump" edits (`wayhaven1/2026-11-29_212824`, `wayhaven2/2026-11-30_131414`, `wayhaven3/2026-12-01_153352`), which set stats to the old caps, plus play. The user accepted this. The editor checks only the stats you change, so these saves still open, and those stats can only be lowered.
