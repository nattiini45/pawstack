# Rules table

A rule with nothing behind it that is broken twice moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths/secrets in repos | E2: `hooks/pre-commit-guard.mjs` + `hooks/pre-push-gate.mjs` + required CI check on author, committer, term list, branch names, titles | check | owner surname in a public repo PR |
| One model table | E3: one MODELS.md as the single source, no ids in Captain files, weekly grep | single source + check | model ids copied into a Captain file |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + unmocked real-defaults slice + `skills/visual-audit` + live check by a non-author thread | skill + process | a shipped bug tests did not catch |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, `hooks/pre-commit-guard.mjs` (blocks untracked agent/scratch/log paths and oversized files), one-week deadline on kept worktrees, size limits before commit/upload | script + check | 533 MB of generated output in a worktree |
| Server failures are seen | E10: daily failed-unit digest | automation | 17 nights no backup |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen (in force) | prose (judgment) | — |
| Evidence or label; ask ladder; brief | contracts.md + worker.md | prose (judgment) | — |
| Explicit UTF-8 file I/O in Python | E11: `hooks/pre-commit-guard.mjs` (flags staged Python `open`/`read_text`/`write_text` without `encoding=`) | check | Windows cp1252 crash masked by `-X utf8` test runner |
| No direct default-branch push, force-push, or wrong remote | E12: `hooks/pre-push-gate.mjs` (branch, force-push, and allowed-remote guard) | check | dual-remote and default-branch push hazards |
| Safe shell & staging discipline (stage by name; host shell syntax; no secret echo) | E13: `hooks/pre-tool-shell-guard.mjs` (PreToolUse check) | check | PowerShell 5.1 syntax errors across 27+ sessions; broad `git add` |
| Triage every PR review finding & resolve all threads | E14: `skills/merge-train` + branch protection (unresolved threads block merge) | setting + skill | PR blocked on merge with untriaged non-blocking review findings |
| Inspect real medium at real fidelity (lossless audio, video + seams, desktop + mobile) | E15: `contracts/looks-and-sound.md` + `skills/media-qa` + `skills/visual-audit` | skill + process | 64 kbps audio audition and stills-only video review missed static and abrupt cuts |
| Stop on hard browser blocks & hand off cleanly | E16: `skills/browser-handoff` + `skills/store-console-ops` | skill | repeated retries on blocked uploads, interrupted blob downloads, and remote logins |
