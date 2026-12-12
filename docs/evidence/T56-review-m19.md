Evidence for T56 (Review M19 changes), v1.1

Date: 2026-12-12. Reviewed branch `m19-guard-limits` from `main` (`e0116db`) to `1c604bf` (T55), in Claude Code (Opus), in the order structured-project-workflow-reference.md (Milestone review) gives. Fix commits are on the same branch.

After the fixes, the full test suite passes (424 tests), and the reports and drafts of the four configured games are the same as on `main`.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Fixes in `89525f9` (refactor(stats): share block structure between the parser and flow).

| # | Finding | Outcome |
|---|---|---|
| 1 | The guard code and `flow.py` each had their own indentation tree, `*if`-chain grouping and option lookup, and already read malformed chains differently. | Fixed: `block_tree`, `is_chain`, `statements` and `choice_options` in `choicescript.py`, used by both. |
| 2 | The guard helpers passed the same four values through six functions, checked for None in five places, and treated top-level lines as a special case (`children[-1]`). | Fixed: one `_Guards` class; top-level lines have the parent `len(lines)`. |
| 3 | Each subtract walked its guard's block again, so one guard over 1000 subtracts took 2.9 s. | Fixed: one walk up with a running drop, and each statement's drop is cached; 0.1 s. |
| 4 | The subtract was parsed again to get its amount, and the `*set`/`*rand` classification was copied from `_scene_ops`. | Fixed: the amount is passed in, and `_set_spec` is shared. |
| 5 | `conjuncts`/`disjuncts` and `lower_bound`/`lower_bound_if_false` were near copies. | Fixed: `_parts`, and `lower_bound(..., holds=False)`. |
| 6 | `flow.py` had a second `*gosub` branch that gave the same value as the original two lines. | Fixed: the branch is removed. |
| 7 | The subroutine memo mixed in-progress markers and results under keys of two types. | Fixed: a `_Calls` object with a separate set for recursion. |
| 8 | `flow.py` repeated the low-pass check from `_floor`, and ran subroutines once per value even for stats without guards (200 calls, 30 stats: 0.21 s to 0.91 s). | Fixed: the start value is passed only for stats with a guarded decrease; `_known` helper. |
| 9 | Three tests repeated the same list comprehension of guard floors. | Fixed: a `guards()` helper. |
| 10 | Guard floors come from the indentation tree instead of clamps on the flow graph's condition edges, so a `*goto` loop inside a guarded block, an early exit and a literal `*set` on the way are not followed. | Deferred: D04. |
| 11 | Nested subroutines called at different values can multiply runs (2^depth). | Skipped: real `*gosub` nesting is 2 to 3 levels, and #8 limits it to stats with a guarded decrease. |
| 12 | The same test subroutine text appears in tests/test_flow.py and tests/test_statlimits.py. | Skipped: a short repeat across two files, not worth a shared fixture. |

## /code-review high main

Fixes in `6aed91b` (test(stats): cover the paths the M19 code review found untested).

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | pre-existing | A guard outside a `*goto` loop still caps the subtracts inside the loop, so a menu loop in a guarded block gets a min that is too high. | Deferred: D03 (D04 would remove it). |
| 2 | nit | docs/planning/stat-tool.md said every stat's subroutines run once per value at the call; after #8 above, only stats with a guarded decrease do. | Fixed. |
| 3 | nit | No test for a recursive `*gosub` when the value at the call is passed, where only the label catches the recursion. | Fixed: `test_recursive_gosub_with_a_guard_is_unclear`. |
| 4 | nit | The guard code now groups malformed `*if` chains as `flow.py` does, with no test. | Fixed: `test_guards_in_malformed_chains_follow_the_flow_graph`. |
| 5 | nit | No test keeps a large guarded block fast. | Fixed: `test_large_guarded_block_is_fast` (0.13 s against a 1 s limit). |

## /security-review

No findings. The change does in-memory analysis of scene text that is already parsed. Conditions are matched with fixed regexes and turned into numbers with `int()`. Nothing is evaluated. The change adds no file, path, subprocess or deserialization code, and its new code returns only numbers.
