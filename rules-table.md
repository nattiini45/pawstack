# Rules table

A rule with nothing behind it that is broken twice moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths in repos, PR text or repo settings | E2: git pre-commit + pre-push hooks installed machine-wide (`core.hooksPath`, also on servers and agent clones) + `public-text` hook on PR/issue/comment bodies + required CI check on author, committer, term list, branch names, titles | check | private-overlay facts in a public PR body; a private email in a commit |
| One model table, model and effort per role | E3: one MODELS.md as the single source (role → model, effort), no ids in Captain files, weekly grep; `subagent-model` hook denies a spawn with no model | single source + check | the owner restated the subagent model in 30+ sessions |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + live check by a non-author thread | skill + process | a shipped bug tests did not catch |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, one-week deadline on kept worktrees, size limits before commit/upload; `worktree-place` hook; Stop hook names leftover jobs and uncommitted edits | script + check | nine worktrees at a drive root; a wait loop alive for 87 h |
| Server and scheduled-CI failures are seen | E10: daily digest of failed units and failing or long-running scheduled workflows | automation | a scheduled AI workflow in 14 repos drained a paid balance for over a week |
| Fresh base | E11: SessionStart hook fetches and names behind, diverged or gone branches; `merged-pr` hook denies pushes to a merged PR | hook | work redone against a main that had moved before the session began |
| CI runs are spend | E12: `ci-spend` hook denies empty commits; `one-push-per-round` asks while checks run; skill review-round | hook + skill | an empty commit to wake a review bot reran every paid workflow |
| Merges go through the gates | E13: `merge-pin` (pin to verified head), `merge-go` (auto-merge asks), `no-bypass` (`--admin`, `--no-verify`, signing off, force-push), `no-push-default`; auto-mode classifier refuses merges without a word (setting; not an enforcer while the classifier is down) | hook + setting | `--admin` fallback baked into a merge script |
| Repos stay private | E14: `repo-private` hook | hook | — (restated in briefs) |
| Schema changes are migration files | E15: `db-change` hook denies connector migrations, asks on SQL writes and CLI pushes; skill db-change | hook + skill | migration drift "keeps showing up since weeks" |
| Bounded waits | E16: `bounded-wait` hook on background loops; Stop hook lists running jobs | hook | a log-grep wait loop alive for 87 h |
| Windows host | E17: `shell-mismatch`, `inline-script`, `windows-tmp` hooks; `PYTHONUTF8=1` setting; skill windows-host | hook + setting | the largest tool-error class (60+ sessions) |
| Local gate = CI gate | E18: `.pawstack/ci-local` run by the pre-push hook; lockfile Node major checked at pre-commit | check | a lockfile written on Node 24 failed CI's Node 20 `npm ci` |
| PR titles pass the repo's check | E19: `pr-title` hook | hook | four title-check failures in one week |
| Scheduled AI jobs have a cap | E20 (proposed, not built): workflow lint fails a `schedule:` job that uses an API-key secret without `timeout-minutes` and a spend-owner note | check | see E10 |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen (in force) | prose (judgment) | — |
| Evidence or label; ask ladder; brief | contracts.md + worker.md | prose (judgment) | — |
