Evidence for T107 (Current page window follows the game), v1.3

On 2026-12-16, OpenAI Codex checked two page turns in each of two installed games.
The same Current page window showed both new pages in each run. It asked once
about spoilers and named the new Auto backup after each save.

| Game | Scene | Line at opening | After first turn | After second turn |
|---|---|---:|---:|---:|
| Lords of Infinity | `startup` | 1274 | 1293 | 1296 |
| Blood Money | `1-casimira` | 45 | 54 | 68 |

## How the check ran

- Playwright ran each installed game's HTML and scripts from `resources/app.asar` in an offline Chromium session. Each game started fresh. The check used Chromium as the watched executable and read the installed scenes.
- A temporary test copied each game's IndexedDB save payloads into a temporary save folder with Steam's file names and storage key headers. Steam, its native client integration and the user's save folders were outside this check.
- The test opened Current page on a Live manual backup and accepted the warning. On each turn it picked the first available option, pressed Next and waited for the window to update.
- Choice Saves ran its normal two-second polls. Each new view appeared 3.2 to 3.3 seconds after the files were written. The test checked the backup contents, the backup line and the highlighted first line against the game's saved `sceneName` and `lineNum` plus one.
