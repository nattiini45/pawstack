---
name: decision-lock
description: "Load before a large build, redesign, or ambiguous feature where scope or taste is not locked yet."
---
# Decision lock
1. Read existing code, configs and docs first; settle every question a read can answer.
2. List only genuine owner calls (product direction, taste, scope, irreversible tradeoffs).
3. Walk the owner through them one decision per question with your pick first, options, evidence and risk; resolve dependencies before moving on and do not defer open items into code.
4. Write the locked decisions verbatim into the repo (`DECISIONS.md` or the brief) and reconcile stale contradictions in existing docs before coding.
5. If handing off to a fresh implementation session, commit a clean branch handoff naming the decision file and the first failing check.

**Reply:** decisions locked (count and file), stale docs reconciled, starting check.
