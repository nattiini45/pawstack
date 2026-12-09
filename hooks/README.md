# Hooks

Zero-dependency Node.js (>= 20) guards for mechanical rules in [rules-table.md](../rules-table.md).

| Script | Hook point | Enforces | Failure prevented |
|---|---|---|---|
| `pre-tool-patch-guard.mjs` | Agent `PreToolUse` (`patch`) | H1 | Stale patches, ambiguous `old_string`, binary targets, repeated unchanged patches |
| `pre-tool-loop-guard.mjs` | Agent `PreToolUse` (read/search/skill/web/patch/write tools) | H2 | Identical no-progress tool calls repeated until the turn is wasted |
| `protect-rule-files.mjs` | Agent `PreToolUse` (`write_file`/`patch`) | H11 | Agents relaxing their own owner-approved gates |
| `check-run-receipt.mjs` | Run/task completion check | H13 | Done claims with missing artifacts, failed/skipped work, unhealthy reviewers or unaccepted fallbacks |
| `handoff-consistency-guard.mjs` | Git `pre-commit` (opt-in) | H14 | Staged live changes without a durable checkpoint |
| `test-hermes-audit-hooks.mjs` | Test command | H1–H14 | Regressions in the guards |

## Wiring

Point the harness's `PreToolUse` hook at the scripts. They read the usual harness JSON shape (`tool_name`, `tool_input`, `session_id`) from stdin and exit `2` with an actionable reason when blocked.

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "patch",
        "hooks": [
          { "type": "command", "command": "node /path/to/pawstack/hooks/pre-tool-patch-guard.mjs" },
          { "type": "command", "command": "node /path/to/pawstack/hooks/protect-rule-files.mjs" }
        ]
      },
      {
        "matcher": "read_file|search_files|skill_view|web_search|web_extract|patch|write_file",
        "hooks": [
          { "type": "command", "command": "node /path/to/pawstack/hooks/pre-tool-loop-guard.mjs" },
          { "type": "command", "command": "node /path/to/pawstack/hooks/protect-rule-files.mjs" }
        ]
      }
    ]
  }
}
```

The patch guard also accepts direct flags for a manual check:

```sh
node hooks/pre-tool-patch-guard.mjs --path src/app.ts --old-string 'old text' --new-string 'new text'
```

The loop guard keeps per-session state in `.pawstack/loop-state.json`. Set `PAWSTACK_LOOP_STATE_FILE` to move it, or `PAWSTACK_LOOP_ALLOW=1` for an intentional repeat. It fingerprints file reads with size and mtime, so a changed file resets the loop.

The rule guard protects `SOUL.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `worker.md`, `rules-table.md`, `tool-policy.toml` and `contracts/` by default. Copy `templates/rules-manifest.json`, fill in SHA-256 `hashes`, and set `PAWSTACK_RULE_MANIFEST` to it; set `PAWSTACK_RULE_APPROVAL=1` only for an owner-approved change. CI should fail on manifest drift; the hook is the direct-write layer, not the only boundary.

## Run receipts and handoffs

```sh
node hooks/check-run-receipt.mjs path/to/receipt.json
```

A receipt names `revision`, `expected_postcondition`, `actual_readback`, `probe_source`, `timestamp`, `status`, optional `artifact_hash`, `tasks`, `reviewers` and fallback acceptance. A `done` receipt cannot contain failed/skipped tasks or unhealthy reviewers.

The handoff guard is opt-in so repositories without a checkpoint convention are not blocked:

```sh
PAWSTACK_REQUIRE_HANDOFF=1 node hooks/handoff-consistency-guard.mjs
```

It requires a changed non-empty `HANDOFF.md` or `STATUS.md` when live files are staged. Set `PAWSTACK_ALLOW_NO_HANDOFF=1` only for an intentional exception.

## Tests

```sh
node --test hooks/test-hermes-audit-hooks.mjs
```
