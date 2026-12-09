# pawstack

Working rules for AI coding agents that work for one owner through a lead agent (a "Captain") and its crew. Short on purpose: five contracts, one worker sheet, fourteen playbooks, hooks that enforce what prose could not, and a table saying what enforces each rule.

## The failure classes it answers

| Failure | Answered by |
|---|---|
| Claims stated as fact with nothing read behind them ("it will appear once the cache expires") | [contracts/evidence-or-label.md](contracts/evidence-or-label.md) |
| "Done" on tests, emulators or dry runs while the real build is broken | [contracts/done-means-users-path.md](contracts/done-means-users-path.md) |
| Visual or audio changes shipped that the owner never saw | [contracts/looks-and-sound.md](contracts/looks-and-sound.md) |
| Too many questions, or acting on a remark as if it were a go | [contracts/ask-ladder.md](contracts/ask-ladder.md) |
| Briefs without a failing done check, scope or proof, so agents widen or drift | [contracts/the-brief.md](contracts/the-brief.md) |
| Agents skipping the basics (model, scratch, staging, report shape) | [worker.md](worker.md) |
| Rules that exist only as prose and keep being broken | [rules-table.md](rules-table.md), [hooks/](hooks/README.md) |
| Stale bases, review-bot loops, unbounded waits, wrong shell on Windows, private text in public places | [hooks/](hooks/README.md) and the skills they name |

## Layout

- `contracts/` — one file per contract. Load all five into the agent's always-on instructions.
- `worker.md` — the one-page sheet every worker agent reads before anything else.
- `skills/<name>/SKILL.md` — fourteen playbooks (bug-class, cleanup, db-change, device-pass, hand-off, heavy-run, look-change, merge-train, ops-change, pickup, review-round, ship-deploy, unattended-run, windows-host), loaded only when the work matches. Standard skill format (YAML `name` + `description` frontmatter), so any harness that reads a skills folder can use them.
- `rules-table.md` — each rule, what enforces it (E1–E20), and its last breach.
- `hooks/` — Claude Code hooks (`claude-code/`) and git hooks (`git/`) with tests. Node 18+, no dependencies.
- `proposals/` — the evidence behind proposed changes, one file per source.
- `THIRD_PARTY.md` — pstack's MIT notice and which pieces were adapted.

## Adopting it

**Capy.** Paste `contracts/*.md` into the org (or Captain) `AGENTS.md`, copy `skills/*` into the drive's `skills/` folder, and put `worker.md` in the drive with a line in `AGENTS.md`: "Every crew thread and subagent reads worker.md first." Tool names in the text such as `message_agent` and `request_decision` are the Capy binding.

**Claude Code.** Put the contracts in `CLAUDE.md` (or `@import` them), copy `skills/*` to `.claude/skills/` (project) or `~/.claude/skills/` (user), and reference `worker.md` from `CLAUDE.md` for subagents. For the hooks, follow [hooks/README.md](hooks/README.md): merge `hooks/claude-code/settings.example.json` into your settings and point `git config --global core.hooksPath` at `hooks/git`.

**Hermes / other harnesses.** Load the contracts as system instructions, point the skills loader at `skills/`, and give spawned agents `worker.md` as the first line of their brief. Map "Captain" to whatever lead agent your setup has.

## Proposing a change

Branch, edit, open a PR. Every rule change names the failure it prevents and what enforces it; see [CONTRIBUTING.md](CONTRIBUTING.md). After a change merges, the maintainers sync the installed copies from this repo; the repo is the source.

## Licence

MIT, see [LICENSE](LICENSE). Adapted pstack parts: [THIRD_PARTY.md](THIRD_PARTY.md).
