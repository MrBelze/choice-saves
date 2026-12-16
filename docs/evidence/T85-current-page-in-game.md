Evidence for T85 (In-game check: current page), v1.3

Date: 2026-12-16. Lords of Infinity, Steam build id 21399680. Steam running, Steam Cloud off for app 2169120 since T66 (In-game check: Lords edited stats): `cloud_log.txt` says `Sync Disabled` at every launch and exit below. The reader is `current_page.read_page` at commit cc83cd0, T84 (Read a save's current page), on branch `m27-current-page`. Claude Code (Opus) ran the check with the user.

Line numbers below are the scene file's, counted from 1, as `read_page` gives them. A save's `lineNum` is the 0-based index of the first line the game runs, so `state` with `lineNum` 195 in `chap_6b` starts at line 196.

## Steps

1. Choice Saves stayed closed during the check, so it made no auto backups and deleted none.
2. Claude made the manual backup `before T85` (`2026-12-16_192227`) of the live save, which matched the auto backup `2026-12-15_185538`.
3. A read-only watcher script polled the save folder every 50 ms. It logged each write, with `sceneName:lineNum` for `state` and `statetemp`, and each game start and stop. The log is at the end.
4. For each save, Claude restored the backup with `restore.restore` and no pre-restore backup. The user launched the game, noted the page's first words and its first option without clicking anything, and quit. Save 1 was the live save, so it needed no restore. Claude did not tell the user what to expect.
5. Claude compared each report with the `read_page` lines, following the save's values through the page's `*if` lines.
6. Claude restored `before T85`. The live save then matched `2026-12-16_192227` and `2026-12-15_185538` again.

## Results

| Save | Position | `read_page` starts at | Game showed: first words / first option | Page stops at the `*choice` on | Match |
|---|---|---|---|---|---|
| 1. `2026-12-15_185538` (live) | inside an option of a `*hide_reuse` choice | chap_6b:196 | "If these agents chose your fief…" / "What possible grievances could justify rebellion against the Crown?" | chap_6b:194 | yes |
| 2. `2026-12-14_222335` "ambush" | after a `*page_break`; the page starts with `*set fief_prosper%-10` | chap_3b:36 | "The key, I believe, would be to maintain…" / "I shall not resort to half-measures: declare an emergency." | chap_3b:93 | yes |
| 3. `2026-12-14_192119` "marrige" | first line of a chosen option | chap_1:713 | "Yes, I remember," you reply… / "I do. I will see the matter concluded at soonest opportunity." | chap_1:795 | yes |
| 4. `2026-12-14_194518` "project" | after a `*page_break`; the page calls a `*gosub` and prints computed values | estate_management:80 | "With the latest reports taken into account…" / "I mean to attend to the matter of my family's debts." | estate_management:319 | yes |
| 5. `2026-12-15_185218` (auto) | chapter checkpoint; the line is `*goto_scene chap_6b` | savegame:918 | "…True, there had been demonstrations of…" / "Why was it necessary to suppress the riots with such force?" | chap_6b:43 | no |

How each page runs:

1. Reyes is 100, so the page runs the `*if reyes >= 45` text at 197, then `*goto chap6_2` (223) back to the label at 193 and the `*choice` at 194. Its first option, line 195, was the one just picked, and `*hide_reuse` hides it, so the first option shown is line 224.
2. The page replays `*set fief_prosper%-10`, shows the text at 37, then the mother's branch at 39 because `momrel` is 3. The first option is line 94.
3. The page runs two `*set` lines, shows the text at 715, then `*goto chap1_6a` (720) leads through the label at 779 to the `*choice` at 795. The first option is line 796.
4. The page shows the text at 80, the revenue lines after `*gosub fief_expense_calc`, and "What do you wish to do?" (318). The first option is line 320.
5. The game ran `*goto_scene chap_6b` and showed `chap_6b` from line 1: the chapter image (15) and the text at 17, up to the `*choice` at 43. The `read_page` lines after 918 are the `savegame` scene's other `*elseif` branches, which the game does not run for this save. So `read_page` starts on the line the game runs first, but the page the user sees is in `chap_6b`, which those lines do not hold.

What the watcher logged:

- At each launch the game rewrote `statetemp` with the bytes it had in the backup. `statetemp` holds where the shown page stops, so each page stopped where it did when the save was made. Its `lineNum` is the index just past the page's `*choice`, which as a line number is the `*choice` line in the table.
- At save 5's launch the game also rewrote `statebackup` with the same bytes. The game saves that slot when it starts a scene, so this confirms that it entered `chap_6b`.
- The game rewrote `preferredZoom` with the same bytes at each launch. It never wrote `state`, which T71 (In-game check: automatic backups) saw written only on page turns, and it wrote nothing at exit.

## Other backups

`read_page` read all 161 backups of the five installed games without an error. Seven backups, all of Lords of Infinity, start with a jump to another scene:

- `startup:1304`: `*goto_scene replay`
- `replay:1235`, in four backups: `*goto_scene prologue`. T66 found that the game resumes from this line and shows the Prologue's first page.
- `savegame:903`: `*goto_scene chap_4b`
- `savegame:918`: `*goto_scene chap_6b` (save 5)

## Conclusion

- When a save's line stays in its scene, `read_page` starts on the line the game reopens on. The page the game shows is those lines up to the first `*choice`, following `*goto` labels in the scene and the save's values in `*if` lines. All four such saves matched.
- When the line jumps to another scene, the game shows that scene's page, and `read_page` does not give it. T106 (Follow a page into the next scene) makes the reader follow the jump before T86 (Current page window) builds the window on it.

## Watcher log

Positions are `sceneName:lineNum` (0-based). Hashes are the first 8 characters of SHA-256. Writes between a stop and the next start are Claude's restores.

```
19:22:35.724 start; running=False; achieved=e1700b8f, preferredBackground=a41f3890, preferredZoom=6b38c7fa, state=3f2e2b38@chap_6b:195, statebackup=c0c2d7bc, statetemp=44bb7167@chap_6b:194
19:23:18.528 game started
19:23:19.219 preferredZoom 6b38c7fa (same bytes)
19:23:19.219 statetemp 44bb7167 chap_6b:194 (same bytes)
19:25:54.598 game stopped
19:26:02.434 achieved 85d61283
19:26:02.434 state c385fc67 chap_3b:35
19:26:02.487 statebackup 0cc3e761
19:26:02.487 statetemp cc5cb872 chap_3b:93
19:26:19.278 game started
19:26:19.701 preferredZoom 6b38c7fa (same bytes)
19:26:19.755 statetemp cc5cb872 chap_3b:93 (same bytes)
19:27:24.474 game stopped
19:27:28.577 state 22363330 chap_1:712
19:27:28.577 statebackup 6018b92d
19:27:28.578 statetemp 092fdf46 chap_1:795
19:27:36.160 game started
19:27:36.631 preferredZoom 6b38c7fa (same bytes)
19:27:36.631 statetemp 092fdf46 chap_1:795 (same bytes)
19:28:19.807 game stopped
19:28:24.072 state 16e27d41 estate_management:79
19:28:24.072 statetemp 3c1efb59 estate_management:319
19:28:32.242 game started
19:28:32.661 preferredZoom 6b38c7fa (same bytes)
19:28:32.714 statetemp 3c1efb59 estate_management:319 (same bytes)
19:29:13.197 game stopped
19:29:16.939 achieved e1700b8f
19:29:16.939 state d99cb42e savegame:917
19:29:16.939 statebackup c0c2d7bc
19:29:16.939 statetemp 95e74e84 chap_6b:43
19:29:24.490 game started
19:29:24.860 preferredZoom 6b38c7fa (same bytes)
19:29:24.913 statebackup c0c2d7bc (same bytes)
19:29:24.913 statetemp 95e74e84 chap_6b:43 (same bytes)
19:31:57.795 game stopped
19:32:37.119 state 3f2e2b38 chap_6b:195
19:32:37.119 statetemp 44bb7167 chap_6b:194
```

Temp-file lines (`*.stmp` and the restore's `.choicesaves-*.tmp`) are left out.
