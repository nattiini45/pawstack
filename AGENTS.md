# pawstack: repo rules for agents

Public repo: everything committed, pushed or written in a PR is published. No personal names, device names, home paths, internal hosts or IPs, private repo URLs or session ids. Exception: README or CHANGELOG may credit an upstream author already named in `THIRD_PARTY.md`.

## Layout
- Source: `core/`, `skills/`, `hooks/`, `adapters/`, `templates/`, `scripts/`, `packs.json`. Keep `README.md` and the rules table true for what you change.
- Per-change files, so parallel PRs never edit the same lines: one bullet in a new `changelog.d/<slug>.md` (never `CHANGELOG.md`); a new source's credit in a new `third_party/<slug>.md` (never a numbered `THIRD_PARTY.md` section), linked with each upstream GitHub repository URL it names in `README.md` (`Origins and attribution`); a new rule row in a new `core/rules.d/<slug>.md`.
- `dist/` is generated and gitignored. Never edit it; rebuild.
- `.devin-plugin/`, `rules/`, `adapters/devin/skills/`, and `plugins/` are the committed Devin and Antigravity plugins, generated from source. Never hand-edit; the Build command rewrites them, then commit them. Resolve a conflict there by rebuilding, not by hand-merging.
- A skill is `skills/<name>/SKILL.md` (no `pack:` frontmatter; `packs.json` is the sole source) plus its entry in `packs.json` (and `manual_only` where it applies). Never duplicate helper scripts across skills (embedded-file references auto-bundle `scripts/embedded_files.py`). Skill counts and host totals are derived from `packs.json` (`build.py --list-packs`); never write a literal count into `README.md`, a test or `check_budgets.py`. Its tests go in a new `hooks/tests/test_skill_<name_with_underscores>.py` (hyphens become underscores, or `unittest discover` skips the file).
- A harness is `adapters/<id>/manifest.json` plus `quirks.md`; scripts discover it, so `scripts/` needs no edit.

## Commands (Python 3.10+, stdlib only)
- Build: `python -B scripts/build.py --host all --pack all --write-repo-files`
- Determinism check, only after a build on the current branch (without `dist/` every host reports DRIFT; switching branches may leave stale bundles): `python -B scripts/build.py --host all --pack all --check`
- Budgets: `python -B scripts/check_budgets.py`
- Changelog entries: `python -B scripts/changelog.py check`
- Tests: `python -B -m unittest discover -s hooks/tests -v` (targeted module: `PYTHONPATH=hooks/tests python -B -m unittest <module> -v`; stage new files with `git add` before running `test_layout`, since `merge_sim.py` snapshots tracked files only)
- Before a PR: `python -B hooks/shims/cli_gate.py pre-pr`

## Invariants
- Every new hook, script or bug fix gets a regression test under `hooks/tests/` (`test_hooks.py`, `test_sources.py` for pack sources, `test_skill_<name_with_underscores>.py` for one skill), shown failing before the fix.
- Always-on text is budgeted. Prefer a hook, a check or an on-demand skill over a new always-on line, and report the bytes a change adds.
- A change to core rules, skills, hooks or the installer names the adapters it covers and the ones it does not.
