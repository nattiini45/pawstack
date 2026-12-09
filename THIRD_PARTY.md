# Third-party notices

Parts of this repository (worker.md, contracts/, rules-table.md, skills/) adapt pieces of **pstack**, github.com/cursor/plugins, folder `pstack`, commit faa9c56d0f8034ef75948c7f0dc411ff2d950251, licensed MIT. Each adapted file carries a pointer to this notice. pstack's licence, word for word:

```
MIT License

Copyright (c) 2026 Lauren Tan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Pieces used

| File | pstack piece | Source file |
|---|---|---|
| worker.md | "holds for every task", "kickoff overrides only when it says so", "bar is the whole bar", "no bar stated: no worse than base", "make any choice you can undo… stop only for…", first-line pointer for started agents | skills/poteto-mode/worker.md |
| contracts/, rules-table.md | enforcement levels (architecture, types/check, test, docs last), rule table pairing rule with enforcer, "broken twice moves up" | skills/correct/SKILL.md |
| contracts/ (Done) | only a verdict from an agent that did not write the code counts; green CI is not a verdict | skills/poteto-mode/playbooks/shipping.md step 1 |
| skills/look-change | baseline before change; no baseline, no claim | skills/poteto-mode/playbooks/visual-parity.md steps 1–2 |
| skills/ship-deploy | read the result back, a reported success is not a read | skills/poteto-mode/playbooks/shipping.md step 4 |
| skills/merge-train | order conflicts → threads → CI; report conflicts, don't force; land bottom-up only verified; read merge back, auto-merge is not a merge; watching never authorises merging | playbooks/babysit.md, playbooks/shipping.md steps 2 and 4 |
| skills/unattended-run | finish condition as a checkable predicate first; event wakes, timer fallback; smallest change, keep or revert; never relax the predicate | playbooks/autonomous-run.md steps 1–3, 6 |
| skills/pickup | rebuild state, diff done vs pending, name the resume point, verify inherited claims on the real artifact | playbooks/session-pickup.md steps 2–5 |
| skills/cleanup | audit from `git worktree list`, bucket is advice, cross-check in-use, remove then prune, free space before/after | playbooks/worktree-cleanup.md steps 1–5 |
| skills/*/SKILL.md format | step list plus a **Reply:** line | all pstack playbooks |

Not taken: Cursor-only tools (`/loop`, AskQuestion, Origin, watch-pr, cloud agents), the tdd and teach skills, the principle-* skills (D9), PR body format.

Licence note: pstack's MIT notice names its author. MIT requires the notice with copies, so it is kept verbatim above and referenced, not repeated, in each file.
