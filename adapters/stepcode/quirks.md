# StepCode quirks

- Native plugin skills live in `~/.stepcode/plugins/pawstack/skills`; restart StepCode after install or update.
- Run `/pawstack-core` to load the core rules, or merge the plugin's `AGENTS.md` into `~/.agents/AGENTS.md` for always-on context.
- Hooks are advisory only. Run `python -B "~/.stepcode/plugins/pawstack/hooks/shims/cli_gate.py" pre-pr` before publishing.
- Use native StepCode tools; delegate only when authorized.
