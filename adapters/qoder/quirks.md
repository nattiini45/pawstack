# Qoder quirks

- `Write` can silently truncate long files: prefer `Edit`; check lines + `git diff --stat`.
- Stale `Edit` fails: re-read and anchor one unique line; verify `Grep` misses with shell `grep`.
- Use `--body-file` over heredocs; avoid `cd X && ...` outside workspace; list roster before `subagent_type`.
- Chat sessions: `callbackMode: supervise`, ~8 KB reply cap; rejected ask + repeat prompt = Retry.
- Browser is 0x0 (no WebGL/localhost); exit-2 hooks print `rule_id` + fix.
