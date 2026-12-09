---
name: review-automation
description: "Load before changing or operating PR review dispatch, admission, retries, verdicts, re-reviews or reviewer capacity."
---

# Review automation

1. Evaluate effective ordered allow/deny rules and route before accepting a PR. A repo in an allowlist is not admitted while an older deny rule still wins.
2. Bind every attempt to forge, repo, PR, exact head, model/provider, runner and attempt id. Set the forge check pending before debounce; log the effective route, not the intended one.
3. Require a dispatch record, runner/session id, heartbeat and model-specific deadline. A pending check with no dispatch is a dead runner, not quiet progress.
4. Retry only after the previous attempt is terminal and its stop is confirmed. Count active sessions/processes and free memory, not reviewer names.
5. Compare the current forge head before dispatch and before posting. Mark old work `superseded`, never failed; stop it through the runtime's own stop operation.
6. Classify `rate_limited`, `vendor_refused`, `runner_failed`, `superseded` and `verdict` separately. A refusal, parse failure or tool denial is not a code verdict.
7. Review the forge's three-dot base-vs-head scope. Fail closed if base, head or merge-base is unknown. Findings on untouched base code are separate and non-blocking; code the PR makes reachable or worse is introduced.
8. First review lists all findings. Re-review carries prior state, posts new blocking findings, summarizes new non-blocking notes and stays quiet when nothing material changed.
9. Keep production and staging limits separate. One CI run per project at a time on a shared runner; no production load/capacity tests. Set stale timeouts above measured successful durations.
10. Read back effective model, host, head, check and verdict. A green check on an old head or a deploy from a branch without the fix is not acceptance.

**Prevents:** silent admission drops, duplicate reviews, stale-head verdicts, false code findings from infra errors, overload and short-timeout kills.

**Reply:** admission decision, attempt/head/runner, heartbeat/deadline, capacity, stop/retry state, verdict scope and evidence.
