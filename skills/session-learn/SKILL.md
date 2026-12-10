---
name: session-learn
description: "Load after a long session, owner correction, or recurring failure to persist fixes without bloating rules."
---
# Session learn
1. Compare failed attempts against the fix that actually worked; separate root causes from one-off symptoms.
2. Route each fix to the strongest, leanest enforcer: architecture/hook/check first, test second, on-demand skill third, always-on rule last. Prefer deleting or tightening existing text over adding lines.
3. Check target rule-file byte budgets before editing (e.g. 24 KB per-file cap in Antigravity); move verbose runbooks into on-demand skills instead of overflowing always-on rules.
4. Show the owner exact diffs, the failure each prevents and its enforcement level before touching any rule, skill or hook; apply only what is approved.
5. Verify UTF-8 encoding, clean line endings and any affected hook or doc-fact tests after applying.

**Reply:** failures distilled, enforcer level per item, rule byte-budget check, files changed or awaiting approval.
