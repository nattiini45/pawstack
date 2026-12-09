---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, loops, or scored rounds."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step. Scored loops also fix a round cap and a plateau rule; totals are computed by script.
2. State permissions, the escape hatch (what stops the run, who it tells), the ETA, and the spend: agents, quota, paid calls (`paid-spend`).
3. Wakes come from events (PR checks, subscriptions, background operations); a timer is only the fallback. Every long job has a per-step timeout and a stall watchdog on a progress file. A resume past the session uses a scheduler that survives a restart; list it back with its next fire time. Subagents cannot receive watches: they poll.
4. Each step: smallest change the evidence justifies, check against the finish condition, keep or revert. One heavy job per machine when timing matters.
5. Keep a decision log, each entry with its evidence pointer.
6. Stop when the condition is met or at a real dead end. Never relax the condition to finish, nor any cap, budget, timeout, retry or round cap behind it.
7. A milestone line for the owner at each block end and at least daily: what the user will see, time left. Morning catch-up: what landed, what was reverted, every call waiting on the owner.

**Reply:** finish condition, its final state, spend against cap, the catch-up.
