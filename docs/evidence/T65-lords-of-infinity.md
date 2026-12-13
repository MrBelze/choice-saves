Evidence for T65 (Lords of Infinity config), v1.2

Date: 2026-12-13. Claude Code / Opus. Game build: Steam app 2169120, build id 21399680, game version 1.1.2.

## Save format

- Save folder: `~/.local/share/Steam/userdata/<account>/2169120/remote`. It holds `storePSlordsofinfinityPS` plus `state`, `statetemp`, `statebackup`, `preferredBackground` and `preferredZoom`, all plain files.
- `state`, `statetemp` and `statebackup` follow the format in README.md: line 1 is the storage key, line 2 is compact JSON with a `stats` object, and there is no trailing newline. `savefile.parse_state` reads all three and re-serializes them to the same bytes. Numbers are stored as text, for example `"soldiering":"30"`.
- `statebackup` is not edited. In the game's `deploy/scene.js`, the game writes the `backup` slot when a scene starts. It loads that slot only from `checkSum()`, when a scene's CRC changed after a game update ("Restarting chapter"). So `edit_saves` is `["state", "statetemp"]`, as for the other games.
- The game has no `chapter` stat, so `chapter_stat` is `sceneName`.
- The game has its own checkpoints. After each chapter, `savegame` copies every stat to an `s` stat (`*set swealth wealth`, from `savegame:14`). It copies them back on "Restart the previous chapter" (`savegame:10`) and on "Restart from the last checkpoint" after a bad ending (`bad_ends:548`), at `savegame:445`. README.md "What to expect in the game" says so.
- The stats screen ends at once while `lords_chargen = 0` (`choicescript_stats:1`), so it shows nothing until character creation ends.
- The game imports a *Guns of Infinity* save (`startup:1296` `*restore_game`, then `save_guns`). That game has no config here, so `imports_from` is not set.

## Stats tool on this game

`./choice-saves stats lordsofinfinity` reads 42 scenes from `resources/app.asar` (37 played). The report names `premade:405`, the "Return to the starting menu" option (`*goto_scene startup`), as the loop. The T67 review (Review M23 changes) found it is only the first of 35 back jumps: 32 go from the chapters to the checkpoint scene `savegame`. So every scene after `startup` is summed. For a fairmath stat this still gives 0 to 100. For a counter, it adds the steps of every scene and every choice option, for example wealth −144,655 to 2,544,325. D07 (Checkpoint scene jumps sum every scene) records the gap.

## Limits

Stats and labels come from the stats screen, `choicescript_stats`. Groups and labels are sorted A to Z, as in `games/wayhaven2.json` and `games/wayhaven3.json`.

| Stats | Limits | Why |
|---|---|---|
| Attributes (soldiering, charisma, intellect, reputation, health), Personality (idealism, ruthlessness), Estate (fief_respect, fief_prosper, fief_content), First and Second Squadron, third_discipline, third_loyalty, third_morale | 0 to 100 | `percent` and `opposed_pair` rows of `*stat_chart`, changed by fairmath. This build's `scene.js` fairAdd throws "Can't fairAdd to non-percentile value" outside 0 to 100, as in T29. The tool suggests 0 to 100 for all of them. |
| Relations: cazarosta, katarina, elson, cunaris, garing, warburton, hartigan, havenport, holt, lefebvre, leannejouwe, palliser, reyes, welles | 0 to 100 | Fairmath, read by the characters page at 65 (friend) and 35 (enemy), for example `choicescript_stats:343` and `:749`. The tool suggests 0 to 100. |
| lewes (Cedric Lewes) | 0 to 65 | Starts at 0 (`startup:337`) and is only ever set to 25, 40, 45, 50, 55 or 65 (`save_guns:7-19`, `replay:870`, `replay:914`, `premade:237`, `premade:303`, `premade:370`). The tool suggests the same. |
| inf_royalist, inf_wulframite, inf_club, inf_grenadier_sq | 0 to 100 | Fairmath plus plain steps. The influence page reads them in steps of 20 up to 80 (`choicescript_stats:1585-1690`). The tool suggests 0 to 100. |
| inf_rti (Royal Tierran Intelligence) | 0 to 45 | See the Config check below. |
| third_strength | 0 to 40 | See the Config check below. |
| wealth (Current Funds) | 0 to 100,000 | See the Config check below. |

Labels for people use their names as the characters page shows them. Where the stat is named after a title, the title is added in brackets: `cunaris` is "Johannes d'al Findlay (Cunaris)", `warburton` "Emile d'al Harris (Warburton)", and `leannejouwe` "Ouais Jeanne (Leannejouwe)".

## Config check

The report's Config check lists three differences. Each verdict says which side is right for the game.

- **wealth: config 0 to 100,000, suggested −144,655 to 2,544,325. Config.** The suggestion comes from summing every scene (D07). The game has no cap. The user chose 0 to 100,000. That is above the largest amounts in the played scenes: a starting debt of up to 18,000 (`replay:231`), purchases of up to 12,000 (`estate_management:4106`) and the testing menu's 25,000 ransom (`testing_tools:14`). The min is 0. Purchases check the price first, for example `*selectable_if ((wealth >= 12000) and (next_wealth >= 12000))` at `estate_management:4104`. The half-year accounts also make the player fix a negative projected balance before going on (`estate_management:169-260`). The many computed steps were not all checked for a negative result.
- **inf_rti: config 0 to 45, suggested 0 to 180. Config.** inf_rti starts at 0 (`startup:249`). It changes only during character setup: +25 for the Januszkovil attack, from `replay:986`, `save_guns:56`, `premade:272` or `premade:341`, which are alternative routes. Then up to two +10 steps in `gosubs_chargen:226` and `:228`. No chapter changes it. So 45 is the most one playthrough reaches. The tool sums the four alternative +25 steps. The influence page has tiers at 60 and 80 that play cannot reach.
- **third_strength: config 0 to 40, suggested −94 to 40. Config for the min, tool for the max.** The stat starts at 40 and is only lowered, by 4 to 12 at a time, or set to 0 (`chap_12a:4362`). So 40 is its max. The −94 min is all its decreases in every scene added together. The stat is a percent bar, so the config min is 0.

## Read-only check

Before and after the `./choice-saves stats` runs (plain, `--all`, `--draft` and `--stat`), I took a snapshot of the 101 files and folders in the install folder and in `userdata/<account>/2169120`. It recorded each path, mode, size, modification time and SHA-256. The two snapshots were identical.
