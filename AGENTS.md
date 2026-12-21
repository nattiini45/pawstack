# pawstack: repo rules for agents

Public repo: everything committed, pushed or written in a PR is published. No personal names, device names, home paths, internal hosts or IPs, private repo URLs or session ids. Exception: README or CHANGELOG may credit an upstream author already named in `THIRD_PARTY.md`.

## Layout
- Source: `core/`, `skills/`, `hooks/`, `adapters/`, `templates/`, `scripts/`, `packs.json`. Keep `README.md`, `CHANGELOG.md` (one line under `## Unreleased`) and the enforcer row in `core/rules-table.md` in sync with what you change.
- `dist/` is generated and gitignored. Never edit it; rebuild.
- `.devin-plugin/`, `rules/` and `adapters/devin/skills/` are the committed Devin plugin, generated from source. Never hand-edit; the Build command rewrites them, then commit them.
- A skill is `skills/<name>/SKILL.md` plus its entry in `packs.json`. Adding one changes the totals, pack lists and per-host install comments in `README.md`. A skill that reaches non-Hermes hosts also changes the skill-count assertions in `hooks/tests/test_hooks.py`; a Core skill also changes the `Core (12)` label in `scripts/check_budgets.py`.
- A harness is `adapters/<id>/manifest.json` plus `quirks.md`; scripts discover it, so `scripts/` needs no edit.

## Commands (Python 3.10+, stdlib only)
- Build: `python -B scripts/build.py --host all --pack all --write-repo-files`
- Determinism check, only after a build (without `dist/` every host reports DRIFT): `python -B scripts/build.py --host all --pack all --check`
- Budgets: `python -B scripts/check_budgets.py`
- Tests: `python -B -m unittest discover -s hooks/tests -v`
- Before a PR: `python -B hooks/shims/cli_gate.py pre-pr`

## Invariants
- Every new hook, script or bug fix gets a regression test under `hooks/tests/` (`test_hooks.py`, or `test_sources.py` for pack sources), shown failing before the fix.
- Always-on text is budgeted. Prefer a hook, a check or an on-demand skill over a new always-on line, and report the bytes a change adds.
- A change to core rules, skills, hooks or the installer names the adapters it covers and the ones it does not.
