---
name: merge-train
description: "Load when several PRs or threads touch one repo at once, or before landing a set of PRs."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Merge train
1. Before fan-out, name files several threads will touch; give each one owner. Check for an existing branch/PR before creating another chain for the same work. Local commits are cheap; push, open or update a PR only when the assigned work is complete and its local checks are green.
2. Order per PR: conflicts, then review threads, then CI. Triage every review finding — blocking and non-blocking; patch clear low-risk wins before merge, then reply with a summary and resolve every thread (even with zero blocking findings). A conflict is reported (which branch needs the rebase), not forced.
3. Land lowest first, only what is green and verified at its current head. Every required check must be `success`; pending, skipped or failure is not a pass. One CI run per project at a time on a shared runner.
4. Rebase only when both sides touched a file or the check set changed. Never merge base in just to refresh checks.
5. Read each merge back (state, base). A queued or auto-merge is not a merge.
6. Merging needs the person's explicit word for that PR, or an existing standing approval that covers it. Watching never authorises it. Do not re-ask for a later step of an approved merge.
7. Never run load/capacity tests on the production runner host. Cap review concurrency, admit work only with free memory, and set stale timeouts above measured successful durations.
8. Review the forge's three-dot base-vs-head scope; fail closed if base, head or merge-base is unknown. A stale-head review is superseded, never posted. Parse failure, tool denial, vendor refusal and runner failure are infrastructure states, not code verdicts. Re-review carries prior state, posts new blocking findings, summarizes new non-blocking notes and stays quiet when nothing material changed.

**Reply:** each PR, its verdict and who gave it, what landed and how you read it, CI/concurrency state, review scope/head, anything still waiting.
