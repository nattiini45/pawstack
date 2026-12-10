---
name: review-automation
description: Load before changing or running automated PR review. Admission rules, head-bound attempts, runner health, verdict taxonomy, capacity caps.
pack: hermes-ops
---
# Review automation
1. Evaluate the effective ordered allow and deny rules before accepting a PR. A repo on an allowlist is not admitted while an older deny rule still wins.
2. Bind every attempt to forge, repo, PR, exact head, model, runner and attempt id. Set the forge check pending before debounce; log the route that actually ran, not the intended one.
3. Each attempt needs a dispatch record, runner or session id, heartbeat and a model-specific deadline. A pending check with no dispatch is a dead runner, not quiet progress.
4. Retry only after the previous attempt is terminal and its stop is confirmed. Count active sessions, processes and free memory, not reviewer names. Cap retries and total attempts per head; at the cap, stop and report.
5. Compare the current forge head before dispatch and before posting. Mark old work `superseded`, never failed, and stop it through the runtime's own stop operation.
6. Keep these states apart: `rate_limited`, `vendor_refused`, `runner_failed`, `superseded`, `verdict`. A refusal, parse failure or tool denial is never a code verdict.
7. Review the forge's three-dot base-to-head scope and fail closed if base, head or merge-base is unknown. Findings on untouched base code are separate and non-blocking.
8. First review lists all findings. A re-review carries prior state, posts new blocking findings, summarises new non-blocking notes, and stays quiet when nothing material changed.
9. Keep production and staging limits separate. One CI run per project at a time on a shared runner; no production load tests; stale timeouts sit above measured successful durations.
10. Read back the effective model, host, head, check and verdict. A green check on an old head is not acceptance.

**Reply:** admission decision, attempt, head and runner, heartbeat and deadline, capacity, stop and retry state, verdict scope and evidence.
