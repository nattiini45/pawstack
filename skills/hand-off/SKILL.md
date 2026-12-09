---
name: hand-off
description: "Load before stopping work someone will resume: a planned pause, a usage limit, a move to another machine, or work picked up from another agent. The ending side of `pickup`."
---
# Hand-off
1. Write the resume file in the repo's work folder: the resume point, branches and PRs in flight with their state read back, running jobs, open asks to the owner.
2. Append the owner's rulings from this stretch to the decision file, verbatim and dated, including "never again" items.
3. Stop background jobs or let them reach a safe state. Commit and push in-flight branches; no PR unless asked.
4. Make helper scripts portable: no session-only paths; settings through env vars.
5. Timed resume: a scheduler that survives a restart, listed back with its next fire time.
6. Work picked up from another agent: the hand-back goes where that agent's owner reads it, not only into the repo. Include approvals with the owner's words and what was spent.

**Reply:** resume file path, what is running, what is pushed, the schedule read back.
