---
name: cleanup
description: "Load before reporting done on device work, at the weekly check, or when disk runs low."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Cleanup
1. Record free space, then run the shared audit script (E9) on worktrees from `git worktree list`, never hand-typed paths.
2. The audit's bucket is advice. Cross-check against threads still running.
3. Clean, merged and unused: remove (`git worktree remove`, then `git worktree prune`).
4. Uncommitted or unpushed work: land or drop it explicitly, with a decision within a week. Never delete silently.
5. Generated bulk (frames, caches, evidence, stale agent scratch/work folders) goes; keepers go to the archive with a one-line note. Flag always-on rule files nearing harness truncation caps so runbooks move to skills.
6. Record free space again.

**Reply:** space before and after, what was removed, each item kept and why.
