Evidence for T08 (In-game check: restore with Steam running), v1

Date: 2026-11-28. Steam running, Steam Cloud turned off for Blood Money (`cloudenabled "0"`), game closed during the restore.

## Steps and results

1. Backup `check2 base` taken: `state` at line 142 (mystical 35), `statetemp` at line 149 (mystical 41).
2. Game launched. It opened on the page starting "It's a constant". The stats screen showed Mystical 41%. The app showed the game as running and greyed out Restore.
3. One or two choices made, then quit. `state` moved to line 196 and `statetemp` to line 253 (mystical 46). Steam logged "Need to upload" for both, but did not upload because sync is disabled.
4. Restored `check2 base`. The app took the pre-restore backup first, then rewrote `state` and `statetemp`. The other three files were already identical, so it left them alone.
5. Game relaunched. The user reported the restored save loaded. No conflict dialog.
6. After quitting:
   - `state` is still byte-identical to the backup. The game rewrites it only on Next.
   - `statetemp` was rewritten on launch with exactly the backup's bytes, because the game replays the page from `state`.

## What Steam did

On launch, `cloud_log.txt` shows:

- `(ValidateCache) File '.../storePSbloodmoneyPSstatetemp' SHA mismatch with cache - setting local changes`
- the same line for `storePSbloodmoneyPSstate`
- `Need to sync from local change number '0' to global change number '2' (full), but not attempting now`

`remotecache.vdf` then recorded the restored files' SHA-1s with `syncstate 1`. Steam also reset `ChangeNumber` from 2 to 0. There was no download and no revert.

## Conclusion

- Restore works with Steam running and Cloud off. Steam treats the restored files as local changes and keeps them.
- No design change.
- Risk: if Steam Cloud is turned on again, Steam will do a full sync against cloud change 2 (from 15:47) and may ask which copy to keep. Pick the local copy to keep restored saves.
