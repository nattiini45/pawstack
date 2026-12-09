# Hermes cross-project session audit

## Scope and method

This audit covers the Hermes session stores available to the PC studio and its two remote peers on 2026-12-09.

- **2,852** non-empty sessions and **170,294** messages were indexed from nine state databases.
- **356** human interactive sessions were reviewed in five domain bundles; **1,583** human user messages remained after cron, kanban, subagent, skill-injection and system continuations were filtered out.
- **6,818** structured tool-error events were aggregated separately from ordinary test failures and source-code text; a second pass isolated **5,712** high-confidence failures, including **4,414** automated events.
- Project labels use session title, working directory and first request. The label is a routing aid, not evidence; unclassified sessions were reviewed as a separate legacy/remote bundle.
- Every proposal below is either a **new file**, an **adjustment to an existing rule/skill**, or **overlap with the parallel Antigravity audit**. Nothing in this PR was installed into a live agent profile.

Counts are event counts, not unique root causes. A single failed command can produce several tool results, and the same failure can appear in a parent session and its children.

## Failure points and what worked

| ID | Failure point | Evidence in the corpus | What worked | Pawstack response |
|---|---|---|---|---|
| F1 | Patches applied against stale or ambiguous text | 221 `old_string` not-found failures; 19 multiple-match failures | Re-read the current file, add unique context, use `replace_all` only intentionally | New patch guard; workspace-preflight |
| F2 | Identical no-progress tool calls consumed turns | 976 loop warnings across 321 sessions; most often repeated reads and skill loads | Change the query, use the result already returned, or diagnose the path/tool before retrying | New loop guard |
| F3 | Wrong cwd, stale paths and Windows shell/path assumptions | At least 784 missing-path/path-not-found events; repeated native-tool path and PowerShell failures | Read repo root/status first; verify paths; separate bash builtins from native programs; use native path form | New workspace-preflight; worker adjustment |
| F4 | Chat-approved tools failed in unattended modes | 153 cron and 48 single-query `execute_code` blocks; protected instruction-file writes blocked in cron | Probe policy in the real mode; use native tools; never route around a block | Unattended-run and worker adjustments |
| F5 | Approved decisions were re-opened; routes were silently substituted | Repeated owner corrections about deploy approval, model/provider choice and fallback order | Treat approval as durable; name changed scope/cost/account/risk; probe and read back the actual provider | Ask-ladder, brief and provider-route adjustments |
| F6 | Long-lived processes were killed without identity checks | Raw-PID/process-tree cleanup killed the gateway; restart chains and live-session checks were often missing | Read command line/parent/job/sessions; use the approved restart path; read health and platform state back | New gateway-lifecycle-safety; cleanup/worker adjustments |
| F7 | Provider ids, quota classes and fallback costs were conflated | Provider-prefixed ids accepted by one route and rejected by another; plan exhaustion retried as transient; metered fallbacks drained overnight | Verify live docs/models; classify 401/402/429; explicit fallback order; one real probe plus billing read-back | New provider-route-failover |
| F8 | Android verification used the wrong artifact/device or left emulators running | Idle emulators after QA; repeatable native map crash; performance changes accepted without before/after measurement | Dedicated AVD, release/device proof, logcat/tombstone, measured performance, mandatory emulator teardown | New android-device-verification |
| F9 | Shared CI/review capacity was treated as unlimited | VPS overload during tests; duplicate review chains; valid long reviews killed by short stale guards | One CI run per project, reviewer cap, memory admission, no production load tests, timeouts above measured durations | Merge-train adjustment; new review-automation |
| F10 | Memory migrations reported completion before coverage and native behavior were proven | Partial exports/imports, queued records counted as extracted, capture/recall not verified per profile | Immutable snapshot, checksums, idempotent dry-run, coverage ledger, canary recall in a fresh session | New memory-migration |
| F11 | Early content and media QA optimized for the agent instead of the audience | Task-trivia openers; stills-only video review; compressed audio auditions; approval reused across changed cuts | Product → person → process ladder; media first; lossless audio/video QA; approval per draft and slot | New content-cold-start; overlap with parallel media/visual skills |
| F12 | Skills grew into logs or hit loader limits | Repeated skill-size failures and duplicated playbook text | One workflow per skill; references/templates/scripts; real-mode test; rule plus enforcer | New skill-authoring |
| F13 | Owner rules were rewritten by the agents they constrained | Exceptions added to quality gates; stale scheduled prompts overruled newer decisions | Owner-approved hash manifest; direct-write guard; latest explicit instruction wins | New rule-integrity contract and protected-file hook |
| F14 | Secrets and temporary privilege had no lifecycle | Credentials echoed in chat; shared admin tokens; temporary accounts left alive | Vault/OAuth/protected files; least privilege; rotation; expiry and cleanup; sandboxed binaries | New secret-handling contract and skill |
| F15 | Completion and orchestration state were conflated | Failed/skipped tasks counted done; research routed by file extension; desired/controller/runtime state mixed | Completion receipt; capability routing; claim leases; reviewer health; checkpoints | New run-receipt hook and orchestration-contract |
| F16 | Review infra failures became code verdicts | Parse/tool failures posted request-changes; pending checks had no dispatch; stale heads and two-dot scope contaminated reviews | Verdict taxonomy; exact-head/three-dot scope; stop-before-retry; process-level capacity | New review-automation; merge-train adjustment |
| F17 | Config and network checks stopped at the wrong layer | Wrong profile/scope; localhost probes for tailnet services; retracted root-cause stories | Consumer/scope/generator receipt; same-path probes; packet capture after two falsified hypotheses | Evidence, pickup and ops-change adjustments |
| F18 | Research and factual inventories lacked provenance | Similar projects conflated; tool failure read as no result; stale price/licence claims; benchmark overstated | Claim ledger; primary sources; retrieval dates; coverage gaps; measured protocol | Evidence-or-label adjustment |
| F19 | Scheduled jobs and notifications lacked terminal state | No-output cron runs; stale/duplicate notices; wrong audience; untested action buttons; half-written state reads | Required silent/report token; delivery/closure record; dedupe; atomic state; authority preflight | Unattended-run and worker adjustments |
| F20 | Headless game and local-first security gaps were invisible to happy-path tests | Vacuous fixtures, OS drift, leaks; restored/deep-link/file inputs crossed trust boundaries | Non-vacuity canaries, pinned engine, OS parity, leak baselines; hostile-input review with source-reopened findings | New game-headless-qa and local-first-mobile-security |
| F21 | Releases and handoffs were not durable delivery events | Wrong ABI/dev launcher; finished artifact suppressed; interrupted work lacked resume point | Artifact/device manifest; reproducible deploy; served-bundle read-back; handoff consistency gate | Done, ship-deploy, pickup adjustments; new handoff hook |
| F22 | Hook and telemetry design produced false confidence | OS treated as shell; lexical error counts overstated incidents; safe prose blocked | Shell-aware guards; structured outcomes; must-pass fixtures; event counts labeled as such | Hook tests and audit methodology |

## New files in this PR

- `contracts/rule-integrity.md` — owner-approved rule baseline, no agent-created exceptions, latest explicit instruction wins.
- `contracts/secret-handling.md` — no secrets in chat, least privilege, rotation/expiry/cleanup, sandboxed binaries.
- `hooks/pre-tool-patch-guard.mjs` — blocks missing/binary targets, stale `old_string`, ambiguous matches and no-op patches.
- `hooks/pre-tool-loop-guard.mjs` — blocks a third identical read/search/skill/web/patch/write call in one session; file size/mtime changes reset a read fingerprint.
- `hooks/protect-rule-files.mjs` — blocks direct writes to owner-rule files without approval and detects manifest hash drift.
- `hooks/check-run-receipt.mjs` — rejects done receipts with missing read-back, failed/skipped tasks, unhealthy reviewers or unaccepted fallbacks.
- `hooks/handoff-consistency-guard.mjs` — opt-in pre-commit requirement for a changed, non-empty handoff/status file when live work is staged.
- `hooks/test-hermes-audit-hooks.mjs` — eight tests covering the guards and their CLI/function contracts.
- `templates/run-receipt.json`, `templates/handoff.md` and `templates/rules-manifest.json` — starting points for the mechanical gates.
- `skills/workspace-preflight/SKILL.md`
- `skills/provider-route-failover/SKILL.md`
- `skills/gateway-lifecycle-safety/SKILL.md`
- `skills/android-device-verification/SKILL.md`
- `skills/review-automation/SKILL.md`
- `skills/memory-migration/SKILL.md`
- `skills/content-cold-start/SKILL.md`
- `skills/skill-authoring/SKILL.md`
- `skills/orchestration-contract/SKILL.md`
- `skills/game-headless-qa/SKILL.md`
- `skills/local-first-mobile-security/SKILL.md`
- `skills/secret-handling/SKILL.md`
- This audit.

## Adjusted existing files

- `contracts/ask-ladder.md` — durable approval, owner-owned model/provider choice, no fresh sign-off above an approved order, clean browser handoff.
- `contracts/the-brief.md` — workspace/machine, model plus provider, dependencies, approval state and fact freshness.
- `contracts/evidence-or-label.md` — runtime state outranks notes; claim/source/shipped-status ledger; tool failure is not negative evidence; cross-profile credential discovery.
- `contracts/done-means-users-path.md` — completion receipt, mobile artifact/ABI/device matrix, first-run/empty/error states, fallback parity, finished-artifact reporting.
- `contracts/looks-and-sound.md` — capture manifest, judge modalities, plateau audit, owner-requested preview label, verdict expiry on rebuild.
- `worker.md` — approved deploy, tracked background jobs, line-ending check, host shell/path rules, no raw-PID kills, real-mode policy probes, emulator teardown, latest-instruction precedence, secret/schema rules, push-when-done, checkpoints and language matching.
- `skills/ops-change/SKILL.md` — shared ops log, START/END lines, owner-only infrastructure changes, no production load tests, network triage, mutation/retirement receipts, config scope and watchdog-chain proof.
- `skills/cleanup/SKILL.md` — process identity, emulator teardown, worktree leases/recovery evidence, retirement/autostart inventory.
- `skills/merge-train/SKILL.md` — all checks green at current head, one CI run per project, duplicate-chain check, capacity limits, push-when-done, three-dot review scope and verdict taxonomy.
- `skills/unattended-run/SKILL.md` — real-mode tool/policy probe, actual provider read-back, no retry loop on a rejected credential, scheduled postconditions, notification dedupe/delivery, watcher atomicity and authority preflight.
- `skills/pickup/SKILL.md` — session history/ops logs, schema and alias discovery, credential scope, durable handoff schema.
- `skills/ship-deploy/SKILL.md` — inherited deploy approval, reproducible clone/component health, served-bundle proof and finished-artifact delivery.
- `skills/look-change/SKILL.md` — two-round stall diagnosis and accessible interaction semantics.
- `skills/content-cold-start/SKILL.md` — hard publishing gate bound to draft/slot/platform/asset hash and official adapter.
- `rules-table.md`, `README.md`, `CHANGELOG.md` — H1–H18, layout and release notes.

## Overlap with the parallel Antigravity audit

The parallel `antigravity-session-audit` branch already proposes visual-audit, browser-handoff, media-qa, store-console-ops, windows-runner and retro-learn skills, plus pre-commit/pre-push/shell guards. This PR does not duplicate those files.

The following adjustments overlap that branch because the same failures were independently visible here:

- merge-train review-finding triage;
- ship-deploy release/config comparison;
- unattended-run fresh-output re-checks and registered wakes;
- pickup companion-repo and inherited-claim checks.

They are kept in this PR so each audit stands alone. When the branches are combined, keep one copy and merge the non-overlapping details.

### Adjustments needed in the parallel proposal

- Its Windows shell guard keys off `platform === "win32"`. That also matches Git Bash on Windows, where `&&` and `/c/...` are valid. Detect the actual shell (or make the PowerShell rule opt-in) instead of treating the OS as the shell.
- Its `windows-runner` skill should open with the same shell-detection rule; PowerShell 5.1 syntax is not the universal Windows path.
- Its pre-commit path guard blocks every `.apk`/`.aab`. A release-feed repository needs an explicit, reviewed allowlist rather than a silent global exception.
- Its shell guard should leave foreground `&` detection to the tool runtime or track background jobs explicitly; blocking the character alone produces false positives inside quoted text and scripts.
- Remove the hard-coded personal author default. Require an explicit repo/org identity setting; the shared repo's privacy rule should not depend on a personal handle.
- Extend privacy checks to internal session/task/job/thread identifier shapes, not only paths, IPs and secret tokens.
- Add must-pass hook fixtures for documentation about secrets, self-correction of stale rule text, quoted rule language and safe secret-path references. A guard that blocks the correction is not enforcing the rule.
- Keep review-finding triage, but do not turn non-blocking findings into an unbounded review loop. Pin every verdict to the current head and three-dot scope; infra failure is not a code finding.

## Further deterministic checks recommended, not included here

These are worth implementing in the system that owns the data, rather than as generic Git hooks:

- release-artifact provenance gate: source/bundle hash, package/version/ABI/signature, alignment and recorded device smoke;
- review-ledger guard: unique attempt key, pending-before-dispatch, exact head, stop-before-retry, heartbeat and process-level capacity;
- review-verdict guard: valid schema, current head, source evidence and independent verifier; infra/parse/tool failures cannot become code findings;
- notification-route guard: audience policy, resolved destination, dedupe key, delivery outcome, closure and registered action handler;
- cron-postcondition guard: required silent/report token, delivered outcome, retry/dead-letter and atomic state writes;
- model-config guard: catalog-valid primary/fallback/auxiliary ids, independent fallback pools, canaries and stale session-pin cleanup;
- watchdog self-test: detection, notification, remediation, delivery and cleanup receipts, with maintenance/startup-progress handling;
- workflow-contract check: timeouts, non-zero failure branches, correct forge fields/filters, canary matrix and consumer drift;
- visibility/retirement audit: expected-public manifest, anonymous blast-radius read-back, archive checksum and restore command.

They remain proposals because each needs the owning service's real schema and fixtures; shipping a generic regex now would create the false-confidence failure this audit found.

## Intentionally not promoted

- Expected red tests and ordinary missing-file searches are development signal, not org-wide incidents.
- One-off onboarding text, household reminder tone and generic product Q&A stay project-local.
- No vtuber episode skill: the scoped sessions contained no episode-specific evidence.
- No autonomous worktree deletion: Windows process visibility was incomplete, so deletion stays fail-closed.
- No claim that the Droid dashboard stall or paid asset pipeline is fixed; both remained open or unapproved.
- No purchasing automation from the stock-watcher work; the verified pattern is alert-only.
- No duplicate visual/media/store/browser skills: the parallel audit already covers them; this PR adds only the measured deltas.

## Verification

- `node --test hooks/test-hermes-audit-hooks.mjs` → **8 passed, 0 failed**.
- Hook CLI probes returned exit `2` for a stale patch and a third identical tool call, and exit `0` for valid/changed calls.
- CLI probes returned `2/0` for protected-rule write without/with approval, `2/0` for invalid/valid run receipts, and `2/0` for staged live changes without/with a handoff.
- Function tests cover protected-rule approval/hash drift, completion-receipt failure states and opt-in handoff consistency.
- No live profile, hook installation, model route, cron or service was changed by this PR.
