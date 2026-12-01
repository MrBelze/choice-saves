# Rename to Choice Saves

Plan for M10 (Rename to Choice Saves), promoted from D01 (Rename the project for any ChoiceScript game). The old names came from Choice of Games, a company, but the project reads any ChoiceScript game.

## Names

| Thing | Old | New |
|---|---|---|
| Window and docs | CoG Saves | Choice Saves |
| Launcher | `cog-saves`, `cog-saves stats` | `choice-saves`, `choice-saves stats` |
| Python package | `cogsaves/` | `choicesaves/` |
| Backup folder | `~/.local/share/cog-saves` | `~/.local/share/choice-saves` |
| Temp files | `.cogsaves-*.tmp` | `.choicesaves-*.tmp` |
| Repo folder | `~/Projects/games/choice-of-games` | `~/Projects/games/choice-saves` |

These keep the old name on purpose:

- `docs/evidence/*` and the text of done tasks in `TODO.md`. They record what was run then.
- The docstring of `choicesaves/savefile.py`, which says the format is the one the Choice of Games Steam builds write. That is a fact about the games.

## Backup folder

The app uses `~/.local/share/choice-saves`. While that folder does not exist and `~/.local/share/cog-saves` does, it uses the old folder instead, for the list and for new backups. So backups made before the rename stay visible and nothing has to move. If both folders exist, the new one wins.

T36 (Move the backup folder) renames the old folder with one `mv`. It runs only on the user's explicit yes, and only once `main` has the fallback code: the old launcher knows only the old folder, so it would show no backups after the move.

## Repo folder

T37 (Rename the repo folder) is done by the user, with the app window and every Claude session in the repo closed. Moving the folder from inside a session pulls it out from under that session.

```bash
cd ~/Projects/games
git -C choice-of-games worktree list
mv choice-of-games choice-saves
git -C choice-saves worktree repair ~/Projects/games/choice-saves/.claude/worktrees/*
mv ~/.claude/projects/-home-rikard-Projects-games-choice-of-games ~/.claude/projects/-home-rikard-Projects-games-choice-saves
choice-saves/choice-saves stats bloodmoney
```

- Before the move, remove worktrees that are finished: `git -C choice-of-games worktree remove <path>`. Their branches stay.
- `worktree repair` fixes the links of the worktrees that are left. Give it each worktree's new path: without paths it does not find worktrees that moved with the repo. Add the path of any worktree outside the repo folder too.
- Claude Code keeps a project's memory and transcripts in a folder named after the project path. The second `mv` keeps them with the project.
