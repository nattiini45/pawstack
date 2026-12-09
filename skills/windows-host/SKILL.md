---
name: windows-host
description: "Load on a Windows host before shell scripting, multi-line edits, long test runs or deletions."
---
# Windows host
1. PowerShell syntax only in the PowerShell tool, POSIX only in Bash. Commands handed to the owner name their shell.
2. Scripts longer than a few lines, or with quotes, apostrophes or backslashes: write them to the scratch folder and run the file. No inline heredoc Python or Node.
3. Paths: the session scratch folder, never `/tmp` for Windows programs. Keep build and worktree paths short. Set `MSYS_NO_PATHCONV=1` for arguments that start with `/`. Normalise separators before comparing paths.
4. Python: set `PYTHONUTF8=1`, and call the interpreter that has the packages (the project venv) by path. Check that a tool exists before piping into it.
5. Long argument lists (lint, test files) go through a file list or shards; cmd.exe stops at 8 KB.
6. Deletes: `git worktree remove`, or `Remove-Item -LiteralPath` with literal paths. Unlink a junction before removing a folder that holds one. Never `cmd /c rd`.
7. Line endings: after an agent edit, `git ls-files --eol` on the touched files. Repos agents edit get a `.gitattributes`.

**Reply:** nothing extra; this skill only prevents retries.
