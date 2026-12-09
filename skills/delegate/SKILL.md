---
name: delegate
description: "Load before handing work to another agent, subagent or chat session, and when its result comes back."
---
# Delegate
1. Pick the role from the roster the host actually has (list it). Name its model from the model table and read it back.
2. Brief per `contracts/the-brief.md`; first line points at `worker.md`. Include the report contract and the turn budget.
3. Subscribe to its callback on every send. Never end your turn without one.
4. While it runs, leave its worktree and files alone.
5. On callback: match session and turn, then check git state and the artifacts. "Completed" with uncommitted files is not done; a turn-limit "failure" may have finished.
6. A cut-off reply: ask for the missing tail only, or read the report file.
7. A role that failed to start is reported to the owner. Never do its work yourself silently.

**Reply:** who got what, the callback state, each result read against its artifact.
