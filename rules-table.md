# Rules table

A rule with nothing behind it that is broken twice moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text, and delete any check whose trigger no longer fires.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths in repos | E2: pre-push hook in Setup + required CI check on author, committer, term list, branch names, titles | check | owner surname in a public repo PR |
| One model table | E3: one MODELS.md as the single source, no ids in Captain files, weekly grep | single source + check | model ids copied into a Captain file |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + live check by a non-author thread | skill + process | a shipped bug tests did not catch |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, one-week deadline on kept worktrees, size limits before commit/upload | script + check | 533 MB of generated output in a worktree |
| Server failures are seen | E10: daily failed-unit digest | automation | 17 nights no backup |
| Every enforcer that blocks prints its rule and the fix | E11: `hooks/lib.js` `block()` is the only exit-2 path; `hooks/test.js` checks the message | test | 19 bare "exit code 2" blocks from an old review hook |
| Stage by name | E12: `hooks/stage-by-name.js` (proposed) | hook | blanket staging swept in other work; also commits that left out earlier work |
| PRs go to the owner's fork | E13: `hooks/fork-pr-target.js` (proposed) | hook | PRs opened upstream twice. The owner: "implement a rule to only pr against my fork" |
| Re-read after a failed edit | E14: `hooks/edit-reread.js` (proposed) | hook | ~80 edits retried with stale text |
| A question or a Retry is not a go | E15: `hooks/prompt-context.js` (proposed) | hook (context) | "Do not jump to actions: explain first" |
| Ask with the ask tool, not prose | E16: `hooks/stop-prose-question.js` (opt-in, owner decision) | hook | "you should ask for approval - not end your turn like that" |
| Subagents resolve their model | settings: pin `model: auto` or a table model; unattended-run preflight | setting + skill | ~70 "custom model not found" starts |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen (in force) | prose (judgment) | — |
| Evidence or label; ask ladder; brief | contracts.md + worker.md | prose (judgment) | — |
