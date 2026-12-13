Evidence for T59 (Real-build check of the new readers), v1.1

Date: 2026-12-13. Code at `25b7960` on `m20-game-builds`, the commit of T58 (Read single-file compiled HTML builds), run in Claude Code (Opus) with the user.

## Result

- **Single-file compiled HTML:** the stats tool reads every scene of a real compiled build, with the same text as the game's source files. The reader needed no fixes.
- **NW.js `package.nw`:** not checked. No NW.js ChoiceScript game is installed here, and no public download was trustworthy enough. The user chose to defer this check, as D05 (Real NW.js build check).

## Compiled HTML build

No installed game is a single-file build: Blood Money, the three Wayhaven books, Lords of Infinity and Sabres of Infinity are all Electron `app.asar` builds. With the user's approval, a real build was made with ChoiceScript's own compiler:

1. Downloaded the ChoiceScript repository's `main` tarball (github.com/dfabulich/choicescript, commit `60a6c3e`, 1,618,642 bytes, SHA-256 `36deacba5f622db4fc327c62be95c8deb9fe13d52091af5796959b72bdd18c8f`). It went into a scratch folder outside the project. Neither the tarball nor the build is kept.
2. From the repository root, ran `node --require <preload> compile.js <game folder>/mygame.html` with Node 22. The preload sets `globalThis.rootDir = "web/"`. Without it, `compile.js` stops with `ReferenceError: rootDir is not defined` in `mygamegenerator.js`. The reason: `compile.js` declares `rootDir` only in its own module scope, but `mygamegenerator.js` runs in the global scope.
3. The output is `mygame.html` (490,872 bytes). One inline `<script>` holds `allScenes = {…}` with the sample game's seven scenes.

Checks, with the game folder holding only `mygame.html`:

| Check | Result |
|---|---|
| `load_scenes` scene names, against the keys the compiler wrote and the sample game's `scenes/*.txt` | All three give the same seven names: animal, choicescript_stats, death, ending, gosub, startup, variables |
| Each scene's text, against its source `.txt`, line by line | All seven match (9 to 87 lines each) |
| `./choice-saves stats --game-dir <game folder> --all` | Exit 0. Reports `mygame.html (7 scenes, 6 played)` and reads `choicescript_stats` as the stats screen |
| The same report from the sample game's plain `scenes` folder | Identical, apart from the title and `Game files` lines |
| Name, size, mtime and SHA-256 of every file in the game folder, before and after both runs | Unchanged |

The report marks both stats `loop`, because `death.txt` line 20 jumps back to `ending`. That is the stats tool's usual handling of a scene loop. It is not a reader problem.

## NW.js build

D05 (Real NW.js build check) records the open check. To run it on a real NW.js game, use the same method:

1. Snapshot the install folder.
2. Run `./choice-saves stats --game-dir <install folder> --all`.
3. Compare the scene list with the files in `package.nw`.
4. Check that the snapshot is unchanged.
