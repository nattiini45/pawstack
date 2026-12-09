# pawstack

Working rules for AI coding agents that work for one owner through a lead agent (a "Captain") and its crew. Short on purpose: seven contracts, one worker sheet, nineteen playbooks, five mechanical guards, and a table saying what enforces each rule.

## The failure classes it answers

| Failure | Answered by |
|---|---|
| Claims stated as fact with nothing read behind them ("it will appear once the cache expires") | [contracts/evidence-or-label.md](contracts/evidence-or-label.md) |
| "Done" on tests, emulators or dry runs while the real build is broken | [contracts/done-means-users-path.md](contracts/done-means-users-path.md) |
| Visual or audio changes shipped that the owner never saw | [contracts/looks-and-sound.md](contracts/looks-and-sound.md) |
| Too many questions, or acting on a remark as if it were a go | [contracts/ask-ladder.md](contracts/ask-ladder.md) |
| Briefs without a failing done check, scope or proof, so agents widen or drift | [contracts/the-brief.md](contracts/the-brief.md) |
| Agents skipping the basics (model, scratch, staging, report shape) | [worker.md](worker.md) |
| Rules that exist only as prose and keep being broken | [rules-table.md](rules-table.md) |
| Stale patches and identical no-progress tool loops | [hooks/](hooks/README.md) |
| Owner-rule drift, secret lifecycle gaps, false done claims and missing handoffs | [contracts/rule-integrity.md](contracts/rule-integrity.md), [contracts/secret-handling.md](contracts/secret-handling.md), [hooks/](hooks/README.md) |
| Wrong workspace/shell, silent provider swaps, unsafe gateway/process handling | [skills/workspace-preflight](skills/workspace-preflight/SKILL.md), [skills/provider-route-failover](skills/provider-route-failover/SKILL.md), [skills/gateway-lifecycle-safety](skills/gateway-lifecycle-safety/SKILL.md) |
| Android verification gaps, review-automation failures, partial memory migrations | [skills/android-device-verification](skills/android-device-verification/SKILL.md), [skills/review-automation](skills/review-automation/SKILL.md), [skills/memory-migration](skills/memory-migration/SKILL.md) |
| Orchestration state, headless game QA and hostile local inputs | [skills/orchestration-contract](skills/orchestration-contract/SKILL.md), [skills/game-headless-qa](skills/game-headless-qa/SKILL.md), [skills/local-first-mobile-security](skills/local-first-mobile-security/SKILL.md) |
| Cold-start content and skill sprawl | [skills/content-cold-start](skills/content-cold-start/SKILL.md), [skills/skill-authoring](skills/skill-authoring/SKILL.md) |

## Layout

- `contracts/` — one file per contract. Load all seven into the agent's always-on instructions.
- `worker.md` — the one-page sheet every worker agent reads before anything else.
- `skills/<name>/SKILL.md` — nineteen playbooks (cleanup, look-change, merge-train, ops-change, pickup, ship-deploy, unattended-run, workspace-preflight, provider-route-failover, gateway-lifecycle-safety, android-device-verification, review-automation, memory-migration, content-cold-start, skill-authoring, orchestration-contract, game-headless-qa, local-first-mobile-security, secret-handling), loaded only when the work matches. Standard skill format (YAML `name` + `description` frontmatter), so any harness that reads a skills folder can use them.
- `hooks/` — zero-dependency Node.js (>= 20) guards for stale/ambiguous patches, identical no-progress tool loops, protected rule files, run receipts and handoff consistency, with tests.
- `templates/` — run-receipt, handoff and protected-rule manifest starting points for the mechanical gates.
- `audits/hermes-session-audit.md` — coverage, evidence summary, and the new-vs-adjusted-vs-overlap ledger for this audit.
- `rules-table.md` — each rule, what enforces it (E1–E10, H1–H18), and its last breach.
- `THIRD_PARTY.md` — pstack's MIT notice and which pieces were adapted.

## Adopting it

**Capy.** Paste `contracts/*.md` into the org (or Captain) `AGENTS.md`, copy `skills/*` into the drive's `skills/` folder, and put `worker.md` in the drive with a line in `AGENTS.md`: "Every crew thread and subagent reads worker.md first." Tool names in the text such as `message_agent` and `request_decision` are the Capy binding.

**Claude Code.** Put the contracts in `CLAUDE.md` (or `@import` them), copy `skills/*` to `.claude/skills/` (project) or `~/.claude/skills/` (user), and reference `worker.md` from `CLAUDE.md` for subagents.

**Hermes / other harnesses.** Load the contracts as system instructions, point the skills loader at `skills/`, wire `hooks/` into the harness's `PreToolUse` hook where supported, and give spawned agents `worker.md` as the first line of their brief. Map "Captain" to whatever lead agent your setup has.

## Proposing a change

Branch, edit, open a PR. Every rule change names the failure it prevents and what enforces it; see [CONTRIBUTING.md](CONTRIBUTING.md). After a change merges, the maintainers sync the installed copies from this repo; the repo is the source.

## Licence

MIT, see [LICENSE](LICENSE). Adapted pstack parts: [THIRD_PARTY.md](THIRD_PARTY.md).
