# WorkBuddy AI quirks

- Config dir: `WORKBUDDY_CONFIG_DIR` (desktop `~/.workbuddy-ai`).
- `AGENTS.md` auto-loads from the **project root** only; `SessionStart` re-injects the installed block.
- Hooks run under **Git Bash** on Windows: bind an absolute interpreter.
- External `settings.json` hook edits need review in `/hooks`.
- `Stop` blocks via `{"continue": false}`; `decision: "block"` is deprecated.
- Native read-before-edit guards exist: do not duplicate them.
