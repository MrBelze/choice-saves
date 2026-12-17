Evidence for T115 (In-game check: option effects), v1.3

Date: 2026-12-17. Lords of Infinity, Steam build id 21399680. Steam Cloud is off for app 2169120, as it has been since T66 (In-game check: Lords edited stats): at the game's exit, `cloud_log.txt` says it needs to upload the save files "but not attempting now". The reader is `option_effects.read_effects` at commit aba5b35, T114 (Show option effects in the Current page window), on branch `m27-current-page`. Claude Code (Opus) ran the check with the user.

All 11 options the user picked, at 8 different choices, match: the game's values at the next choice differ from its values at the picked choice in exactly the variables the window lists for that option. The before and after values are the same, and the game stops at the choice the window names after the number of pages it gives.

## Steps

1. The live save matched backup `2026-12-16_192227` ("before T85"), the save of the worked example in [docs/planning/option-effects.md](../planning/option-effects.md#worked-example).
2. A read-only watcher script polled the save folder every 50 ms. It logged each write, with `sceneName:lineNum` for `state` and `statetemp`, and each game start and stop. It also kept a copy of every new version of each save file. The copies were needed because the app keeps only the newest 10 auto backups, and this session made more than 10. The log is at the end.
3. The user played from that save with Choice Saves open: 28 clicks in 7 minutes. The user did not write down the options picked, so Claude worked them out from the saves.
4. Claude ran `read_effects` on each copy of `state` whose page stops at a choice. These are the bytes the window reads from that page's backup. Claude formatted the result with `page_window`'s own functions and compared the picked option with the game's saves.

## How the saves give the option and the values

These facts come from Lords of Infinity's `deploy/scene.js` and T85 (In-game check: current page).

- The game writes `state` when the player clicks, before it runs the new page. After a pick, `lineNum` is the option's own line number, as the window shows it: `parseOptions` sets `option.line = this.lineNum + 1`, and `standardResolution` sets `lineNum = option.line`. After a Next button, `lineNum` is the line number of the `*page_break`.
- The game writes `statetemp` at the end of every page (`this.save("temp")` at the end of `Scene.prototype.printLoop`). As a line number, its `lineNum` is the line where the page stops: a `*choice`, `*fake_choice` or `*page_break`. At a choice, `statetemp` holds the game's values at that choice.
- For an option picked on choice page A, the game's changes are the differences between A's `statetemp` and the `statetemp` of B, the next page that stops at a choice. The pages turned are the clicks from A to B, minus the pick.
- The comparison uses the names the window shows: stats and the scene's temps, without `sceneName`, `param` and names that start with `choice_` or `_`. Values compare with the game's `=` and also by type.
- On each of the 11 choice pages, the window's "Choice at …" line also matched the game. The page walk stopped at the choice in the page's `statetemp`. Its changes before the choice equal the differences between the page's `state` and its `statetemp`. Four pages had such changes, for example `time_remain` 4 → 3 (line 493) on the page that starts after the `*page_break` at line 475.

## Results

All choices are in scene `chap_6b`. Line numbers are the scene file's, counted from 1. "Window" gives the option's rows as the window shows them, with the line of the last command that set each value. "Game" gives the values as the game saved them in `statetemp`, in JSON, so text such as `"4"` keeps its quotes.

| # | Choice | Page's `state` (backup) | Option picked | Window: changes | Window: then | Game: changes | Game: next choice | Match |
|---|---|---|---|---|---|---|---|---|
| 1 | 194 | `3f2e2b38` (`2026-12-16_192227`) | 224 "What possible grievances…" | none | this choice again | none | 194, 0 pages | yes |
| 2 | 194 | `5cc04f99` (none left) | 262 "I trust you are not the only one…" | none | this choice again | none | 194, 0 pages | yes |
| 3 | 194 | `592b2fa8` (none left) | 328 "How might I help?" | `investigate` (temp) false → true (434), `reyes_support` (temp) false → true (435), `time_remain` (temp) 4 → 3 (493) | the choice at line 575, 3 pages on | `investigate` false → true, `reyes_support` false → true, `time_remain` `"4"` → `3` | 575, 3 pages | yes |
| 4 | 575 | `cbc2f0f1` (none left) | 813 "Focus upon the scheme." | none | the choice at line 848 | none | 848, 0 pages | yes |
| 5 | 848 | `61d1909a` (none left) | 927 "Reyes and I would be best served…" | `investigate_action` (temp) false → true (957), `time_remain` (temp) 3 → 2 (493) | the choice at line 575, 4 pages on | `investigate_action` false → true, `time_remain` `3` → `2` | 575, 4 pages | yes |
| 6 | 575 | `d7ca410f` (none left) | 577 "Focus on the man." | `focus_leader` (temp) false → true (593) | the choice at line 607 | `focus_leader` false → true | 607, 0 pages | yes |
| 7 | 607 | `4eee912e` (`2026-12-17_191050`) | 658 "Let us step quietly…" | `investigate_leader` (temp) false → true (683), `tenant_convince` (temp) - → 0 (1707), `tenant_trust` (temp) 0 → 6 (1741) | the choice at line 1841, 6 pages on | `investigate_leader` false → true, `tenant_convince` missing → `"0"`, `tenant_trust` `"0"` → `6` | 1841, 6 pages | yes |
| 8 | 1841 | `f2678204` (`2026-12-17_191148`) | 1842 "I know what you intend…" | `tenant_convince` (temp) 0 → 1 (1843), `tenant_trust` (temp) 6 → 10 (1853) | this choice again, 1 page on | `tenant_convince` `"0"` → `1`, `tenant_trust` `6` → `10` | 1841, 1 page | yes |
| 9 | 1841 | `798cf260` (`2026-12-17_191216`) | 1911 "Have I not shown myself…" | `tenant_convince` (temp) 1 → 2 (1912), `tenant_trust` (temp) 10 → 12 (1918) | this choice again | `tenant_convince` `1` → `2`, `tenant_trust` `10` → `12` | 1841, 0 pages | yes |
| 10 | 1841 | `ecf678f2` (`2026-12-17_191226`) | 1962 "I hope to convince you…" | `tenant_convince` (temp) 2 → 3 (1963), `tenant_trust` (temp) 12 → 14 (1968) | the choice at line 2074, 1 page on | `tenant_convince` `2` → `3`, `tenant_trust` `12` → `14` | 2074, 1 page | yes |
| 11 | 2074 | `00df82fa` (`2026-12-17_191234`) | 2285 "I do not mean to stop my tenants…" | `reputation` 99 → 75 (2286), `fief_respect` 100 → 85 (2287), `support_tenant` false → true (2614), `reyes` 100 → 80 (2616) | the choice at line 2626, 2 pages on | `reputation` `99` → `75`, `fief_respect` `100` → `85`, `support_tenant` false → true, `reyes` `"100"` → `80` | 2626, 2 pages | yes |

- The "Page's `state`" column gives the first 8 characters of the page's `state` file's SHA-256, as in the watcher log. In brackets is the backup that still holds that file. "None left" means the app's 10-backup limit deleted the auto backup, or the page turned before the app took one.
- Pick 3 is the worked example in [docs/planning/option-effects.md](../planning/option-effects.md#worked-example). The game made the changes the design predicts.
- Picks 1 to 3 were at the same choice, where each option has `*hide_reuse`. After each pick, the game's saved `temps.choice_used` gained the picked option's 0-based line (`"223"` after line 224, `"261"` after line 262), and on the next page the window marked that option `no: picked before`. On the first page it marked only line 195, picked before this session, that way.

## What the picks covered

- Options that change nothing (picks 1, 2 and 4), and options that change one to four values on the same page or over 1 to 6 pages (the other 8).
- Walks that lead back to the same choice (picks 1, 2, 8 and 9) and walks that reach another choice.
- Walks that turn pages through `*goto` and `*gosub` to labels elsewhere in `chap_6b`, for example `*gosub chap6_investigate_action` at line 999 in pick 5. Pick 7's walk passes `*if fief_content >= (difficulty + 40)` at line 682, a stat check, before it sets `investigate_leader`.
- Stat changes (pick 11) and temp changes, including a temp created on the way (`tenant_convince` at line 1707).
- Values the game saves as text and the walk reads as numbers. The game saved the numbers the walk gives: `time_remain` `"4"` became `3`, `reyes` `"100"` became `80`, and `tenant_trust` `"0"` became `6`.

These cases were not covered, because the picks did not reach them: walks that enter another scene, walks that stop on a value the app cannot know, options the game hides, and the second version of `scene.js` that Blood Money and Wayhaven 3 use. T113 (Read what each option changes) and T116 (Walk past checks that change nothing) compared those offline with the games' own interpreter; see [T113-option-effects.md](T113-option-effects.md).

## Watcher log

Positions are `sceneName:lineNum`, with `lineNum` 0-based as the game saves it. Hashes are the first 8 characters of SHA-256. The game wrote `statebackup` and `achieved` at no point in this session. Temp files (`*.stmp`) are left out.

```
19:05:51.875 watching the Lords of Infinity save folder
19:05:51.879 running=False
19:05:51.879 initial state 3f2e2b38 chap_6b:195
19:05:51.879 initial preferredBackground a41f3890
19:05:51.879 initial preferredZoom 6b38c7fa
19:05:51.879 initial statebackup c0c2d7bc chap_6b:0
19:05:51.879 initial statetemp 44bb7167 chap_6b:194
19:05:51.879 initial achieved e1700b8f
19:08:07.269 game started
19:08:07.827 preferredZoom 6b38c7fa (same bytes)
19:08:07.828 statetemp 44bb7167 chap_6b:194 (same bytes)
19:08:25.418 state 5cc04f99 chap_6b:224
19:08:25.418 statetemp 2f0e3450 chap_6b:194
19:09:01.294 state 592b2fa8 chap_6b:262
19:09:01.294 statetemp 3862ae5d chap_6b:194
19:09:13.948 state 14def88a chap_6b:328
19:09:13.999 statetemp 28997e8d chap_6b:358
19:09:20.506 state 5863c969 chap_6b:358
19:09:20.506 statetemp c05da332 chap_6b:433
19:09:24.624 state fe1f20e9 chap_6b:433
19:09:24.624 statetemp bea28156 chap_6b:475
19:09:31.537 state cbc2f0f1 chap_6b:475
19:09:31.537 statetemp 32cff837 chap_6b:575
19:10:16.355 state 61d1909a chap_6b:813
19:10:16.405 statetemp db536c73 chap_6b:848
19:10:37.137 state 4471c780 chap_6b:927
19:10:37.191 statetemp bdbd59f0 chap_6b:955
19:10:41.713 state 93c54ff7 chap_6b:955
19:10:41.713 statetemp 86a90bdd chap_6b:981
19:10:43.596 state 73957bf7 chap_6b:981
19:10:43.597 statetemp a7d8a234 chap_6b:997
19:10:44.663 state 24a6187e chap_6b:997
19:10:44.663 statetemp 820606e1 chap_6b:495
19:10:46.087 state d7ca410f chap_6b:495
19:10:46.087 statetemp 2bc47855 chap_6b:575
19:10:48.678 state 4eee912e chap_6b:577
19:10:48.679 statetemp b4a15d1f chap_6b:607
19:11:34.501 state b62ef0ac chap_6b:658
19:11:34.551 statetemp e7d2ad68 chap_6b:679
19:11:37.752 state d1cc4d32 chap_6b:679
19:11:37.752 statetemp 88276894 chap_6b:689
19:11:40.596 state 0da6a657 chap_6b:689
19:11:40.646 statetemp d1b5d0f8 chap_6b:2938
19:11:41.866 state 99b1bf9c chap_6b:2938
19:11:41.866 statetemp b604f122 chap_6b:491
19:11:42.832 state 0e94f7b0 chap_6b:491
19:11:42.832 statetemp dea86585 chap_6b:1508
19:11:44.813 state 2d6f80bc chap_6b:1508
19:11:44.813 statetemp c76c904d chap_6b:1706
19:11:46.337 state f2678204 chap_6b:1706
19:11:46.337 statetemp 0b8735af chap_6b:1841
19:12:10.668 state 30170aa7 chap_6b:1842
19:12:10.669 statetemp 6beb1c30 chap_6b:1788
19:12:14.831 state 798cf260 chap_6b:1788
19:12:14.831 statetemp fa07bcc8 chap_6b:1841
19:12:23.557 state ecf678f2 chap_6b:1911
19:12:23.610 statetemp 9cbcf4e6 chap_6b:1841
19:12:27.922 state 1438b8c5 chap_6b:1962
19:12:27.923 statetemp b50e2d72 chap_6b:2008
19:12:32.590 state 00df82fa chap_6b:2008
19:12:32.590 statetemp 713da138 chap_6b:2074
19:14:09.948 state 992778f8 chap_6b:2285
19:14:09.948 statetemp 22da521b chap_6b:2299
19:14:24.441 state 43558ae4 chap_6b:2299
19:14:24.492 statetemp 453df4b7 chap_6b:2613
19:14:26.823 state 659d782c chap_6b:2613
19:14:26.823 statetemp ca64cf30 chap_6b:2626
19:15:08.432 game stopped
```
