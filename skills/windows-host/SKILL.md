---
name: windows-host
description: "Load on a Windows machine before the first command, and when something fails only on Windows: quoting, paths, line endings, encodings, exit codes, browsers."
---
# Windows host
1. Ask where a repo goes (drive and folder); don't probe disks.
2. Before the first edit or test: read `core.autocrlf`, `git ls-files --eol` and `.gitattributes`. Keep each file's line endings. Never renormalize files older refs hold as CRLF. A fresh worktree's checks pass before fan-out.
3. Scripts: anything over one line goes in a file; commit with `-F`. Don't nest PowerShell inside bash or the reverse. Git Bash rewrites leading-slash arguments: set `MSYS_NO_PATHCONV=1`.
4. Text: write UTF-8 without BOM for JSON and JS; read PowerShell output with `utf-8-sig`. Scripts for PowerShell 5.1 stay ASCII. Edit JSON by parse and dump, never by regex.
5. Exit codes are not outcomes: PowerShell 5.1 turns native stderr into an error record; robocopy 0–7 is success; a pipe returns the last command's code. Read the output.
6. Paths: use a short scratch root (long paths break git, image tools and module loaders). `python` may be the Store alias: use `py`. Error text may be localised.
7. The desktop app's AppData is virtualised: folders it creates there are invisible to other programs and to the owner's shell. Install tools and browsers under the user profile (`PLAYWRIGHT_BROWSERS_PATH`). Back up `~/.claude.json` before editing; the app may rewrite it.
8. Hooks: use exec form (`node` plus args); in PowerShell hooks write `$env:VAR`, never a bare `$VAR`. Test each hook once by hand.

**Reply:** the machine facts you read (autocrlf, shells, free space), anything you changed.
