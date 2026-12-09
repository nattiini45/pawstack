# Hooks

Deterministic enforcers for rules that prose did not hold. Node, no other dependencies. Format: Claude-Code-compatible hooks as documented for Qoder (exit 2 blocks and feeds stderr to the agent; stdout `additionalContext` injects a line).

**House rule (E11):** a hook that blocks prints its rule id and the fix. A bare exit 2 is a bug. A hook never starts a review or another agent, and stays silent when clean. The owner removed an earlier post-commit review hook because it blocked with no message and caused substitute review rituals.

| Hook | Event | Does | Rule |
|---|---|---|---|
| `stage-by-name.js` | PreToolUse Bash | blocks `git add -A/./--all`, `git commit -a`; lists dirty files | E12 |
| `fork-pr-target.js` | PreToolUse Bash | in a clone with `upstream`, blocks `gh pr create` without `--repo <fork>` and `git push upstream` | E13 |
| `edit-reread.js` | PostToolUseFailure Edit/Write, PostToolUse Read, PreToolUse Edit | after an edit fails on changed text, blocks the retry until the file is read again | E14 |
| `prompt-context.js` | UserPromptSubmit | one line of context for an identical re-sent prompt (Retry) and for a question with no go | E15 |
| `stop-prose-question.js` | Stop | **opt-in, not in the example settings.** Blocks once when a turn ends on a prose question; exits 0 on `stop_hook_active` | E16 |

Install: copy `settings.example.json` into `~/.qoder/settings.json` (user) or `.qoder/settings.json` (project), replace `<pawstack>` with the absolute path to this repo, restart the app. Run `node hooks/test.js` first; it shows each hook firing and staying quiet.

**Proposed, not built** (spec only; build when the owner picks them):
- Pre-push CI parity: run the repo's `ci:local` script (same commands and flags as CI) and block on failure. Better as a git `pre-push` hook per repo than an agent hook.
- Stop, in-flight guard: block while started agents or background jobs have no callback. Needs task state the Stop input does not carry; unverified that the transcript holds it reliably.
- PreToolUse on `supabase db push`: list remote migrations first, block on mismatch.
- SessionStart: inject `worker.md`, the host binding and the connected MCP servers.
