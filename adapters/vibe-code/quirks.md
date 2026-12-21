# Vibe Code quirks

- Advisory only (no pre-tool hooks): run `cli_gate.py pre-pr` before PRs; git hooks/CI enforce.
- Reads repo `AGENTS.md`: install per-repo with `--target-dir <repo>` (markers preserve text).
- Default `~/.vibe/pawstack` is a convention; override with `--target-dir`.
- Skills load via the `skill` tool; no native scheduler, use cron plus a fresh session.
