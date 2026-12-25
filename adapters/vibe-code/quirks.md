# Vibe Code quirks

- Installs user-level `AGENTS.md` and `skills/` under `$VIBE_HOME` (`~/.vibe` by default), so every session loads them; project `AGENTS.md` files take precedence.
- Advisory only (no pre-tool hooks): run `cli_gate.py pre-pr` before PRs; git hooks/CI enforce.
- No native scheduler; use cron plus a fresh session. Run `/reload` after skill changes in a live session.
