# WorkBuddy AI Install

1. Install: `python -B scripts/install.py --host workbuddy --pack all`.
2. WorkBuddy snapshots hooks at startup and ignores external edits until they are reviewed.
   Open the `/hooks` panel and approve the five pawstack entries (`SessionStart`, `PreToolUse`,
   `PostToolUse`, `Stop`, `PreCompact`) before expecting enforcement.
3. WorkBuddy only auto-loads `AGENTS.md` from the **project root**. The installed
   `<config>/AGENTS.md` holds the always-on pawstack block; the `SessionStart` hook re-injects it
   into every session so the rules apply globally.
4. Run pre-PR / pre-push checks directly when needed:
   `@PYTHON@ -B "@HOOKS_ROOT@/shims/cli_gate.py" pre-pr`
5. Preserve any text outside `<!-- PAWSTACK:START -->` / `<!-- PAWSTACK:END -->`.
