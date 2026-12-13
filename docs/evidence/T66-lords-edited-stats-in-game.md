Evidence for T66 (In-game check: Lords edited stats), v1.2

Date: 2026-12-13. Steam running, Steam Cloud off for app 2169120. Steam build id 21399680 (game version 1.1.2).

## Steps

1. The user played through character creation to the first page of the Prologue and quit at 21:48:57. Steam Cloud was still on then: Steam uploaded `state`, `statetemp` and `statebackup` at exit. Cloud was turned off for the game at 21:49:03. That is the modification time of `userdata/<account>/7/remote/sharedconfig.vdf`, which now has `"cloudenabled" "0"` for 2169120.
2. Backed up the saves as `before in-game check` (`2026-12-13_214956`, 5 files). `state` stops in `replay` just after the choice "Begin the story with this character", on `*goto_scene prologue` (`lords_chargen` 0). `statetemp` was saved at the end of the Prologue's first page, the `*page_break` at prologue:18 (`lords_chargen` 1).
3. Made an edited backup `in-game check` (`2026-12-13_215145`) from it, with changes `{"soldiering": ["30", "75"], "wealth": [2850, 50000], "idealism": [40, 85], "cazarosta": [45, 80]}`.
4. Restored it with the game closed and no pre-restore backup. `state` and `statetemp` were written; the other three files were unchanged.
5. The user launched the game and opened the stats screen on the Prologue's first page, then its "Friends, Associates, and Enemies" page. The user quit without moving on.

Idealism replaced the planned squadron stat. The stats screen shows the squadrons only on "The Regiment" page, which needs `aos_state >= 15`; it is 0 at the start.

Cazarosta has no number on screen. The characters page lists him under "Known friends and associates" when `cazarosta >= 65` and `cenemy = 0` (choicescript_stats:343), and under "Known enemies" at 35 or below (choicescript_stats:749). At 45 he was in neither list.

The game resumes from `state` at `*goto_scene prologue`. Before its first `*page_break` (prologue:18), the Prologue sets only `lords_chargen`, `load_index` and temps, so replaying it changes none of these stats.

## Result

- The user reported that all four matched: Current Funds 50000 Crown, Soldiering 75%, Idealism 85% (Cynicism 15%), and Sir Caius d'al Cazarosta listed under "Known friends and associates".
- After the game quit (21:53:09), `state` (sha256 `5a51db71…`) and `statetemp` (`f47f5cd8…`) were byte-identical to the restored backup. The game rewrote `statetemp` at launch (21:52:15) with the same bytes. Types were kept: soldiering `"75"` as text, the other three as numbers.
- The game also rewrote `statebackup` at launch. It differs from the backup's copy only in the four edited stats. The game's `scene.js` saves the backup slot at the start of every scene (`if (!this.lineNum) … this.save("backup")`), so it took the edited values when the restored save entered the Prologue. The game loads that slot only when a scene's CRC changes after a game update.
- Steam's `cloud_log.txt` at launch: `AC Launch,Sync Disabled`, `SHA mismatch with cache - setting local changes` for `state` and `statetemp`, then "need to sync … but not attempting now". At exit it listed "Need to upload file" for `statebackup`, `statetemp` and `state`, but with sync disabled nothing was uploaded.

## Conclusion

Editing and restoring Lords of Infinity stats works the same as with Blood Money and Wayhaven. The game loads `state`, shows the edited values, and Steam keeps the restored files. The Steam Cloud copy is still the pre-edit save uploaded at 21:48:58.
