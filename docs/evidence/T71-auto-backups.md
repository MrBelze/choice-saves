Evidence for T71 (In-game check: automatic backups), v1.2

Date: 2026-12-14. Lords of Infinity, Steam build id 21399680. Steam running, Steam Cloud off for app 2169120 since T66: `cloud_log.txt` says `Sync Disabled` at every launch and exit below. The app ran at commit 028f76d, T70 (Automatic backups while the game runs). Claude Code (Opus) ran the check with the user.

A read-only watcher script polled the save folder and the game's backup folder every 50 ms. It logged each change in file content (by SHA-256) and each backup folder added or removed. Positions are `scene:lineNum` from the save, where `lineNum` is a 0-based line index. `state` holds where the game resumes; `statetemp` holds where the shown page stops. The shortened log is at the end.

## Steps

1. The user played four pages before the Choice Saves window was open (launch 18:07:56, exit 18:16:42). No backups were made. The log shows how the game writes saves: on each page turn, `state` and `statetemp` changed within the same 50 ms poll. `state` is written to `state.stmp` and renamed into place; the temp file showed in 4 of the 12 page turns logged today. `statetemp` never showed a temp file.
2. With the window open, the user made the manual backup `before T71` (`2026-12-14_181752`, `state` at prologue:530).
3. The user launched the game (18:18:10) and played seven pages. At launch the game rewrote `preferredZoom` with the same bytes and changed nothing else. The folder still matched `before T71`, so the window made no auto backup.
4. The user quit at 18:21:17, two seconds after the last page turn.
5. First restore, at 18:23:53: the user picked `2026-12-14_182050` by mistake, without a pre-restore backup. In the game (18:23:56 to 18:24:06), the user clicked Next once. The game wrote `state` (`25b0c0f1`) and `statetemp` (`109ffbb4`), byte-identical to its writes at 18:21:15. The game had resumed exactly at prologue:961.
6. Second restore, at 18:27:57: `2026-12-14_182020`, the auto backup taken before the last choice, again without a pre-restore backup. Before starting the game, the user saw **Yes** in the Live column on that row. The game ran from 18:28:05 to 18:28:11 and changed no save contents.

## Auto backups for each page

| Page turn | Click | Game wrote | `state` / `statetemp` | Auto backup | Delay |
|---|---|---|---|---|---|
| 1 | `*fake_choice` at prologue:745 | 18:19:04.256 | 749 / 858 | `2026-12-14_181906` | 2.1 s |
| 2 | Next, `*page_break` at 857 | 18:19:21.807 | 858 / 889 | `2026-12-14_181924` | 2.6 s |
| 3 | `*choice` at 888 | 18:19:50.080 | 890 / 889 | `2026-12-14_181952` | 2.4 s |
| 4 | `*choice` at 888 | 18:20:17.596 | 917 / 889 | `2026-12-14_182020` | 2.9 s |
| 5 | `*choice` at 888, declining the dinner invitation (option at 931) | 18:20:37.176 | 932 / 961 | `2026-12-14_182040` | 3.4 s |
| 6 | Next, `*page_break` at 960 | 18:20:47.044 | 961 / 976 | `2026-12-14_182050` | 3.6 s |
| 7 | Next, `*page_break` at 975 | 18:21:15.277 | 976 / 1028 | none | game quit after 2 s |

Each auto backup holds the `state` and `statetemp` pair written at its page turn, never a mix of two turns. `statebackup` stayed at prologue:0 (`29b19e78`) throughout, because the game saves that slot only at the start of a scene. The delays fit the app's rule: two equal reads, two seconds apart.

## Result

- The user reported that, after the second restore, the game opened on the dinner-invitation page with the choice to decline still open.
- After the game quit, the live save still matched `2026-12-14_182020` (`matching_backup_ids`).
- At each launch after a restore, Steam logged `SHA mismatch with cache` for `state` and `statetemp`, then "need to sync … but not attempting now". At exit it listed "Need to upload file" but uploaded nothing. This is the same as in T66.
- Neither restore took a pre-restore backup. So no backup holds the save one page past `2026-12-14_182050`, which the user had at 18:21:15 and again at 18:24:04. Step 5 shows that clicking Next on prologue:961 writes it again.

## Conclusion

- Lords of Infinity writes `state` and `statetemp` together on each page turn. The app made exactly one complete auto backup for each page turn the game outlived by more than about 4 seconds. It made none at launch, because the folder matched a backup.
- Restoring the auto backup taken before the last choice reopened the game on the page with that choice.
- Gap: a page turned in the last few seconds before the game quits gets no auto backup. It happened twice here, both times with a quit two seconds after the page turn. T76 (Auto backup the last page when the game quits) covers it. Until then, tick **Back up current saves first** when restoring after a quick quit.

## Watcher log

```text
18:13:47.689 start: 5 backups; save files:
18:13:47.689   achieved size=44 sha=1bd2979a
18:13:47.689   preferredBackground size=44 sha=a41f3890
18:13:47.689   preferredZoom size=36 sha=6b38c7fa
18:13:47.689   state size=21692 sha=30d815c6 prologue:215
18:13:47.689   statebackup size=19249 sha=29b19e78 prologue:0
18:13:47.689   statetemp size=21695 sha=40941ebc prologue:235
18:15:21.339 save write state size=21691 sha=968def3e prologue:235
18:15:21.339 save write statetemp size=21735 sha=dc59dc13 prologue:250
18:16:02.953 save new state.stmp size=21731 sha=1bed10e8 prologue:251
18:16:03.003 save write state size=21731 sha=1bed10e8 prologue:251
18:16:03.003 save removed state.stmp
18:16:03.003 save write statetemp size=21735 sha=efc8a31c prologue:257
18:16:22.824 save new state.stmp size=21731 sha=83ac3ee2 prologue:257
18:16:22.875 save write state size=21731 sha=83ac3ee2 prologue:257
18:16:22.875 save removed state.stmp
18:16:22.875 save write statetemp size=21735 sha=d2a8ef73 prologue:530
18:16:37.694 save new state.stmp size=21731 sha=e4df4218 prologue:530
18:16:37.744 save write state size=21731 sha=e4df4218 prologue:530
18:16:37.744 save removed state.stmp
18:16:37.744 save write statetemp size=21784 sha=446170be prologue:746
18:17:52.291 backup added 2026-12-14_181752 kind=manual label='before T71' state@prologue:530 state=e4df4218 statetemp=446170be
18:18:12.070 save new preferredZoom.stmp size=36 sha=6b38c7fa
18:18:12.120 save removed preferredZoom.stmp
18:19:04.256 save write state size=21780 sha=f700f61e prologue:749
18:19:04.256 save write statetemp size=21784 sha=b8d03ad6 prologue:858
18:19:06.381 backup added 2026-12-14_181906 kind=auto state@prologue:749 state=f700f61e statetemp=b8d03ad6
18:19:21.807 save write state size=21780 sha=8147a7a4 prologue:858
18:19:21.807 save write statetemp size=21861 sha=b955d1eb prologue:889
18:19:24.438 backup added 2026-12-14_181924 kind=auto state@prologue:858 state=8147a7a4 statetemp=b955d1eb
18:19:50.080 save write state size=21864 sha=55264561 prologue:890
18:19:50.080 save write statetemp size=21868 sha=44e21572 prologue:889
18:19:52.508 backup added 2026-12-14_181952 kind=auto state@prologue:890 state=55264561 statetemp=44e21572
18:20:17.596 save write state size=21872 sha=f1a739de prologue:917
18:20:17.596 save write statetemp size=21876 sha=c0ab017e prologue:889
18:20:20.530 backup added 2026-12-14_182020 kind=auto state@prologue:917 state=f1a739de statetemp=c0ab017e
18:20:37.176 save write state size=21872 sha=230530c3 prologue:932
18:20:37.176 save write statetemp size=21876 sha=b8b37990 prologue:961
18:20:40.617 backup added 2026-12-14_182040 kind=auto state@prologue:932 state=230530c3 statetemp=b8b37990
18:20:47.044 save write state size=21872 sha=5b10fa30 prologue:961
18:20:47.044 save write statetemp size=21876 sha=74f0f88c prologue:976
18:20:50.636 backup added 2026-12-14_182050 kind=auto state@prologue:961 state=5b10fa30 statetemp=74f0f88c
18:21:15.276 save write state size=21872 sha=25b0c0f1 prologue:976
18:21:15.277 save write statetemp size=21993 sha=109ffbb4 prologue:1028
18:23:53.789 save write state size=21872 sha=5b10fa30 prologue:961
18:23:53.789 save write statetemp size=21876 sha=74f0f88c prologue:976
18:23:58.142 save new preferredZoom.stmp size=36 sha=6b38c7fa
18:23:58.193 save removed preferredZoom.stmp
18:24:04.569 save new state.stmp size=21872 sha=25b0c0f1 prologue:976
18:24:04.620 save write state size=21872 sha=25b0c0f1 prologue:976
18:24:04.620 save removed state.stmp
18:24:04.620 save write statetemp size=21993 sha=109ffbb4 prologue:1028
18:27:57.642 save write state size=21872 sha=f1a739de prologue:917
18:27:57.642 save write statetemp size=21876 sha=c0ab017e prologue:889
```
