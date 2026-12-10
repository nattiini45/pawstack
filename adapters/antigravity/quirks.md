# Antigravity quirks

- Rule files truncate at 24 KB; keep always-on <= 10 KB (20K skill pool).
- `read_file` caps at 800 L / 45 KiB: read remaining ranges before acting.
- `run_workflow` in plan-execute must never pass `type_name="self"`.
- `/swarm`: workers draft in-sandbox scripts; lead runs unsandboxed once.
- Remote MCP uses `"serverUrl"` (sync `~/.gemini/{config,antigravity}/mcp_config.json`); Win shell is PS 5.1.
