# ZCode Advisory-First Install

ZCode enforces read-before-edit, stale-write, and safety scans natively. Do not duplicate those hooks.

1. Install rules & skills: `python -B scripts/install.py --host zcode --target-dir <dir> --repo-dir <repo>`.
2. Run pre-PR / pre-push checks via per-repo git hooks or directly:
   `@PYTHON@ -B "@HOOKS_ROOT@/shims/cli_gate.py" pre-pr`
3. Ready shim slot for future native ZCode hooks: `@PYTHON@ -B "@HOOKS_ROOT@/shims/zcode.py" <Event>`.
