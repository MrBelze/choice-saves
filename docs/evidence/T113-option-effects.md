Evidence for T113 (Read what each option changes), v1.3

Date: 2026-12-16. Claude Code (Opus) compared `choicesaves/option_effects.py` with the games' own interpreter on the `m27-current-page` branch, before the T113 commit.

## Worked example

`read_effects` on Lords of Infinity backup `2026-12-16_192227` gives the result in [docs/planning/option-effects.md](../planning/option-effects.md#worked-example):

| Line | Option | Shown | Changes | Then |
|---|---|---|---|---|
| 195 | "Why would rebellious elements come here?" | no: picked before | none | this choice again |
| 224 | "What possible grievances could justify rebellion against the Crown?" | yes | none | this choice again |
| 262 | "I trust you are not the only one the Intendancy sent on this enterprise." | yes | none | this choice again |
| 328 | "How might I help?" | yes | `investigate` false → true (434), `reyes_support` false → true (435), `time_remain` "4" → 3 (493) | the choice at line 575, 3 pages on |

The page walk stops at the choice at line 194 on the same page and changes nothing.

## Method

[`T113-option-effects/game.js`](T113-option-effects/game.js) runs a save's page in Node.js 22 with a game's own `deploy/scene.js`, `util.js` and `navigator.js` from its `resources/app.asar`. It stubs out the page (buttons, option lists, input fields, saving) and runs the startup scene's top commands first, as the game does. When the page reaches a choice, it starts each option the game lists from a copy of the game's state with the game's `standardResolution`, and clicks through page buttons, `*feedback` and `*subscribe` until the next choice, input or ending.

[`T113-option-effects/compare.py`](T113-option-effects/compare.py) runs the same pages with `option_effects` and compares, for each walk, where it stops, the pages it turns and every stat and temp there. Numbers and text compare as different types, so `"4"` and `4` differ. The temps that record how a choice was shown (`_choiceEnds`, `_fakeChoiceDepth`, `choice_crc`, `choice_used`) are not compared, because the walk keeps them by the rule in [Two versions of the game's rules](../planning/option-effects.md#two-versions-of-the-games-rules). Walks that `option_effects` stops on a value it cannot know are counted, not compared. It also checks that the options the game lists are those the walk marks `yes` or `greyed`.

Run it from the repository root:

```bash
python3 docs/evidence/T113-option-effects/compare.py
```

It reads 161 backups of the five installed games (Blood Money 41, Lords of Infinity 35, Wayhaven 1 32, Wayhaven 2 24, Wayhaven 3 29), each with its own game's interpreter. It also runs the scenes of `tests/test_option_effects.py`, each with Lords of Infinity's and Blood Money's interpreter, the two versions the games use.

## Results

The final run found no disagreement:

| Check | Count |
|---|---|
| Walks where the stop, the pages and every value agree | 871 |
| Options whose `yes`, `greyed` or `no` status agrees with the game's list | 812 |
| Options the walk marks `unknown`, not compared | 12 |
| Walks that stop on a value the app cannot know, not compared | 28 |

The 28 stops are 9 `*rand` rolls in Lords of Infinity's estate events, 6 in the test scenes, 10 achievement checks (`*check_achievements` and then `*if not(choice_achieved_...)` before an `*achieve`) and 3 `choice_purchased_adfree` checks. The counts change by a few from run to run, because the game's own `*rand` decides which options it lists in the test scenes.

Earlier runs found three differences, fixed before the final run:

- Blood Money and Wayhaven 3 use a second version of `scene.js`. Seven Blood Money page walks that start inside a `*fake_choice` option stopped with "It is illegal to fall out of a *choice statement", because the walk followed only Lords of Infinity's version. The walk now follows the rule both versions share.
- `*feedback` and `*subscribe` ask the player for a rating or an email address before a new page. The walk passed over them, so 3 walks into the ending scenes of Lords of Infinity and Blood Money disagreed with the game. They now turn a page.
- Option walks started with the page walk's page count instead of 0.

## Known gaps

- The comparison covers only the options the game lists and the paths the backups reach. Commands no backup or test scene reaches, such as `*setref` with a computed name, `*delete_array` of stats, `*restore_checkpoint` and `*goto_random_scene`, follow `scene.js` by reading only.
- Error messages are not compared: a walk that stops on an error is counted with the unknown-value stops.
