# Changelog

## Unreleased

- Cross-project Antigravity session audit (368 sessions on one Windows machine):
  - **Added hooks (`hooks/`, E11–E15):** `guard-git.py` (blocks `git add -A`/`.`, unapproved force-push to `main`, local paths in commits), `check-wait-promise.py` (blocks stopping after promising a timed re-check while `fullyIdle: true`), `guard-shell.py` (catches Windows PowerShell 5.1 `&&`/`||`, multi-line inline `python -c`, missing `rg`), `check-rule-budget.py` (warns before 24 KB always-on rule truncation), `hooks.json` template, and `test_hooks.py`.
  - **Added skills:** `fanout-and-swarm` (E16), `decision-lock`, `session-learn`.
  - **Adjusted existing files:** `contracts/done-means-users-path.md` (match user device/form factor), `worker.md` (timed-wait promises, timeouts/budgets, `git add` discipline, shared-machine env vars & bg approval scripts), `skills/look-change` (anti-regression visual ratchet), `skills/unattended-run` (canary + checkpoint + quota handoff), `skills/cleanup` (agent scratch/work dirs + rule byte cap), `skills/ops-change` (sibling-project env check + read-only auth probe), `rules-table.md` (E11–E16), and `README.md` (Antigravity adoption + layout).

## 2026-12-09 — initial import

- Five contracts (evidence or label, done means the user's path, looks and sound, ask ladder, the brief), worker sheet, seven playbooks as skills, rules table (E1–E10).
- pstack (MIT) notice and adapted-pieces table in THIRD_PARTY.md.
