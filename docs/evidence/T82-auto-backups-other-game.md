Evidence for T82 (In-game check: auto backups for another game), v1.3

Date: 2026-12-15. Lords of Infinity, Steam build id 21399680. Steam running, Steam Cloud off for app 2169120 since T66: `cloud_log.txt` says `Sync Disabled` at the launch (18:52:14) and exit (18:55:37) below. The app ran at commit 24cb187, T81 (Watch every game for auto backups), on branch `m26-auto-backups`. Claude Code (Opus) ran the check with the user.

A read-only watcher script polled the save folder and the game's backup folder every 50 ms, and the running check every 250 ms. It logged each change in file content (by SHA-256), each backup folder added or removed, and each game start or stop. Positions are `scene:lineNum` from the save, as in docs/evidence/T71-auto-backups.md. Times in the log are accurate to one poll. The full log is at the end.

## Steps

1. A first attempt gave no data: the game quit at 18:50:19 with no page turns and no Choice Saves window open.
2. The user started Choice Saves, clicked **Blood Money** in the sidebar, and kept Blood Money shown from before the game started until after it quit.
3. The user launched Lords of Infinity (18:52:15). At launch the game wrote `statetemp` twice within 50 ms, ending with the bytes it held before (`95e74e84`). No backup held the save the game started with, so the window made `2026-12-15_185218` for it.
4. The user played five pages.
5. The user quit at 18:55:37, 1.2 seconds after the last page turn.
6. Before clicking Lords of Infinity, the user read its sidebar status line: `Not running · 6 new`. After clicking it, the newest Auto row (Today 18:55:38) was bold and marked Live.

## Auto backups for each page

| Page turn | Game wrote | `state` / `statetemp` | Auto backup | Delay |
|---|---|---|---|---|
| Launch | 18:52:16.073 | savegame:917 / chap_6b:43 | `2026-12-15_185218` | 2.7 s |
| 1 | 18:53:09.236 | chap_6b:118 / chap_6b:43 | `2026-12-15_185312` | 3.5 s |
| 2 | 18:53:41.844 | chap_6b:82 / chap_6b:43 | `2026-12-15_185344` | 2.9 s |
| 3 | 18:54:01.010 | chap_6b:44 / chap_6b:43 | `2026-12-15_185404` | 3.7 s |
| 4 | 18:54:35.834 | chap_6b:167 / chap_6b:194 | `2026-12-15_185438` | 2.9 s |
| 5 | 18:55:36.049 | chap_6b:195 / chap_6b:194 | `2026-12-15_185538` | 2.7 s, game quit after 1.2 s |

"Game wrote" is the time of the page turn's last write. Each auto backup holds the `state` and `statetemp` pair written at its page turn, never a mix of two turns. Each one also deleted the oldest auto backup, `2026-12-15_180910` to `2026-12-15_181106` from earlier today, so 10 auto backups remain.

## Result

- Page 5's backup came from the window's first poll after the game quit, 1.5 seconds after the watcher saw the quit. That poll saw the game stopped, so only the quit backup from T76 (Auto backup the last page when the game quits) could make it. In T71, before T76, the last page in the same case got none.
- After the game quit, the live save matched `2026-12-15_185538` only (`matching_backup_ids`).
- The `6 new` count matches the six auto backups made while the window showed Blood Money.
- At launch, Steam logged "Need to sync … but not attempting now" and listed "Need to upload file" for the save files, as in T66 and T71.

## Conclusion

- With the window showing another game, Lords of Infinity got exactly one complete auto backup for each page turn, 2.7 to 3.7 seconds after the game wrote it. It also got one at launch for a save that no backup held.
- The last page played, turned 1.2 seconds before the game quit, has an auto backup, which meets T82's done condition.
- The sidebar showed the count of auto backups made while the game was hidden, and the list marked the quit backup Live once the game was shown.

## Watcher log

```text
18:48:41.775 start: 34 backups; game running; save files:
18:48:41.776   achieved size=196 sha=e1700b8f
18:48:41.776   preferredBackground size=44 sha=a41f3890
18:48:41.776   preferredZoom size=36 sha=6b38c7fa
18:48:41.776   state size=19275 sha=d99cb42e savegame:917
18:48:41.776   statebackup size=19280 sha=c0c2d7bc chap_6b:0
18:48:41.776   statetemp size=19575 sha=95e74e84 chap_6b:43
18:50:19.412 game stopped
18:52:15.614 game started
18:52:16.022 save write statetemp size=19278 sha=a5632ac8 chap_6b:918
18:52:16.073 save write statetemp size=19575 sha=95e74e84 chap_6b:43
18:52:18.745 backup added 2026-12-15_185218 kind=auto label='' state@savegame:917 state=d99cb42e statetemp=95e74e84
18:52:18.745 backup removed 2026-12-15_180910
18:53:09.186 save write state size=19579 sha=6e8e5085 chap_6b:118
18:53:09.236 save write statetemp size=19582 sha=4613260a chap_6b:43
18:53:12.729 backup added 2026-12-15_185312 kind=auto label='' state@chap_6b:118 state=6e8e5085 statetemp=4613260a
18:53:12.729 backup removed 2026-12-15_180914
18:53:41.844 save write state size=19585 sha=3742e480 chap_6b:82
18:53:41.844 save write statetemp size=19589 sha=be426961 chap_6b:43
18:53:44.721 backup added 2026-12-15_185344 kind=auto label='' state@chap_6b:82 state=3742e480 statetemp=be426961
18:53:44.721 backup removed 2026-12-15_180950
18:54:00.959 save new state.stmp size=19592 sha=28b3943a chap_6b:44
18:54:01.010 save write state size=19592 sha=28b3943a chap_6b:44
18:54:01.010 save write statetemp size=19596 sha=9b34a08f chap_6b:43
18:54:01.010 save removed state.stmp
18:54:04.757 backup added 2026-12-15_185404 kind=auto label='' state@chap_6b:44 state=28b3943a statetemp=9b34a08f
18:54:04.757 backup removed 2026-12-15_181024
18:54:35.834 save write state size=19593 sha=3f94083b chap_6b:167
18:54:35.834 save write statetemp size=19597 sha=c3801e8e chap_6b:194
18:54:38.712 backup added 2026-12-15_185438 kind=auto label='' state@chap_6b:167 state=3f94083b statetemp=c3801e8e
18:54:38.763 backup removed 2026-12-15_181034
18:55:36.049 save write state size=19601 sha=3f2e2b38 chap_6b:195
18:55:36.049 save write statetemp size=19605 sha=44bb7167 chap_6b:194
18:55:37.230 game stopped
18:55:38.716 backup added 2026-12-15_185538 kind=auto label='' state@chap_6b:195 state=3f2e2b38 statetemp=44bb7167
18:55:38.716 backup removed 2026-12-15_181106
```
