---
name: merge-train
description: "Load before landing any PR, or when several PRs or threads touch one repo at once."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Merge train
1. Before fan-out, name files several threads will touch; give each one owner.
2. Order per PR: conflicts, then review threads, then CI. Triage every review finding — blocking and non-blocking; patch clear low-risk wins before merge, then reply with a summary and resolve every thread (even with zero blocking findings). A conflict is reported (which branch needs the rebase), not forced.
3. Land lowest first, only what is green and verified at its current head.
4. Rebase only when both sides touched a file or the check set changed. Never merge base in just to refresh checks.
5. Read each merge back (state, base). A queued or auto-merge is not a merge.
6. Merging needs the person's explicit word for that PR. Watching never authorises it.

**Reply:** each PR, its verdict and who gave it, what landed and how you read it.
