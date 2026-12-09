---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, or loops."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step.
2. State permissions and the escape hatch: what stops the run, who it tells.
3. Wakes come from real registered events (PR checks, subscriptions, background task notifications, scheduled timers) — never promise a follow-up check in prose without registering the mechanism.
4. Each step: smallest change the evidence justifies, re-run the finish check on the fresh output (never reuse a pre-rebuild verdict), keep or revert.
5. Keep a decision log, each entry with its evidence pointer.
6. Stop when the condition is met or at a real dead end. Never relax the condition to finish.
7. Morning catch-up: what landed, what was reverted, every call waiting on the owner.

**Reply:** finish condition, its final state, the catch-up.
