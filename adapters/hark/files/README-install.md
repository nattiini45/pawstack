# Hark Install & Pre-PR Gate

Hark has no pre-tool hook API and opens PRs through its GitHub API tools, which bypass local git hooks.

1. Install into the Hark workspace sandbox: `python3 -B scripts/install.py --host hark` (default target `/workspace/pawstack`).
2. Register the always-on core as the project skill (one per Hark project, loaded every turn): `skill create scope=project` with `project_skill` from `hark-skills.json`.
3. Register each playbook as a Hark custom skill (`skill create` with `name`, `description` <= 160 chars, `content`) from `custom_skills` in `hark-skills.json`.
4. Before opening or updating any PR, run in the sandbox:
   `@PYTHON@ -B "@HOOKS_ROOT@/shims/cli_gate.py" pre-pr`
5. Hark's own approval rules (no sends, spends or merges without the owner's yes) sit above pawstack and align with the ask ladder.
