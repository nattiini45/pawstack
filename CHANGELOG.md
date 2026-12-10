# Changelog

## Unreleased

- **Hark adapter (`adapters/hark/`, tier `full`, advisory hooks):** always-on core compiles to a Hark project skill (`project-skill.md`), playbooks to Hark custom skills, both packaged in `hark-skills.json`; `cli_gate.py pre-pr` runs in the sandbox before each PR. `build.py`, `install.py` and `check_budgets.py` now cover 7 harnesses.
- **`tear-model-test` skill (`verify-and-qa`):** when and how to use Tear (https://github.com/anomalyco/tear) for deterministic simulation and model-based property tests of stateful, concurrent and sync code.
- **Unified multi-harness `pawstack` v2 architecture** (synthesizing cross-project audits across 7,773+ sessions on Capy.ai, Antigravity, Hermes, Claude Code, Qoder, and ZCode, plus `pstack` v0.15.51 and `gstack` v1.110.1.0):
  - **Canonical core (`core/`):** 6 tightened always-on contracts (adding `security-and-secrets.md`), 12-item `worker.md` using 17 harness-neutral `{{TOKEN}}` placeholders, collision-free `E1`–`E26` + `D2` enforcer registry (`rules-table.md`), and `models.example.md`. Fixed reversed enforcement ladder (`prose -> check/type -> test -> architecture`) in `CONTRIBUTING.md` and `core/rules-table.md`; replaced hardcoded commit identity with configurable `PAWSTACK_COMMIT_IDENTITY` / `.pawstack/identity`.
  - **37 canonical skills in 8 packs (`packs.json`, `skills/`):** 12 default Core Pack skills (`pickup`, `hand-off`, `commit`, `review`, `merge-train`, `ship-deploy`, `look-change`, `unattended-run`, `fanout-and-swarm`, `ops-change`, `cleanup`, `safety-guard`), 16 general opt-in skills across `design-and-plan`, `verify-and-qa`, `ops-and-platform`, and `meta-and-specialized`, plus 9 domain/harness opt-in skills across `game-and-media` (`media-qa`, `game-headless-qa`), `mobile-and-store` (`store-console-ops`, `local-first-mobile-security`, `content-cold-start`), and Hermes-scoped `hermes-ops` (`gateway-lifecycle-safety`, `provider-route-failover`, `review-automation`, `memory-migration`).
  - **Zero-dependency Python 3.10+ hook engine (`hooks/`):** Pure `hooks/core/` (tokenized shell/PS parser, `/careful` + `/freeze`, git/shell/privacy/stop/post-edit/session/agent/rule/harness guards), portable `hooks/git/`, thin per-harness `hooks/shims/` (Capy/ZCode `cli_gate.py`, Antigravity, Claude Code, Qoder, Hermes native plugin), and regression test suite (`hooks/tests/test_hooks.py`).
  - **Multi-harness compiler, installer, and audit tools (`adapters/`, `scripts/`, `templates/`):** `build.py` (with host-scoped pack filtering and official Antigravity named-key `hooks.json`), `install.py` (SHA-256 ledger, marker-bounded merges, Antigravity `~/.gemini/config/` root & user-hook-preserving `hooks.json` merge, Windows atomic copy-swap), `check_budgets.py`, `gate_diff.py` (`RH-1..RH-16`, `PL-2`), `worktree_audit.py`, `decision_log.py`, and reusable templates (`handoff.md`, `run-receipt.json`, `deletion-manifest.md`, `rules-manifest.json`).
  - **Attribution (`THIRD_PARTY.md`):** Preserved verbatim MIT notices and adapted-pieces tables for both `pstack` (Lauren Tan) and `gstack` (Garry Tan).

## 2026-12-09 — initial import

- Five contracts (evidence or label, done means the user's path, looks and sound, ask ladder, the brief), worker sheet, seven playbooks as skills, rules table (E1–E10).
- pstack (MIT) notice and adapted-pieces table in THIRD_PARTY.md.
