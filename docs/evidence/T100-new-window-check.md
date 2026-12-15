Evidence for T100 (Try the new window with the user), v1.3

Date: 2026-12-15. Lords of Infinity, Steam build id 21399680. Steam running, Steam Cloud off for all five games (`"cloudenabled" "0"` in Steam's `sharedconfig.vdf`). The window ran at commit 414f3a1 on a 4480 × 1440 Wayland desktop, with Tk drawing through XWayland. Claude Code (Opus) ran the check with the user.

A read-only watcher script polled every installed game's save folder and backup folder every 100 ms, as in T71 (In-game check: automatic backups). It logged each change in file content (short SHA-256), each backup added, removed or changed, and each game start and quit. `at=` gives the save's `sceneName`. The window wrote no errors to its terminal.

## Workflows

The user played Lords of Infinity beside the window, ran W1 to W12 from `docs/planning/gui-redesign-brief.md`, and reported no problems. W1 to W7 left changes on disk, which the watcher log at the end shows. W8 to W12 change no files, so their result is the user's report only.

| ID | Result | Watcher log |
|---|---|---|
| W1 Back up now | Pass | 17:47:50 Manual backup `2026-12-15_174750` with no label, while the game ran; 17:47:58 labelled `a label`. |
| W2 Auto backups while playing | Pass | Five page turns between 17:48:40 and 17:49:57 each got one auto backup 2.3 to 4.0 s later, and each removed the oldest auto backup. Later, the page turned at 17:55:36.5, the game quit at 17:55:40.0, and auto backup `2026-12-15_175540` of that last page followed at 17:55:40.4. |
| W3 Keep | Pass | 17:50:08 `2026-12-15_174940` changed from auto to manual while the game ran (it quit at 17:50:14). |
| W4 Restore | Pass | 17:50:25 the save folder got `2026-12-15_174940`'s `state` and `statetemp`, with no Pre-restore backup (the box starts unticked since T104 (Restore dialog starts unticked)). The game started at 17:50:35, and its next page turn went to `estate_management`, as it did from the same page at 17:49:51. |
| W5 Edit stats | Pass | 17:52:24 Edited backup `2026-12-15_175223` from `2026-12-15_174940`, with 10 stats raised to their limit, for example `wealth` 94737 → 100000 and `havenport` `"50"` → `"100"` (text kept as text). Restored at 17:52:49 and again at 17:55:03. Auto backups `2026-12-15_175454` and `2026-12-15_175514`, made after page turns, still hold the edited values. |
| W6 Rename | Pass | 17:52:37 `2026-12-15_175223` relabelled `stat` → `edit label`. |
| W7 Delete | Pass | 17:52:52 auto backup `2026-12-15_175040` removed, with no backup added at that moment, so the removal was the user's Delete and not pruning. |
| W8 Hand edit | Pass, reported | No file change. |
| W9 Stats report | Pass, reported | No file change. |
| W10 Switch game | Pass, reported | No file change. |
| W11 Find the Live backup | Pass, reported | No file change. |
| W12 Reload the list | Pass, reported | No file change. |

At each launch after a restore, the game rewrote `statetemp` with new bytes. After the 17:54:44 launch, those bytes matched no backup, so the window took auto backup `2026-12-15_175448`. It holds the restored `state` and the game's new `statetemp`. This follows the auto backup rule. In T71 the folder still matched a backup after launch, so that launch got no auto backup.

## Problems

The user found none. Claude found two while taking the screenshots below.

| Problem | Outcome |
|---|---|
| The Stats window's "Show text and true/false (--all)" and "Match case" check boxes opened half-ticked: a `ttk.Checkbutton` with no variable starts in Tk's `alternate` state, which the `clam` theme draws as a filled square, while the window treats the box as off. | Fixed in fc6516f. Each box has its own `tk.BooleanVar`, and `test_stats_reads_hidden_backup_and_toggles_all_like_cli` checks that both start clear. |
| Tk's `Treeview.see` scrolls a row from below the view only until it is the partly shown last row, so Ctrl+L or the selection after Delete can leave the selected backup mostly hidden at the bottom of the list. Code that selected "Before the duel" in the first draft of `01-main.png` showed it. | Deferred as D19 (Selected row hidden at the list's bottom). |

## Screenshots

The screenshots are in `docs/evidence/T100-new-window-check/`. They show window contents without the title bar. They come from the code at fc6516f, run in a fake home folder (shown as `~`) with a fake Steam account ID `12345678`, made-up Lords of Infinity saves and backups, and fake executables for all five games. No real paths, account IDs or saves are in them. A fake `/proc` entry makes Lords of Infinity show as running in `02`. The Stats window shows the made-up test game from `tests/fixtures/`, as the brief's does. `xwd` captured each window.

| File | Shows |
|---|---|
| `01-main.png` | Main window at 900 × 560, an Edited backup selected, with its hint line |
| `02-main-game-running.png` | Lords of Infinity running: green sidebar status, Restore… disabled, red Blocked hint |
| `03-restore-dialog.png` | Restore dialog: the current saves are only in an auto backup, and the box is unticked |
| `04-delete-dialog.png` | Delete dialog |
| `05-edit-stats.png` | Edit stats with 43 stats in two columns on a 1440-pixel-high screen, one change (`was 1500`) and one `temp` note |
| `06-main-after-restore.png` | After a restore with a Pre-restore backup: the restored row is Live, and the log holds the result |
| `07-stats-window.png` | Stats window with a search for `mystical`, both check boxes clear |

## Watcher log

Cut at 17:55:57; the user kept playing after that. Times are 2026-12-15, and every line is for Lords of Infinity. The other four games had no changes.

```text
17:46:07.864 start: bloodmoney 41 backups, lordsofinfinity 27 backups, wayhaven1 32 backups, wayhaven2 24 backups, wayhaven3 29 backups
17:47:45.651 game started
17:47:50.953 backup added 2026-12-15_174750 kind=manual label='' state=17373ace
17:47:58.235 backup changed 2026-12-15_174750 kind=manual->manual label=''->'a label'
17:48:39.998 save write state sha=589b3cdb size=19455 at=chap_4b
17:48:40.106 save write statetemp sha=a82ef96e size=19511 at=chap_4b
17:48:42.314 backup removed 2026-12-14_223439 kind=auto label=''
17:48:42.314 backup added 2026-12-15_174842 kind=auto label='' state=589b3cdb
17:49:24.392 save write state sha=6e92f90d size=19507 at=chap_4b
17:49:24.392 save write statetemp sha=1b4540d6 size=19513 at=chap_4b
17:49:28.367 backup removed 2026-12-14_223511 kind=auto label=''
17:49:28.367 backup added 2026-12-15_174928 kind=auto label='' state=6e92f90d
17:49:36.969 save write state sha=ba2fa03b size=19509 at=chap_4b
17:49:36.969 save write statetemp sha=12b25f14 size=20086 at=estate_management
17:49:40.392 backup removed 2026-12-14_223609 kind=auto label=''
17:49:40.392 backup added 2026-12-15_174940 kind=auto label='' state=ba2fa03b
17:49:51.977 save write state sha=cc21b92c size=20082 at=estate_management
17:49:51.977 save write statetemp sha=a6e0bee3 size=20672 at=estate_random_events
17:49:52.089 save write statetemp sha=bdd43bce size=20060 at=estate_management
17:49:54.298 backup removed 2026-12-14_223641 kind=auto label=''
17:49:54.298 backup added 2026-12-15_174954 kind=auto label='' state=cc21b92c
17:49:57.287 save write state sha=cb263a24 size=20056 at=estate_management
17:49:57.287 save write statetemp sha=7d549084 size=20149 at=estate_management
17:50:00.273 backup removed 2026-12-14_223757 kind=auto label=''
17:50:00.273 backup added 2026-12-15_175000 kind=auto label='' state=cb263a24
17:50:08.789 backup changed 2026-12-15_174940 kind=auto->manual label=''->''
17:50:14.742 game quit
17:50:25.550 save write state sha=ba2fa03b size=19509 at=chap_4b
17:50:25.550 save write statetemp sha=12b25f14 size=20086 at=estate_management
17:50:35.155 game started
17:50:35.377 save write statetemp sha=3004fd8c size=20086 at=estate_management
17:50:37.800 save write state sha=fc632f85 size=20082 at=estate_management
17:50:37.800 save write statetemp sha=5955ba2a size=20672 at=estate_random_events
17:50:37.800 save new statetemp.stmp sha=316cd4f6 size=20277
17:50:37.911 save write statetemp sha=316cd4f6 size=20277 at=estate_random_events
17:50:37.911 save removed statetemp.stmp
17:50:40.341 backup added 2026-12-15_175040 kind=auto label='' state=fc632f85
17:50:55.016 game quit
17:52:24.000 backup added 2026-12-15_175223 kind=edited label='stat' state=e9919a48
17:52:37.437 backup changed 2026-12-15_175223 kind=edited->edited label='stat'->'edit label'
17:52:49.793 save write state sha=e9919a48 size=19519 at=chap_4b
17:52:49.793 save write statetemp sha=9d6bd51e size=20096 at=estate_management
17:52:52.547 backup removed 2026-12-15_175040 kind=auto label=''
17:54:44.271 game started
17:54:44.602 save write statetemp sha=2c137bed size=20004 at=estate_management
17:54:44.710 save write statetemp sha=33f9c2ae size=20094 at=estate_management
17:54:48.356 backup added 2026-12-15_175448 kind=auto label='' state=e9919a48
17:54:50.890 save write state sha=bdbc12d8 size=20090 at=estate_management
17:54:50.890 save write statetemp sha=0cbe1a9e size=20283 at=estate_random_events
17:54:51.666 save write state sha=03f30a30 size=20279 at=estate_random_events
17:54:51.666 save write statetemp sha=78b267ac size=20333 at=estate_random_events
17:54:54.316 backup removed 2026-12-14_223849 kind=auto label=''
17:54:54.316 backup added 2026-12-15_175454 kind=auto label='' state=03f30a30
17:54:58.064 game quit
17:55:03.919 save write state sha=e9919a48 size=19519 at=chap_4b
17:55:03.919 save write statetemp sha=9d6bd51e size=20096 at=estate_management
17:55:06.901 save write statetemp sha=c7e2bdd4 size=20094 at=estate_management
17:55:06.904 game started
17:55:09.777 save write state sha=e6130a84 size=20090 at=estate_management
17:55:09.777 save write statetemp sha=8f3c2c73 size=20284 at=estate_random_events
17:55:11.650 save write state sha=b64d7770 size=20280 at=estate_random_events
17:55:11.650 save write statetemp sha=e3df602d size=20067 at=estate_management
17:55:14.410 backup removed 2026-12-14_223923 kind=auto label=''
17:55:14.410 backup added 2026-12-15_175514 kind=auto label='' state=b64d7770
17:55:21.153 save write state sha=8b724c70 size=20063 at=estate_management
17:55:21.153 save write statetemp sha=81ddb7ea size=20157 at=estate_management
17:55:24.364 backup removed 2026-12-14_223951 kind=auto label=''
17:55:24.364 backup added 2026-12-15_175524 kind=auto label='' state=8b724c70
17:55:28.780 save write state sha=c315137e size=20153 at=estate_management
17:55:28.780 save write statetemp sha=c35a2a7e size=20359 at=estate_management
17:55:32.309 backup removed 2026-12-14_224021 kind=auto label=''
17:55:32.309 backup added 2026-12-15_175532 kind=auto label='' state=c315137e
17:55:35.398 save write state sha=988f0920 size=20355 at=estate_management
17:55:35.398 save write statetemp sha=a4fe48da size=20370 at=estate_management
17:55:36.393 save new state.stmp sha=e2ec284e size=20366
17:55:36.501 save write state sha=e2ec284e size=20366 at=estate_management
17:55:36.502 save removed state.stmp
17:55:36.502 save write statetemp sha=5cdfa060 size=20369 at=estate_management
17:55:40.035 game quit
17:55:40.366 backup removed 2026-12-14_224043 kind=auto label=''
17:55:40.366 backup added 2026-12-15_175540 kind=auto label='' state=e2ec284e
17:55:48.190 save write state sha=8b724c70 size=20063 at=estate_management
17:55:48.190 save write statetemp sha=81ddb7ea size=20157 at=estate_management
17:55:52.171 game started
17:55:52.287 save new preferredZoom.stmp sha=6b38c7fa size=36
17:55:52.396 save removed preferredZoom.stmp
17:55:53.948 save write state sha=7614664c size=20153 at=estate_management
17:55:53.948 save write statetemp sha=8411e37d size=20185 at=estate_management
17:55:56.377 backup removed 2026-12-15_174842 kind=auto label=''
17:55:56.377 backup added 2026-12-15_175556 kind=auto label='' state=7614664c
```
