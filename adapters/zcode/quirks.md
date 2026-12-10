# ZCode quirks

- ZCode enforces read-before-edit, stale-write, Write/Edit safety scans, security scanning, and read limits natively: do not duplicate those hooks.
- Use Plan Mode for non-trivial scopes; honor explicit subagent reasoning levels and scheduled-task nesting limits.
- Background wakes are event-driven; drain or persist in-flight tasks before stopping.
- Safety hooks roll out advisory-first; enforce commit/push/PR gates through per-repo git hooks and `cli_gate.py`.
