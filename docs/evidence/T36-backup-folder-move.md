Evidence for T36 (Move the backup folder), v1

Date: 2026-12-01. Code at commit `6c3b841` (T35), on `main` and on the rename branch. The user said yes to the move in chat.

## Before

- `main` was fast-forwarded to the rename first, so no checkout still runs code that only knows `~/.local/share/cog-saves`.
- No Choice Saves or CoG Saves window was running. `~/.local/share/choice-saves` did not exist.
- `~/.local/share/cog-saves` held 95 backups (Blood Money 37, Book One 32, Book Two 24, Book Three 2): 908 entries, 714 of them files.
- Both folders are on the same file system (`/home`), so the move is a rename, not a copy.

## Move

```bash
mv -n -T ~/.local/share/cog-saves ~/.local/share/choice-saves
```

## After

- `~/.local/share/cog-saves` no longer exists.
- For every entry, the relative path, type, size, mode, modification time and SHA-256 under `~/.local/share/choice-saves` are identical to the list taken before the move (908 of 908).
- `backup_root()` returns `~/.local/share/choice-saves`. `verify_backup` passed for all 95 backups, and `scan_backups` reported no problems.
- The window, built hidden with the real configs from this branch and from `main`, lists 37, 32, 24 and 2 backups.

## Save folders

The Blood Money and Book One and Two save folders are unchanged since before T32 (Rename the Python package). In the Book Three folder, `state` and `statetemp` changed at 18:26. Wayhaven Book Three was running from 18:24, and it writes those files itself. Only restore writes to a save folder, and no restore ran.
