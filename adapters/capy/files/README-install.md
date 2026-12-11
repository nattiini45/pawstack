# Capy.ai Install & Pre-PR Gate

Capy has no native PreToolUse hook API and its PR tool may bypass local git hooks.

1. Install into your Drive: `python3 -B scripts/install.py --host capy --target-dir <drive>`.
2. Before opening or updating any PR, run:
   `@PYTHON@ -B "@HOOKS_ROOT@/shims/cli_gate.py" pre-pr`
3. Preserve `preferences.yaml` and any text outside `<!-- PAWSTACK:START -->` / `<!-- PAWSTACK:END -->`.
