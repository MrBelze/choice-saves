Evidence for T55 (Recheck configs against the guard fixes), v1.1

Date: 2026-12-12. Tool at commit `2788c17` (T54), compared with `main` at `e0116db` (before M19). The configs in `games/` are not changed.

## Result

T52 (Two subtracts under one guard), T53 (Guards from earlier branches of an if) and T54 (Guards inside gosub subroutines) change no suggested limit for the four configured games. Every configured limit equals the suggestion, before and after M19. The config check lists only save values above configured caps. Each of those values comes from an edit of the save, so every verdict is "config right".

## Method

- Ran `./choice-saves stats <id> --all` and `./choice-saves stats <id> --draft` for bloodmoney, wayhaven1, wayhaven2 and wayhaven3, with the code from `main` and again after each of T52, T53 and T54. All four reports and drafts are identical.
- Compared every subtract's guard floor (`SetOp.guard`) from `main` with the one after T53, for all four games. T54 changes only the best-path walk, not these floors. No floor changed:

  | Game | Subtracts | Guarded |
  |---|---|---|
  | bloodmoney | 85 | 4 |
  | wayhaven1 | 19 | 18 |
  | wayhaven2 | 17 | 17 |
  | wayhaven3 | 19 | 19 |

- T54 can only change a scene that subtracts inside a `*gosub` subroutine. None of the four games does.
- D03 (Gosub and goto inside a guarded block): none of the four games has a `*gosub`, or a `*goto` back to an earlier line, inside a block guarded on a stat that the block subtracts from.
- Traced each save value above a configured cap through the backups in `~/.local/share/choice-saves/<game id>/`, reading `backup.json` and the `state` file of each backup.

## Save values above configured caps

All three Wayhaven books. Each listed stat was raised by an edit, so its save value says nothing about what a playthrough can reach. The editor checks only the stats you change, so these saves still open, and these stats can only be lowered. docs/evidence/T39-reachable-limits.md (Live saves above the new caps) records that the user accepted this.

| Game | Stats over the cap (save / cap) | Edit that set them |
|---|---|---|
| wayhaven1 | mayor 4/3, captainr 8/4, adamf 31/19, natef 73/25, felixf 51/24, masonf 47/19 | `2026-11-29_212824`, the "stat bump" edit (mayor and captainr also `2026-11-29_145206_2`) |
| wayhaven2 | nater 26/9, adamf 109/33, felixf 162/41, masonf 169/37, natef 153/39, agency 31/7, bobbynewr 12/8, captainr 24/7, mayor 12/6, motherr 10/4, verdar 13/5 | `2026-11-30_131414`, the "stat bump" edit |
| wayhaven3 | nater 11/10, felixf 62/55, natef 55/54, agency 11/10, bobbynewr 18/17 | `2026-12-01_220433` ("changeme (lowered to caps)") set them to the caps in chapseven, and later chapters added to them |
| wayhaven3 | sin 11/7 | none in the app; see below |

### Book Three `sin`

Verdict: config right. The cap of 7 is the most one playthrough can reach. The save went over it because `sin` was raised outside the app.

- The scenes set `sin` only in chapthree (lines 935, 1730, 2689, 3297), chapthirteen (770, 924, 965, 1134, 1168, 1192), chapeighteen (479, 1052, 1335) and chapnineteen (1834), always by `+1`. chapthirteen line 1251 resets it to 0. The tool's best path gives `max 7 = start 0, chapthree +1, chapthirteen +3, chapeighteen +2, chapnineteen +1`.
- Backups `2026-12-01_212406` (chapfive) to `2026-12-01_214044` (chapseven) hold `sin` 1. Backup `2026-12-01_220302` ("changeme"), still in chapseven, holds `sin` 7. No scene line between chapfour and chapseven sets `sin`, and no edited backup changes `sin`. So the save file was changed by hand, for example with **Open save file**, between 21:40 and 22:03 on 2026-12-01. Commit `c8a9281` had added `sin` to the config, with the cap 7, at 21:47.
- Play from there matches the tool: 9 in chapfifteen (`2026-12-03_181824`, after chapthirteen's up to +3) and 11 in chapnineteen (`2026-12-03_182138`, after chapeighteen's up to +2).

### Book Three `falk`

`falk` is not configured, so the config check does not list it. The report lists it under "Save values outside the suggested limits" (13, suggested 0 to 10). It has been 13 since chapone (`2026-12-01_184333`), because it came from the imported Book Two save (T29, Real-game check of the stats tool).
