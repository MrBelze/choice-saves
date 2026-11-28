Evidence for T12 (In-game check: edited stat shows in the game), v1

Date: 2026-11-28. Steam running, Steam Cloud off.

## Steps

1. In the app, the user edited `check2 base` with Edit stats: Forceful 20 → 77 and Mystical 35 → 50, label `check3`. The new backup recorded `source: 2026-11-28_163348` and changes `{"forceful": ["20", "77"], "mystical": [35, 50]}`.
2. The user restored `check3` with the game closed.
3. The user launched the game and opened the stats screen.

## Result

- The stats screen showed **Forceful 77** and **Mystical 55**.
- After launch, the save files held:
  - `state`: forceful `"77"` (still a string), mystical `50` (still a number), line 142.
  - `statetemp`, rewritten by the game: forceful `"77"`, mystical `55`, line 149.
- Mystical 50 became 55 because the current page applies a fairmath +10% (50 + 50 × 0.1) when it replays. The edit dialog notes this for stats where `statetemp` differs.
- Steam again logged `SHA mismatch with cache - setting local changes` for both files and kept them.

## Conclusion

An edited and restored stat reaches the game. Stats the current page does not change show exactly the edited value.
