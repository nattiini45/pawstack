# Claude Code hooks

The enforcers E11–E21 from `rules-table.md` as Claude Code hooks: five Node scripts, no dependencies, Node 18.15 or later. Other harnesses: same checks, own wiring.

| Script | Event | Enforces | Action |
|---|---|---|---|
| `pretool.mjs` | PreToolUse: shell, file sends, paid MCP tools | E11 inline scripts · E14 public surface and licences · E15 stash across worktrees · E16 paid calls without a cap · E17 push budget · E20 GIF sends · E9 bulk deletes | warn · ask/deny · deny · deny · warn, then ask · deny · ask |
| `posttool.mjs` | PostToolUse: edits and shell | E21 BOM, mojibake, mixed line endings · E13 gate files touched · exit-code notes (PowerShell native stderr, robocopy, pipes) | warn |
| `stop.mjs` | Stop | E12 a "waiting" reply with no background task or schedule armed | block |
| `precompact.mjs` | PreCompact | E18 writes `.claude/state/ledger.md`; tells the summary to keep owner rulings, open asks, jobs, spend | side effect |
| `session-start.mjs` | SessionStart | E19 machine facts (Windows), uncommitted count, worktrees, owner decisions file; E18 ledger after a compaction | context |

"ask" puts the call in front of the owner as a permission prompt; "deny" refuses it with the reason; "warn" adds context and lets the call run.

## Install

1. Copy this folder to `<project>/.claude/hooks/pawstack/` (or `~/.claude/hooks/pawstack/` and change the paths).
2. Merge `settings.example.json` into `.claude/settings.json`. It uses exec form (`node` plus args), so no shell quoting differs between Git Bash, PowerShell and cmd.
3. Optional `.claude/pawstack.json`: `decisionsFile`, `gatePatterns`, `paidToolPattern`, `uncommittedWarnAt`, `pushWarnAt`, `pushAskAt` (defaults in `lib.mjs`).
4. Paid tools: the owner writes `.claude/spend.json` `{"cap": 300, "spent": 0, "unit": "credits"}`; the agent adds each call's cost.
5. Add `.claude/state/` to `.gitignore`.
6. Check: `node --test hooks/claude-code/test/hooks.test.mjs`.

## What was verified

- The I/O shapes (`permissionDecision` deny/ask, `additionalContext` for PreToolUse/PostToolUse, Stop `last_assistant_message`, `background_tasks`, `stop_hook_active`, SessionStart stdout, PreCompact stdout as summary instructions, exec form) were read from the Claude Code hooks reference on 2026-12-09.
- The test suite feeds each script that stdin JSON in a temporary repo: 11 tests pass on Windows (Node 24); two rules broken on purpose made their tests fail.
- Unverified: the scripts have not yet run inside a live Claude Code session, and the shape of `background_tasks` is treated as "any non-empty list or object".
