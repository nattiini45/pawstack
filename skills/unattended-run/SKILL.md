---
name: unattended-run
description: "Load when a run will continue without the owner watching: overnight, multi-hour, loops, or several agents."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Unattended run
1. Write the finish condition as a check that can fail, before the first step.
2. State permissions, the budget (turns, rounds, usage) and the escape hatch: what stops the run, who it tells.
3. Preflight: every agent role and model you will use resolves; dispatch each once. A role that fails is reported, never silently done by you.
4. Review budget: one builder and a final review by default. Per-task gates only when the owner asks. Spend judgement once; keep machine proof per unit.
5. Wakes come from events (PR checks, subscriptions, background operations); a timer is only the fallback.
6. Each step: smallest change the evidence justifies, check against the finish condition, keep or revert. Tag each round.
7. Keep a decision log and a handoff file at each gate, each entry with its evidence pointer, so a resume reads one file.
8. Budget spent: record what is missing in a deficit list and move on; stop only for what is irreversible or public. Upstream or model errors: retry with backoff, then hand off.
9. Stop when the condition is met or at a real dead end. Never relax the condition to finish.
10. Morning catch-up: what landed, what was reverted, the deficit list, every call waiting on the owner.

**Reply:** finish condition, its final state, the catch-up.
