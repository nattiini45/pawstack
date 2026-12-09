---
name: cleanup
description: "Load before reporting done on device work, at the weekly check, when disk runs low, or before deleting branches or caches."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Cleanup
1. Record free space, then run the shared audit script (E9) on worktrees from `git worktree list`, never hand-typed paths.
2. The audit's bucket is advice. Cross-check against threads still running and processes (dev servers, IDEs, engines) holding the paths.
3. Clean, merged and unused: remove (`git worktree remove`, then `git worktree prune`). A branch gets an archive tag before deletion; a remote branch goes only after a containment check and the owner's word.
4. Uncommitted or unpushed work: land or drop it explicitly, with a decision within a week. Never delete silently.
5. Generated bulk (frames, caches, evidence) goes; keepers go to the archive with a one-line note. Any bulk delete writes its manifest first and deletes only what is on it.
6. Machine caches (tool temp, browser and package caches) move to the data drive by setting, not by hand; the monthly check (E22) diffs against last month.
7. Record free space again.

**Reply:** space before and after, the manifest, each item kept and why.
