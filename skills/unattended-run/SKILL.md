---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, or loops."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step.
2. Pre-approve every tool the run needs and probe one agent with exactly those commands before fan-out (a prompt with no one present kills the run). State the escape hatch: what stops the run, who it tells.
3. Wakes come from events (PR checks, subscriptions, background operations); a timer is only the fallback.
3a. If a usage limit can stop the run: commit after every step, keep a ledger on disk (done, next, run ids), and set one resume after the reset that reads the ledger first, does nothing while a run is live, and deletes itself at the finish condition.
4. Each step: smallest change the evidence justifies, check against the finish condition, keep or revert.
5. Keep a decision log, each entry with its evidence pointer.
6. Stop when the condition is met or at a real dead end. Never relax the condition to finish.
7. Catch-up at each phase end: what landed, what the owner will see, spend (agents, tokens, hours) and what you dropped to save it, what was reverted, every call waiting on the owner.

**Reply:** finish condition, its final state, the catch-up.
