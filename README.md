# pawstack

Working rules for AI coding agents that work for one owner through a lead agent (a "Captain") and its crew. Short on purpose: five contracts, one worker sheet, thirteen playbooks, zero-dependency enforcement hooks, and a table saying what enforces each rule.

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
| Privacy/secret leaks, stray scratch files, wrong-remote pushes, and shell/encoding footguns | [hooks/](hooks/README.md) |
| Web/PWA responsive scaling regressions and remote headless checks | [skills/visual-audit/SKILL.md](skills/visual-audit/SKILL.md) |
| Hard-blocked browser uploads, downloads, and remote logins | [skills/browser-handoff/SKILL.md](skills/browser-handoff/SKILL.md) |
| Lossy audio auditions, stills-only video QA, and encoding defects | [skills/media-qa/SKILL.md](skills/media-qa/SKILL.md) |
| Store console timeouts, VAT math, and declaration mix-ups | [skills/store-console-ops/SKILL.md](skills/store-console-ops/SKILL.md) |
| Repeated prose failures never upgraded into stronger checks | [skills/retro-learn/SKILL.md](skills/retro-learn/SKILL.md) |

## Layout

- `contracts/` — one file per contract. Load all five into the agent's always-on instructions.
- `worker.md` — the one-page sheet every worker agent reads before anything else.
- `skills/<name>/SKILL.md` — thirteen playbooks (cleanup, look-change, merge-train, ops-change, pickup, ship-deploy, unattended-run, visual-audit, browser-handoff, media-qa, store-console-ops, windows-runner, retro-learn), loaded only when the work matches. Standard skill format (YAML `name` + `description` frontmatter), so any harness that reads a skills folder can use them.
- `hooks/` — zero-dependency Node.js (>= 20) Git and `PreToolUse` guards (`pre-commit-guard.mjs`, `pre-push-gate.mjs`, `pre-tool-shell-guard.mjs`, `test-hooks.mjs`).
- `rules-table.md` — each rule, what enforces it (E1–E16), and its last breach.
- `THIRD_PARTY.md` — pstack's MIT notice and which pieces were adapted.

## Adopting it

**Capy.** Paste `contracts/*.md` into the org (or Captain) `AGENTS.md`, copy `skills/*` into the drive's `skills/` folder, and put `worker.md` in the drive with a line in `AGENTS.md`: "Every crew thread and subagent reads worker.md first." Tool names in the text such as `message_agent` and `request_decision` are the Capy binding.

**Claude Code.** Put the contracts in `CLAUDE.md` (or `@import` them), copy `skills/*` to `.claude/skills/` (project) or `~/.claude/skills/` (user), reference `worker.md` from `CLAUDE.md` for subagents, and wire `hooks/` into Git and `PreToolUse` (`Bash`) hooks.

**Antigravity.** Load `contracts/*.md` into global rules (`GEMINI.md`), copy `skills/*` into `~/.gemini/config/skills/`, reference `worker.md` for subagents, wire `hooks/` into Git hooks and shell tool guards, and load `skills/windows-runner` on Windows hosts.

**Hermes / other harnesses.** Load the contracts as system instructions, point the skills loader at `skills/`, and give spawned agents `worker.md` as the first line of their brief. Map "Captain" to whatever lead agent your setup has.

## Proposing a change

Branch, edit, open a PR. Every rule change names the failure it prevents and what enforces it; see [CONTRIBUTING.md](CONTRIBUTING.md). After a change merges, the maintainers sync the installed copies from this repo; the repo is the source.

## Licence

MIT, see [LICENSE](LICENSE). Adapted pstack parts: [THIRD_PARTY.md](THIRD_PARTY.md).
