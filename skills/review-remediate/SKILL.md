---
name: review-remediate
description: "Load when the owner asks to review changes and fix the findings, or to implement fixes for review findings."
---
# Review and remediate
1. Review: each finding carries severity, the file and line, and what was read. Observation and suspected cause are kept apart.
2. Re-derive each finding against the code before planning a fix ("truth-grounded"). Drop the ones that do not hold, with the read that disproves them.
3. Plan in a file. "All findings" includes low and polish; the owner excludes by number. The plan file is not edited while implementing.
4. Per fix: a test or check that fails on the old code, then the fix. A fix for N named sites lands on all N; list them.
5. A bug fixed before gets a pinned regression test and a line in the agent docs.
6. Re-review the remediation diff only, then commit per `worker.md` item 6.

**Reply:** findings kept and dropped (with reads), each fix with its failing-then-passing check, commit read back.
