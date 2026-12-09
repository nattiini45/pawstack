---
name: merge-train
description: "Load when several PRs or threads touch one repo at once, before landing a set of PRs, when babysitting a PR to merge-ready, or when consolidating local branches."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Merge train
1. Before fan-out, name files several threads will touch; give each one owner. Readers may run in parallel; writers to one tree run one at a time. Never edit a worktree a running worker owns.
2. Read the base before work: which branch, and does local main equal origin/main. On a fork, PRs target the fork.
3. Order per PR: conflicts, then review threads (bot comments included: fix every validated one, not only blockers), then CI. A conflict is reported (which branch needs the rebase), not forced. Fixes go on the PR's own branch.
4. Before every push, run the CI commands locally with CI's flags (format check, typecheck, lint).
5. Land lowest first, only what is green and verified at its current head.
6. Rebase only when both sides touched a file or the check set changed. Never merge base in just to refresh checks.
7. Read each merge back (state, base). A queued or auto-merge is not a merge.
8. Merging needs the person's explicit word for that PR. Watching never authorises it.
9. Consolidating branches: a squash-merged branch looks unmerged; compare trees or patch ids, not ancestry. Prune merged local branches only after the owner confirms the list.

**Reply:** each PR, its verdict and who gave it, what landed and how you read it, branches pruned and kept.
