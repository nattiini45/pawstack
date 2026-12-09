# Rules table

A rule with nothing behind it that is broken twice moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths in repos | E2: pre-push hook in Setup + required CI check on author, committer, term list, branch names, titles | check | owner surname in a public repo PR |
| One model table | E3: one MODELS.md as the single source, no ids in Captain files, weekly grep | single source + check | model ids copied into a Captain file |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + live check by a non-author thread | skill + process | a shipped bug tests did not catch |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, one-week deadline on kept worktrees, size limits before commit/upload | script + check | 533 MB of generated output in a worktree |
| Server failures are seen | E10: daily failed-unit digest | automation | 17 nights no backup |
| H1: no stale, ambiguous or binary patch | `hooks/pre-tool-patch-guard.mjs` + `skills/workspace-preflight` | check + skill | 221 stale `old_string` failures and 19 ambiguous matches in the audited corpus |
| H2: no identical no-progress tool loop | `hooks/pre-tool-loop-guard.mjs` | check | 976 tool-loop warnings across 321 sessions |
| H3: approval is durable; no silent route substitution | `contracts/ask-ladder.md` + `contracts/the-brief.md` + `skills/provider-route-failover` | prose + skill | repeated approval prompts and provider/model swaps after quota errors |
| H4: workspace and shell preflight | `worker.md` + `skills/workspace-preflight` | prose + skill | at least 784 missing-path/path-not-found events and repeated Windows path/shell failures |
| H5: gateway/process lifecycle safety | `worker.md` + `skills/gateway-lifecycle-safety` + `skills/cleanup` | prose + skill | raw-PID/process-tree cleanup killed the live gateway |
| H6: Android verification and emulator teardown | `skills/android-device-verification` | skill | idle emulators left running; native crashes and performance regressions missed |
| H7: review/CI capacity discipline | `skills/merge-train` + `skills/review-automation` | skill + process | shared runner overload, duplicate review chains and valid runs killed by short timeouts |
| H8: memory migration durability | `skills/memory-migration` | skill | partial imports reported complete; capture/recall not verified per profile |
| H9: cold-start content ladder and approval | `skills/content-cold-start` | skill | task-trivia openers and media defects shipped to a zero-follower audience |
| H10: skill size, scope and real-mode testing | `skills/skill-authoring` | skill | oversized skills, duplicate playbooks and rules without enforcers |
| H11: owner-rule integrity | `contracts/rule-integrity.md` + `hooks/protect-rule-files.mjs` | contract + check | agents added exceptions to their own gates or let stale prompts overrule newer owner decisions |
| H12: secret lifecycle and least privilege | `contracts/secret-handling.md` + `skills/secret-handling` | contract + skill | secrets echoed in chat, shared admin tokens, temporary credentials left alive |
| H13: completion receipt and fallback parity | `contracts/done-means-users-path.md` + `hooks/check-run-receipt.mjs` | contract + check | exit codes/terminal counts/fallbacks reported done without the required artifact or effect |
| H14: durable handoff checkpoint | `skills/pickup` + `hooks/handoff-consistency-guard.mjs` | skill + check | interrupted work had no exact resume point or staged live changes without a checkpoint |
| H15: review verdict and scope integrity | `skills/review-automation` + `skills/merge-train` | skill + process | parse/tool failures became code verdicts; stale heads and two-dot scope contaminated reviews |
| H16: capability routing and run-state separation | `skills/orchestration-contract` | skill | research routed by file extension; desired/controller/runtime state conflated |
| H17: non-vacuous headless game QA | `skills/game-headless-qa` | skill | green exits hid missing fixtures, OS drift, performance fragility and leaks |
| H18: hostile local-input review | `skills/local-first-mobile-security` | skill | restored/deep-link/file inputs crossed trust boundaries without source-reopened evidence |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen (in force) | prose (judgment) | — |
| Evidence or label; ask ladder; brief; rule integrity; secret handling | `contracts/*.md` + `worker.md` | prose (judgment) + H11/H12 checks | — |
