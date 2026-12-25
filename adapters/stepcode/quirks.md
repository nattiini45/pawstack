# StepCode quirks

- Skills live in `~/.agents/skills`; restart StepCode after install or update.
- Hooks are advisory only. Run `python -B "~/.agents/hooks/shims/cli_gate.py" pre-pr` before publishing.
- Use native StepCode tools; delegate only when authorized.
