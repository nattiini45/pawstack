# Proposal: lessons from Qoder sessions (one Windows machine)

Source: one agent, one machine, Qoder desktop app only. Other agents and machines send their own proposal files; compare them side by side before merging anything.

## Method (read 2026-12-09)

- All local Qoder transcripts: 70 project folders, 363 sessions with owner messages, 1,789 owner messages, 613 tool errors (July to December 2026). Each session was condensed to owner messages plus tool errors, then read in full by five parallel reviewers.
- The agent's own distilled lessons (30 memory files), the skill-usage log and the five newest plans.
- Qoder's hook documentation (IDE page) for the hook format. The desktop app's CLI hook page was not read: **unverified** that every event behaves the same there.
- Counts are deduplicated where one session appeared twice in the transcripts; treat them as about, not exact.

## Tool errors by cause (613 total)

| Cause | ≈Count | Answer in this PR |
|---|---|---|
| Edit retried with stale text ("0 occurrences", "string not found", "context mismatch") | 90 | worker.md 12, E14 hook, Qoder binding |
| Subagent model did not resolve ("custom model not found", "model inherit not found") | 70 | rules-table row, unattended-run 3, delegate, Qoder binding |
| Owner rejected a tool call | 45 | ask-ladder (question is not a go), E15 |
| Edit outside the project refused, retried up to 11× | 36 | ops-change, Qoder binding |
| Timeouts (REPL, long commands) | 23 | worker.md 5 (existing) |
| `skill "commit" not found` | 17 | NEW skills/commit |
| Read over the token limit on large plan files | 16 | the-brief (point at sections) |
| Inline script quoting failures, PowerShell vs bash | ~15 | worker.md 8, Qoder binding |
| Bare "Hook blocked with exit code 2" | 19+ | E11 house rule |

## Owner-facing failures, ranked by how often they recurred

| # | Failure | ≈Sessions | Existing cover | Change | Kind |
|---|---|---|---|---|---|
| 1 | Visual or media work called done without the agent looking ("The cutscene is just a bunch of static images", "take screenshots and evaluate your work yourself more", "NOTHING's changed!?") | 12 | done contract, look-change | Author looks too; light and dark; play media; revert on score drop; host-cannot-see fallback | ADJUST done-means-users-path, look-change |
| 2 | Agent acted when the owner asked a question, or built the wrong form of deliverable ("Do not jump to actions", "Strictly the spec in the repo exclusively") | 9 | ask-ladder ("a remark is not a go") | "A question is not a go"; deliverable form in the brief; E15 | ADJUST ask-ladder, the-brief; hook |
| 3 | Turn ended while agents or jobs ran, or mid-task ("you didn't wake", "Why'd you stop?", "Please continue" ×5) | 8 | worker.md 5 | Concrete form of item 5; delegate skill; Stop guard specced, not built | ADJUST worker.md; NEW delegate |
| 4 | Commits: only the agent's own diff, wrong branch, work lost uncommitted, wrong commit style ("Of course we need all local changes to be included") | 8 | worker.md 6 | "Commit" means the whole change; commit skill; E12 | ADJUST worker.md; NEW commit; hook |
| 5 | Reviewer replies cut off in transport, about 30 re-send requests | ~20 reviewer sessions | none | Report contract: verdict first, under 150 words, full report in a file | ADJUST the-brief, worker.md 9 |
| 6 | CI failed right after push: format, typecheck flags, PR-title rule ("can we adjust our typecheck to match that one of the github runs?") | 7 | none | Run CI's checks locally before push; pre-push parity hook specced | ADJUST merge-train, worker.md 6 |
| 7 | Subagent failed to start and the lead quietly did the work ("There's no subagents anywhere - you're just implementing yourself") | 6 | none | Preflight roles and models; report failures | ADJUST unattended-run; NEW delegate |
| 8 | Heavy per-gate review ran a week and was stopped as "too slow and expensive" | 1 run, 25 sessions | worker.md 1 | One builder plus final review by default; deficit list instead of hard stop | ADJUST unattended-run |
| 9 | Standing constraints lost between sessions and critics ("stop him from ever talking about card art again") | 3 | none | Standing constraints copied into every sub-brief | ADJUST the-brief |
| 10 | PRs opened upstream; migrations pushed without a remote check ("some agents never learn") | 4 | none | E13 hook; migration dry-run step | hook; ADJUST ship-deploy |
| 11 | Branch consolidation missed squash-merged branches | 4 | merge-train | Compare trees, not ancestry; prune after confirm | ADJUST merge-train |
| 12 | Unsourced claims about platforms, versions, leaked secrets ("you said they were available on all 3 platforms") | 3 | evidence-or-label | Example list widened; numbers verbatim; checks shown able to fail | ADJUST evidence-or-label |
| 13 | Manual steps handed over while an MCP was connected ("Why are you not just using the sentry mcp") | 3 | none | worker.md 11 | ADJUST worker.md |
| 14 | A check passed while its parser matched nothing | 2 | none | NEW check-the-check | NEW skill |

## What worked (kept or encoded)

- Review → truth-grounded plan → implement → re-review → commit: the owner's default loop in about 25 sessions, retyped each time. Encoded as NEW `review-remediate`.
- Multiple-choice questions one at a time, specs approved section by section: decisions in minutes. Already in ask-ladder; now with the tool named.
- Verdict-first reviewer replies with the body in a file: ended the truncation loop where used. Now the report contract.
- Handoff files at each gate: killed sessions resumed from one file. Now in pickup and unattended-run.
- Measuring scope first and stopping when the premise failed (549 sites against a smaller plan): the brief now carries an expected size.
- Babysitting a PR until merge-ready, fixing every validated bot comment: folded into merge-train.

## Not added, and why

- **Re-instating the post-commit review hook.** Sessions from July to September praise it (it caught real security holes). The owner removed it on 2026-10-26 because it blocked with no message and spawned substitute reviews. The owner's later decision stands; E11 covers the failure. Owner decision if wanted back.
- **incident-triage, store-submission, sweep, media-deliver, user-level-install, pr-ci-fix, critic-loop skills.** Each recurred 1–3 times or fits an existing file (ops-change, merge-train, look-change, delegate, unattended-run). Less prose wins.
- **Out-of-workspace write hook.** The host already refuses; the fix is a message, now in the binding and ops-change.
- **Secret-in-output warning, SessionStart MCP list.** Useful, but not built here: no breach in these sessions that a contract line does not cover.

## Owner decisions in this PR

1. Turn on the opt-in Stop hook E16 (prose question at turn end)? It costs one extra turn when it fires. My pick: yes, for a week, then read the breach count.
2. worker.md 6 now says "commit the whole change" next to "stage by name". Both owner statements; this reconciles them. Confirm the reading.
3. Default review budget "one builder plus a final review" (unattended-run 4) comes from one owner ruling on one run. Confirm it as the default for all runs.
