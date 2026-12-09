---
name: merge-train
description: "Load when several PRs or threads touch one repo at once, or before landing a set of PRs."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Merge train
1. Before fan-out, list what each PR will touch, shared sequences included (migration ids, lockfile, changelog, generated notices). Overlaps go in one PR or a linear stack; changelog and shared tables in a final PR. Each checkout, installed dependencies and device has one writer. Build at most one PR ahead of the merged head.
2. Order per PR: conflicts, then review threads (skill review-round), then CI. Act only on events for PRs you opened or were handed. A conflict is reported (which branch needs the rebase), not forced.
3. Land lowest first, only what is green and verified at its current head; pin the merge to it (`--match-head-commit`). In a stack, retarget the next PR to the default branch once its base lands.
4. Rebase only when both sides touched a file or the check set changed. Never merge base in just to refresh checks.
5. Read each merge back (state, base). A queued or auto-merge is not a merge, and arming one needs the same word as merging; a watcher wakes you when it lands. Read a PR's state before every push: a merged PR takes no more commits. After a squash merge, check what landed by diff, fast-forward local default, delete the branch.
6. Merging needs the person's explicit word for that PR, or a standing merge rule they wrote (name it and each gate's read). Every PR update ends with "ready" or "not ready". Watching never authorises it.

**Reply:** each PR, its verdict and who gave it, what landed and how you read it.
