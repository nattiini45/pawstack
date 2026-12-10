# Rules table

A rule with nothing behind it that is broken twice moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths in repos | E2: pre-push hook in Setup + required CI check on author, committer, term list, branch names, titles | check | owner surname in a public repo PR |
| One model table | E3: one MODELS.md as the single source, no ids in Captain files, weekly grep | single source + check | model ids copied into a Captain file |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + live check by a non-author thread (on user's device/form factor) | skill + process | shipped bug tests missed; mobile UI checked on tablet emulator only |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, one-week deadline on kept worktrees, size limits before commit/upload | script + check | 533 MB of generated output in a worktree; 18–20 GB/day unpruned agent work folder |
| Server failures are seen | E10: daily failed-unit digest | automation | 17 nights no backup |
| Stage files by name; no unapproved force-push to main | E11: PreToolUse hook ([hooks/guard-git.py](hooks/guard-git.py)) | check (hook) | 7 `git add -A` runs across repos |
| No timed wait promise without a real timer | E12: Stop hook ([hooks/check-wait-promise.py](hooks/check-wait-promise.py)) | check (hook) | owner waited 1 h after a promised 25 s timer was never scheduled |
| Windows PowerShell 5.1 & inline-script hygiene | E13: PreToolUse hook ([hooks/guard-shell.py](hooks/guard-shell.py)) | check (hook) | 13 PowerShell `&&`/`||` failures and 36 inline `python -c` quoting errors |
| Hooks never block on stdin; bounded runtime | E14: hook test suite ([hooks/test_hooks.py](hooks/test_hooks.py)) | test | unbounded stdin read hung a `SessionStart` hook in an open-pipe shell |
| Always-on rule files stay under harness byte cap | E15: SessionStart hook ([hooks/check-rule-budget.py](hooks/check-rule-budget.py)) | check (hook) | 39 KB `AGENTS.md` silently truncated past 24 KB cap |
| Canary + checkpoint before fan-out; no bg approval prompts | E16: [skills/fanout-and-swarm/SKILL.md](skills/fanout-and-swarm/SKILL.md) + coordinator-run script pattern | skill + process | 15 parallel workers deadlocked on step 1; 5 background worker prompts timed out at 60 s |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen + best-so-far visual ratchet ([skills/look-change/SKILL.md](skills/look-change/SKILL.md)) | skill + judgment | visual regressions stacked across 20 in-place iterations |
| Evidence or label; ask ladder; brief | contracts.md + worker.md + [skills/decision-lock/SKILL.md](skills/decision-lock/SKILL.md) | skill + judgment | — |
