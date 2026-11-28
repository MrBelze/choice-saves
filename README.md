# CoG Saves

A small desktop tool to back up, restore and edit saves for Choice of Games titles on this PC. It supports Blood Money (Steam, native Linux). Each game is described by one config file in `games/`.

Status: in development. See [TODO.md](TODO.md).

## Requirements

- Python 3.12 with Tkinter (standard library only)
- For tests: pytest (`apt install python3-pytest`)

## Start the app

```bash
~/Projects/games/choice-of-games/cog-saves
```

Or, from the project folder: `python3 -m cogsaves`.

Backups are stored in `~/.local/share/cog-saves/<game>/`.

## Tests

```bash
python3 -m pytest -q
```

Tests use temporary folders and small synthetic fixtures. They never read or write the real save folder.
