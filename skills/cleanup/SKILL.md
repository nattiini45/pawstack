---
name: cleanup
description: "Load before reporting done on device work, before ending a session that started background jobs or servers, at the weekly check, or when disk runs low."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Cleanup
0. Stop what you started: background jobs, watchers of abandoned runs, test runners, dev servers, containers, emulators. List processes by parent; never stop the owner's. TaskStop does not end a job's children.
1. Record free space, then run the shared audit script (E9) on worktrees from `git worktree list`, never hand-typed paths.
2. The audit's bucket is advice. Cross-check against threads still running.
3. Clean, merged and unused: delete any junction or link inside it first (non-recursively), then `git worktree remove` and `git worktree prune`; read back that the main checkout's dependencies still load.
4. Uncommitted or unpushed work: land it, bundle it (`git bundle create`), or drop it on the owner's word. Never delete silently.
5. Offer tiers: rebuildable bulk (frames, caches, evidence) first, then archive-then-delete. Test each archive (open it, count files) before deleting originals; keepers get a one-line note.
6. Record free space again.

**Reply:** space before and after, what was removed, each item kept and why.
