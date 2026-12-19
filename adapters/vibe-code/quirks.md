# Vibe Code quirks

- Advisory only: no pre-tool hook API. Run `cli_gate.py pre-pr` before each PR; git hooks/CI enforce.
- Reads repo-level `AGENTS.md`: per-repo rules install with `--target-dir <repo>` (markers preserve text).
- Default `~/.vibe/pawstack` is a convention; override with `--target-dir`.
- Skills load via the `skill` tool; no native scheduler, use cron plus a fresh session.
