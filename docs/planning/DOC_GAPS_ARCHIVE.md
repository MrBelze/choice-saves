# DOC_GAPS archive

Closed entries moved verbatim from `TODO.md` § DOC_GAPS: 4 entries recorded 2026-12-04 to 2026-12-04, moved on 2026-12-04.
Each entry is an observation as of its own date; later entries correct earlier ones.
Do not edit; record corrections in TODO.md.
Still open in TODO.md: none.
Moved-out content now lives in: docs/planning/stat-tool.md (draft section, Decisions and Known gaps).

## Moved 2026-12-04

* 2026-12-04: docs/planning/stat-tool.md (draft section) says `--draft` leaves out stats that only an imported save sets, but README.md and `statcli.draft_names` include them.
* 2026-12-04: resolves the 2026-12-04 entry on `--draft` and imported stats: the code is right (T40 added them on purpose), and docs/planning/stat-tool.md (draft section) now says import-only stats are included.
* 2026-12-04: docs/planning/stat-tool.md (Decisions, "No save import") says limits come from the game's own files only, but T40 added `imports_from`, so limits can include an earlier game's save.
* 2026-12-04: resolves the 2026-12-04 entry on the "No save import" decision: the code is right (T40 added `imports_from`), and docs/planning/stat-tool.md (Decisions and Known gaps) now says an imported save counts through `imports_from` or `--import-from`.
