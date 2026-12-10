# Hermes quirks

- Register skills as individual folders under `~/.hermes/skills/pawstack/<name>/`; index shows 57 chars + `...`.
- Never edit `SOUL.md` or add `.hermes.md`/`HERMES.md` shadowing `AGENTS.md`.
- Probe `tool-policy.toml` in real mode (chat vs cron/oneshot) before unattended runs.
- Never kill gateways by raw PID or `/T`; use lifecycle commands.
- Detect actual shell (Git Bash vs PowerShell 5.1) instead of OS; isolate multi-profile memory and PC/VPS paths.
