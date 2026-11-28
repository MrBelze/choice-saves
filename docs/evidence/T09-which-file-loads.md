Evidence for T09 (In-game check: which save file the game loads), v1

Date: 2026-11-28. Steam running, Steam Cloud off, game closed during the restore.

## Probe

The backup `check1 probe (state forceful 33, statetemp forceful 77)` was built from `check2 base` by a throwaway script that uses `cogsaves/savefile.py`. Only `forceful` changed: it was `"20"` in both files and the current page does not change it.

| File | Forceful in probe |
|---|---|
| `state` (line 142) | `"33"` |
| `statetemp` (line 149) | `"77"` |

## Result

- The user restored the probe, launched the game and opened the stats screen. It showed **Forceful 33**. The user quit without choosing.
- After quitting:
  - `state` was unchanged since the restore: forceful `"33"`, line 142.
  - `statetemp` had been rewritten 10 seconds after launch: forceful `"33"`, mystical 41, line 149. The 77 was gone.
- This matches the engine code in `app.asar`. On start the game loads slot `""` (`state`) and replays the page. It rewrites the `temp` slot when the page finishes drawing, and the stats screen reads `temp`. Check 2 showed the same thing: Mystical 35 in `state` became 41 on screen and in `statetemp`.

## Conclusion

- The game loads `state`. `statetemp` is derived from it on every launch.
- No design change: `main_save` stays `state`, and the editor shows `state` values.
- Edits to `statetemp` are overwritten on launch. The editor still writes both files, as requested, so they agree until then.
- A stat changed by the current page, before its choice, is changed again on replay. Example: Mystical 35 shows as 41 because the page applies a fairmath +10%.
