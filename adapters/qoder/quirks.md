# Qoder quirks

- `Write` can silently truncate long files: prefer `Edit`; check lines + `git diff --stat`.
- Stale `Edit` fails: re-read, anchor one unique line; verify `Grep` misses with shell `grep`.
- `--body-file` over heredocs; no `cd X && ...` outside workspace; list roster before `subagent_type`.
- Chat: `callbackMode: supervise`, ~8 KB reply cap; rejected ask + repeat prompt = Retry.
- Browser 0x0 (no WebGL/localhost); exit-2 hooks print `rule_id` + fix.
