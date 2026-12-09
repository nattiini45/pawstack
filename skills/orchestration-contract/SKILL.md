---
name: orchestration-contract
description: "Load before fan-out, multi-agent runs, research-only workflows or any run that must resume after interruption."
---

# Orchestration contract

1. Route by required capability, knowledge and tool permission, never by output file extension. A Markdown finding can require a researcher; a JSON artifact can require an engineer.
2. Propagate mode, permissions, dependencies, model/provider and acceptance criteria into every child brief. A top-level `research_only` flag that never reaches the child is not implemented.
3. Record desired state, controller state and observed runtime state separately. A registry row is not a running worker; a configured reviewer is not a healthy reviewer.
4. Give each claim a lease and heartbeat. A run is complete only when every required artifact exists and every required reviewer is healthy.
5. Write a checkpoint before the turn budget expires: exact revision, completed/failed/skipped work, evidence pointers, resume point and next wake.
6. Count failed and skipped work as not done. Do not turn a partial run into a success by relaxing the finish condition.
7. Keep a run receipt: expected postcondition, actual read-back, artifact hash, probe source, fallback parity and per-task terminal state.

**Prevents:** research routed to coders, lost mode flags, ghost workers, false consensus and partial runs reported complete.

**Reply:** route rationale, propagated contract, desired/controller/runtime state, artifact and reviewer health, checkpoint/resume point.
