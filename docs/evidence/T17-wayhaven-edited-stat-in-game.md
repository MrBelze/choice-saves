Evidence for T17 (In-game check: Wayhaven edited stats), v1

Date: 2026-11-29. Steam running, Steam Cloud off for app 800600.

## Steps

1. Backed up the current saves as `before in-game check` (`2026-11-29_145206`, scene `startup`, 5 files).
2. Made an edited backup `in-game check` (`2026-11-29_145206_2`) from it, with changes `{"people": ["0", "33"], "science": [10, 40], "mayor": ["0", "3"], "captainr": [2, 4]}`. That covers a text-typed and a number-typed value for both a percent stat and a counter.
3. Restored it with the game closed and no pre-restore backup. `state` and `statetemp` were written; the other three files were unchanged.
4. The user launched the game, opened the stats screen and chose Professional.

The saved page is `startup` from line 1210 to the choice at line 1234. It has no `*set` commands, so replaying it changes none of these stats.

## Result

- The user reported that all four matched: People 33, Science/Technology 40, Mayor Friedman 3, Police Captain 4.
- After the game quit, `state` (sha256 `892b52db…`) and `statetemp` (`efa18b6f…`) were byte-identical to the restored backup. The game rewrote `statetemp` at launch (14:52:45) with the same bytes. Types were kept: people `"33"` and mayor `"3"` as text, science `40` and captainr `4` as numbers.
- Steam's `cloud_log.txt` at launch: `Sync Disabled`, `SHA mismatch with cache - setting local changes` for `state` and `statetemp`, then "need to sync … but not attempting now". It also listed "Need to upload file" for all five files, at launch and at exit, but with sync disabled nothing was uploaded or downloaded for 800600.

## Conclusion

Editing and restoring Wayhaven stats works the same as with Blood Money. The game loads `state`, shows the edited values, and Steam keeps the restored files.
