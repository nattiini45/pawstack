---
name: windows-runner
description: "Load when running builds, local servers, Docker/Supabase, or CLI tools on a Windows host."
---
# Windows runner
1. Use PowerShell 5.1 syntax: chain with `;` and check `$LASTEXITCODE` (never `&&`/`||`), call `curl.exe` (never PowerShell's `curl` alias), and pass JSON payloads via `--body @file.json` or stdin here-strings instead of inline quotes.
2. Keep sandboxing minimal: split command chains so only the single command needing network, port binding, or Docker named-pipe access runs outside the sandbox.
3. On sandboxed local servers, start the server, probe/test it, and stop it inside the same command (a sandboxed localhost server is unreachable from later commands).
4. Retry transient Windows sandbox Node `EPERM: mkdir` errors up to twice before escalating.
5. Pass explicit `encoding="utf-8"` on Python text file I/O and test direct runs without `-X utf8` so `cp1252` crashes surface locally.
6. Pin project-local `.venv` or required JDK paths explicitly per command rather than relying on global `PATH`.

**Reply:** commands run, any step elevated outside sandbox and why, clean teardown confirmed.
