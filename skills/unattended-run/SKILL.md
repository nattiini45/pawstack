---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, or loops."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step.
2. State permissions and the escape hatch: what stops the run, who it tells. Probe the tools and policy in the actual unattended mode; a tool allowed in chat may be blocked in cron, single-query or oneshot. Never route around a block.
3. Wakes come from real registered events (PR checks, subscriptions, background task notifications, scheduled timers) — never promise a follow-up check in prose without registering the mechanism.
4. Each step: smallest change the evidence justifies, re-run the finish check on the fresh output (never reuse a pre-rebuild verdict), keep or revert.
5. Keep a decision log, each entry with its evidence pointer. Record the model and provider actually used; never silently substitute after a quota or credential failure.
6. Stop when the condition is met or at a real dead end. Never relax the condition to finish. A rejected credential is a fact to report once, not a failure to retry.
7. Morning catch-up: what landed, what was reverted, every call waiting on the owner.
8. A scheduled run is complete only when it emits the required silent/report token and the delivery record proves the intended outcome. Tool activity without final output is not completion; failures enter retry or dead-letter, never a silent terminal state.
9. Every notification has an audience policy, resolved destination, dedupe key, decision/alert/FYI class, delivery outcome and closure condition. Notify on state change, not every poll; verify action handlers before offering buttons.
10. Watchers read state atomically, isolate test cursors from live state, and account for scheduler phase. A one-minute timer that starts late is not a one-minute polling window; alert-only is not purchase automation.
11. Before scheduling, enumerate the process/config actions the job may need. If a foreseeable repair is outside authority, route one actionable item and stop. Use idempotent repair order, bounded retries and a circuit breaker; never let a watchdog restart through an update/maintenance marker.

**Reply:** finish condition, its final state, the catch-up, actual model/provider, tool-policy blocks, delivery/closure evidence, retry/dead-letter state.
