---
name: cleanup
description: "Load before reporting done on device work, at the weekly check, or when disk runs low."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Cleanup
1. Record free space, then run the shared audit script (E9) on worktrees from `git worktree list`, never hand-typed paths.
2. The audit's bucket is advice. Cross-check against threads still running, live sessions and processes whose identity you have read.
3. Clean, merged and unused: remove (`git worktree remove`, then `git worktree prune`).
4. Uncommitted or unpushed work: land or drop it explicitly, with a decision within a week. Never delete silently. Worktree creation records an owner/task lease; removal requires clean status, unchanged HEAD, no active lease and verified recovery evidence. Unknown process evidence fails closed; never delete branches automatically.
5. Generated bulk (frames, caches, evidence) goes; keepers go to the archive with a one-line note.
6. Never kill by raw PID or process tree to "clean up". Identify command line, parent, job and live sessions; use the approved stop path. Shut down every emulator after use.
7. Retirement is incomplete while an autostart, timer, route, alert, server-side registration or scheduler can recreate the thing. Inventory and read each back.
8. Record free space again.

**Reply:** space before and after, what was removed, each item kept and why, processes/devices left running and why.
