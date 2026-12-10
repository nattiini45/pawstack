# Claude Code quirks

- Load rules via `CLAUDE.md` (`@import`) and `~/.claude/rules/`; set `PYTHONUTF8=1` in `settings.json` `env`.
- Windows dual shell: `Bash` is Git Bash (POSIX); `PowerShell` is native Windows.
- Pass `model` + `effort` on `Agent`/`Task` unless `fork` or pinned `.claude/agents/*.md` sets them.
- Subagents default to background; pass `run_in_background: false` to block.
- Desktop virtualizes `%APPDATA%`; auto-mode classifier fails open.
