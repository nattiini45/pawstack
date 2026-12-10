---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, or loops."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step.
2. State permissions and the escape hatch: what stops the run, who it tells.
3. Wakes come from events (PR checks, subscriptions, background operations); a timer is only the fallback, and never promise a timed re-check without scheduling it in the same turn.
4. Before a parallel fan-out, run a 1-item canary and checkpoint completed items to disk so retries or quota resets skip done work.
5. Each step: smallest change the evidence justifies, check against the finish condition, keep or revert.
6. Keep a decision log, each entry with its evidence pointer.
7. Stop when the condition is met, on quota exhaustion (schedule past reset or write a clean resume handoff), or at a real dead end. Never relax the condition to finish.
8. Morning catch-up: what landed, what was reverted, every call waiting on the owner.

**Reply:** finish condition, its final state, the catch-up.
