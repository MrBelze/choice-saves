Evidence for T110 (Review M31 changes), v1.3

Date: 2026-12-17. Reviewed branch `codex/m31-app-icon` from `main` (`74d6aa9`, the same commit as `origin/main`) to `797fe82`, 2 commits. The review followed the order in structured-project-workflow-reference.md (Milestone review) and ran in Claude Code (Opus). The user made T108 (Make the app icon) in ChatGPT, and T109 (Show the icon on every window) was made in OpenAI Codex. The fix commits are on the same branch, `88ff71e` and `729ea04`.

The three commands ran as `/simplify main...HEAD`, `/code-review high main` and `/security-review`, which compares with `origin/HEAD`, also `origin/main`.

After the fixes, 891 tests pass with warnings treated as errors (891 before the review; the fixes added assertions, not tests), `ruff check .` and `ruff format --check .` pass, and TODO.md validates.

## /simplify main...HEAD

Four review angles: reuse, simplification, efficiency and altitude. Findings that several angles reported are listed once.

| # | Finding | Outcome |
|---|---|---|
| 1 | Altitude and reuse: the Stats, Current page and Edit stats windows each passed `class_=WINDOW_CLASS` themselves, so a new window could miss the class that the README launcher's `StartupWMClass=Choicesaves` matches. Tk gives a plain `Toplevel` the class `Toplevel`; it does not copy the root's class. | Fixed in `88ff71e`: `gui_common.AppWindow` sets the class, and the three windows use it. |
| 2 | Altitude and reuse: `ConfirmationDialog`, used for the Restore, Delete and Spoiler warning dialogs, keeps the class `Toplevel`. It subclasses `simpledialog.Dialog`, whose `__init__` creates the `Toplevel` without a class. | Skipped. The fix would rebuild the dialog without `simpledialog`. GNOME groups these transient dialogs, and Tk's message boxes, with their parent window, so they match the app through the main window. They still get the icon from `iconphoto`. The `AppWindow` docstring records this. |
| 3 | Simplification: `_set_window_icons` found the 32 px image again by its width, and the `continue` at the end of its `except` did nothing. | Fixed in `88ff71e`: the images are stored by size. |
| 4 | Simplification: the Games heading was created and then given its image in a second call. | Fixed in `88ff71e`: one `ttk.Label` call. tkinter leaves out an option set to `None`, and a ttk label without an image shows only its text. |
| 5 | Simplification: the icon test made its checks inside an overridden `mainloop`. A failed check skipped the cleanup and left a root with its 2-second poll timer running. | Fixed in `88ff71e`: the checks run after `main()` returns, with the cleanup in `finally`. |
| 6 | Simplification: `App.__init__` could load the icons itself instead of taking `sidebar_icon` from `main`. | Skipped. The error message boxes that `main` can show before `App` exists would lose the icon. |
| 7 | Reuse in tests: the test's `TestRoot` repeats the lines of the `make_app` fixture that create, skip and withdraw a root. | Skipped. `main` creates its own root, so the fixture cannot be used, and the copy is two lines. |
| 8 | Efficiency: nothing to change. Loading the three icons takes about 5 ms at startup, against about 105 ms for `tk.Tk()`. Only the 32 px image stays alive, for the heading. The new test takes about 0.1 s. | No change needed. |

## /code-review high main

No CLAUDE.md or AGENTS.md exists in the repository, so the conventions angle had only the user's global rules to check, and the diff breaks none of them.

| # | Severity | Finding | Outcome |
|---|---|---|---|
| 1 | nit | If `main` found no installed game, the icon test would wait forever on the modal error box instead of failing. | Fixed in `729ea04`: the test replaces `messagebox.showerror` with a call that fails the test. |
| 2 | nit | No test checked the Edit stats window's class, which `88ff71e` moved to `AppWindow`. | Fixed in `729ea04`: `test_edit_dialog_logs_edited_backup_and_changes` checks it. |
| 3 | nit | The Games heading's vertical padding went from 10 to 4 pixels for the 32 px icon, also when the icons cannot load and the heading shows only text. | Fixed in `729ea04`: the padding is 4 pixels with the icon and 10 without. |

## /security-review

No findings. `tk.Tk(className="Choicesaves")` makes tkinter read `~/.Choicesaves.tcl` and `~/.Choicesaves.py` at startup instead of `~/.Tk.tcl` and `~/.Tk.py`. Both are in the user's home folder, which the app trusts, so the change adds no new input. The icon paths are built from the module's own folder and the fixed sizes 256, 64 and 32, and a file that cannot load only skips that size. The branch adds no subprocess call, `eval`, deserialization, network access or file write.

## Test runs

After the fixes, `tests/test_gui.py` alone passed 20 of 20 runs in a row on the branch, 162 tests each, with warnings treated as errors. Xephyr is installed here, so the runs used the nested X server that T105 (Fix the flaky focus tests) added.

## Not checked on the desktop

The user saw the icon on the main, Stats and Current page windows in the taskbar and Alt+Tab for T109, before the fixes. `88ff71e` gives each window the same class through `AppWindow`, and GUI tests check the class of the main, Stats, Current page and Edit stats windows. `729ea04` changes the heading's padding only when the icons are missing. Neither commit was checked on the GNOME desktop.
