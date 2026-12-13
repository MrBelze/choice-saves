Evidence for T60 (Review M20 changes), v1.1

Date: 2026-12-13. Reviewed branch `m20-game-builds` from `main` (`4368113`) to `a0ac11b`, which is T59 (Real-build check of the new readers). The review followed the order in structured-project-workflow-reference.md (Milestone review). T57 (Read NW.js package.nw builds) and T58 (Read single-file compiled HTML builds) were written in OpenAI Codex. This review ran in Claude Code (Opus). The fix commits are on the same branch.

After the fixes, 438 tests pass. The reports and drafts of the four configured games are the same as on `main`. The report for T59's compiled HTML build is unchanged.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. The fixes are in `7c96c44` (refactor(gamefiles): one finder per build type).

| # | Finding | Outcome |
|---|---|---|
| 1 | `load_scenes` was a ladder of branches with seven `tried.append` calls. The install-folder message said only a `scenes` folder counts. | Fixed. Four finders run in a loop, and each returns the scenes or why it found none. |
| 2 | The `package.nw` folder branch repeated the install-folder search. | Fixed. Both use `_from_tree`. |
| 3 | The HTML reader subclassed `HTMLParser`, decoded and parsed the whole page, and ran its regex over every script. For a 22 MB page that cost about 45 ms and a peak of about 133 MB. | Fixed. `_html_scenes` decodes only the scripts that mention `allScenes`. |
| 4 | `_from_archive` had an `allow_root` flag, set for zips only. | Fixed. Asar and zip both use the folder rule: the root, or the shallowest `scenes` folder. A test covers asar root scenes. |
| 5 | A closure was stored for every scene file. | Fixed. `_build` takes one read function. |
| 6 | The zip exception tuple was unexplained, and a damaged entry's error did not name the scene. | Fixed. `_ZIP_ERRORS` and `_READ_ERRORS` are named and explained. A test covers a damaged entry. |
| 7 | The tests repeated the zip-writing block four times, and `write_html` wrote a format compile.js never produces. | Fixed. A `make_zip` helper, HTML in compile.js's form, and an HTML game in the same-scenes test. |
| 8 | `compiled` stays empty for HTML builds, and nothing said so. | Fixed. The field's comment says so. |
| 9 | The HTML reader builds its `GameSource` itself instead of calling `_build`. | Skipped. `_build` would mark every scene as read from `.txt.json`. |
| 10 | When nothing is found, the `package.nw` folder is walked twice. | Skipped. It only happens when no scenes are found, and costs 10 to 40 ms. |
| 11 | Non-game pages such as `LICENSES.chromium.html` are read to look for `allScenes`. | Skipped. A few ms, and only after every other source has failed. |
| 12 | One listing interface for every source. | Skipped. The finder loop already removes the duplication, and a whole-tree listing would lose the folder search's early exit. |

## /code-review high main

The fixes are in `d3f3844` (fix(gamefiles): keep looking past allScenes code that is not JSON).

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | When an archive has `startup.txt` at its root, every root `.txt` is read as a scene. That now holds for asar too. | Skipped. The layout is rare, ChoiceScript scenes are UTF-8 anyway, and zips already behaved this way. |
| 2 | nit | docs/planning/stat-tool.md said an asar uses only its `scenes` folder. | Fixed. |
| 3 | nit | An `allScenes = {` match that is not JSON stopped the HTML search with an error. | Fixed. Such matches are passed over and reported only when the page has no usable object. Covered by `test_html_passes_over_assignments_that_are_not_json`. |
| 4 | nit | Minified data such as `var n=0,allScenes={...}` was not recognised. | Fixed. Covered by the same test. |

## /security-review

No findings. Zip entry names are only read from the archive. Nothing is extracted, and no name becomes a filesystem path. HTML is matched with regexes and parsed with the standard JSON decoder, and no script is run. Scene text flows only into the parser and the printed report.
