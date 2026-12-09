---
name: merge-train
description: "Load when several PRs or threads touch one repo at once, or before landing a set of PRs."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Merge train
1. Before fan-out, name files several threads will touch; give each one owner. Probe forge auth once: a 401 is a stop and a report, never a borrowed token.
2. Order per PR: conflicts, then review threads, then CI. Read them at the head: unresolved threads by API, every check including non-required ones, mergeability neither unknown nor behind. A conflict is reported (which branch needs the rebase), not forced.
3. Land lowest first, only what is green and verified at its current head. After merging base in, run the full suite on the merge commit.
4. Rebase only when both sides touched a file or the check set changed. Never merge base in just to refresh checks.
5. Guard scripts (privacy, size) run as their own step and their output is read before the merge. Merge by full SHA. Read each merge back (state, base). A queued or auto-merge is not a merge.
6. Merging needs the person's explicit word for that PR. Watching never authorises it.

**Reply:** each PR, its verdict and who gave it, what landed and how you read it.
