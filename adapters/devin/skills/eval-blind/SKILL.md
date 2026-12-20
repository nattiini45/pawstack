---
name: eval-blind
description: Use to test whether a rule or skill change helps. Blinded A/B on frozen tasks, a judge who cannot see the arm, delete what shows no gain.
triggers:
  - user
---
<!-- AUTO-GENERATED from skills/eval-blind/SKILL.md — do not edit directly -->
<!-- Adapted in part from pstack (MIT). Licence notice: THIRD_PARTY.md at the repo root. -->
# Eval blind
1. State the claim as a falsifiable prediction: which tasks get better, by what metric, against which baseline (no rule, the old rule, a plain prompt).
2. Fix the task set before running: real tasks from past sessions, including some the change should not affect. Freeze inputs, model, effort and tools.
3. Run the arms in fresh contexts with labels hidden: A is the baseline, B is the change. An ablation removes one rule or paragraph at a time to find dead prose.
4. A judge that wrote neither arm scores against a rubric written before the runs, blind to the arm. Prefer mechanical checks (tests pass, file exists, command output) over judgment.
5. Repeat enough runs to clear noise and report the spread, not one run. Count the cost too (tokens, time).
6. Keep the change only if it wins past noise at acceptable cost. A null result deletes the text: always-on bytes are paid on every turn.
7. Log each run with pawstack `scripts/decision_log.py`.

**Reply:** claim, task set, arms, scores with spread, cost delta, verdict (keep, revise or delete).
