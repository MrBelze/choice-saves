Evidence for T116 (Walk past checks that change nothing), v1.3

Date: 2026-12-16. Claude Code (Opus) checked the rule in [docs/planning/option-effects.md, Checks that change nothing](../planning/option-effects.md#checks-that-change-nothing) on the `m27-current-page` branch, before the T116 commit.

## Achievement checks in the installed games

A scan of every scene of the five installed games for `*if` and `*elseif` lines that read `choice_achieved_`:

| Game | Checks | Passed over | Still stop |
|---|---|---|---|
| Lords of Infinity | 92 | 92 | 0 |
| Blood Money | 66 | 57 | 9 |
| Wayhaven 1, 2 and 3 | 0 | 0 | 0 |

- Every check is an `*if` with no `*elseif` or `*else` after it.
- No game sets `implicit_control_flow`.
- Every `*achieve` line names an achievement that its game's startup declares.

The 9 Blood Money checks that still stop the walk have a branch that does more than award an achievement:

| Scene and line | The branch also has |
|---|---|
| `1-casimira` 2042 | `*set ferrosex true` |
| `7-loyalty` 1618 | `*gosub_scene 1-casimira anchor` |
| `3-wake` 855, `4-silvian` 1436, `5-border` 2506, `8-confrontation` 1593 and 2849, `10-lockdown` 10861 | only `*gosub_scene` |
| `startup` 754 | text, `*purchase` and `*page_break` |

The "Passed over" count comes from calling the walk's own check (`_Walker._idle_branch`) at each of these lines.

## Comparison with the games

[`T113-option-effects/compare.py`](T113-option-effects/compare.py) compares the walks with the games' own `deploy/scene.js`, as [T113-option-effects.md](T113-option-effects.md) describes. T116 adds one test scene to it, `ACHIEVEMENTS` from `tests/test_option_effects.py`, which the walk passes through at an `*if` and at an `*elseif` that ends its chain. Its "Lose." option has a `*set` in the check's branch, so that walk still stops.

```bash
python3 docs/evidence/T113-option-effects/compare.py
```

Both runs found no disagreement:

| Check | Before T116 | After T116 |
|---|---|---|
| Walks where the stop, the pages and every value agree | 869 | 897 |
| Options whose `yes`, `greyed` or `no` status agrees with the game's list | 812 | 848 |
| Options the walk marks `unknown`, not compared | 12 | 12 |
| Walks that stop on a value the app cannot know, not compared | 28 | 26 |

The stops on a value the app cannot know, by reason:

| Reason | Before | After |
|---|---|---|
| `choice_achieved_story_1`, `story_estate_6`, `story_estate_7` (Lords of Infinity) | 10 | 0 |
| `choice_achieved_win` (the `ACHIEVEMENTS` test scene's "Lose." option, once for each of the two interpreters) | 0 | 2 |
| `dieroll`, a `*rand` in Lords of Infinity's `estate_random_events` | 9 | 15 |
| `roll`, a `*rand` in the test scenes | 6 | 6 |
| `choice_purchased_adfree` | 3 | 3 |

As in T113, the counts can change by a few between runs, because the game's own `*rand` decides which options it lists in the test scenes.

## Where the 10 walks go now

Running `read_effects` on every backup with and without the pass-over shows the walks that changed. All are in Lords of Infinity:

- 4 option walks from the `prologue` choice at line 63 (backups of 2026-12-13) stopped at line 105. They now reach the choice at line 191, 3 pages on.
- 4 page walks in `chap_4b` (backups 2026-12-15_181136 to _181230) stopped at line 2161, `*if not(choice_achieved_story_estate_6)`. They now reach the choice at line 2370, which has 6 options. Each option walk reaches a choice.
- 2 page walks in `chap_5b` (backups 2026-12-15_183826 and _183858) stopped at line 2669. They now reach the choice at line 2821, which has 4 options. Each option walk stops at `*rand dieroll` in `estate_random_events`.

The game shows 3 of the options at each of these 6 choices. The comparison checks those: 12 more walks agree, and 6 more stop at `dieroll`.

## Known gaps

- No backup's walk reaches one of Blood Money's 57 checks that the walk can now pass over. The game confirms the rule only on Lords of Infinity's checks and the `ACHIEVEMENTS` test scene.
- A walk passes over every `*achieve` line, including one for an achievement that startup does not declare, where the game stops with an error. Every `*achieve` in the installed games names a declared achievement, so no walk is affected. The pass-over checks this before it skips a branch.
