# Rules table

A rule with nothing behind it that is broken twice, or that the owner has to restate once, moves up a level (architecture → type/check → test → prose) in the same change. Monthly pass: update "last breach", delete dead text.

| Rule | Enforced by | Level | Last breach |
|---|---|---|---|
| No openai models in Capy | E1: models off in Settings → Models (in force: the owner turned them off on 2026-12-08) | setting | 2026-12-01 |
| Commit as nattiini45; no names/paths in repos | E2: pre-push hook in Setup + required CI check on author, committer, term list, branch names, titles; on public remotes it also scans file contents (fixtures, test data, docs), and it runs as its own step whose output is read before a merge | check | a private name in test fixtures pushed to a public repo before the audit |
| One model table | E3: one MODELS.md as the single source, no ids in Captain files, weekly grep | single source + check | model ids copied into a Captain file |
| Watch your crew | E4: heartbeat automation per Captain, silent when clean | automation | a stalled crew thread unnoticed for 15 h |
| CI and reviews wake their Captain | E5: Gitea webhooks → Capy automation | automation | a PR review unseen for 20 h |
| A pending review may be a dead runner | E6: fail-fast, status, re-queue, daily canary | automation | a review stuck pending on a dead runner |
| Done = user's path on the shipped thing | E7: verify skill per project + live check by a non-author thread; `capture-harness` for anything visual | skill + process | every check ran in one browser; the owner's browser ran out of GPU memory |
| Promises are issues | E8: issue with due date; heartbeat lists overdue | automation | a promised release left untracked |
| Clean up after yourself | E9: shared audit script, one-week deadline on kept worktrees, size limits before commit/upload; bulk deletes need a manifest (`pretool.mjs`, ask) | script + check | about 370 dependency folders deleted with no list of what went |
| Server failures are seen | E10: daily failed-unit digest | automation | 17 nights no backup |
| Scripts longer than one line go in a file | E11: `pretool.mjs` warns on long inline `-e`/`-c`, heredoc scripts, multi-line `-m`, `sed -i` on source | check (warn) | inline-script quoting failed about 65 times across six session groups |
| Never end a turn waiting on nothing | E12: `stop.mjs` blocks a "waiting" reply when no background task or schedule is armed | check | a comparison hung for two days unnoticed |
| Gates are not moved to pass | E13: `posttool.mjs` flags edits to caps, budgets, thresholds, timeouts, retries | check (warn) | a bundle-size cap raised in ten waves, never asked |
| Public surface and licences are the owner's | E14: `pretool.mjs` asks before tag pushes, releases, publishes, visibility changes; denies licence-accept flags | check | a tag push tried on a yes to a different question |
| No git stash beside other worktrees | E15: `pretool.mjs` denies stash when more than one worktree exists | check | one agent popped another worktree's changes |
| Paid calls have a cap | E16: `pretool.mjs` denies paid MCP calls without `.claude/spend.json`, reports spend against the cap | check | 4,684 credits spent with no figure shown |
| Review fixes are batched | E17: `pretool.mjs` push counter, warns at 3 and asks at 5 per branch in 2 h | check | a month's CI minutes spent in one review loop |
| State survives compaction | E18: `precompact.mjs` ledger + `session-start.mjs` re-inject | automation | the owner: "you just don't remember because of compaction" |
| Machine facts and open work are seen at start | E19: `session-start.mjs` (Windows facts, uncommitted count, worktrees, owner decisions) | automation | a 475-file commit after days uncommitted |
| Review files in true colour | E20: `pretool.mjs` denies GIF sends | check | a texture "bug" that was GIF palette loss |
| Text stays as encoded | E21: `posttool.mjs` flags BOM, mojibake, mixed line endings, non-ASCII PowerShell 5.1 scripts | check (warn) | a BOM broke a JSON parse; mojibake in a README |
| Machine caches don't creep back | E22: monthly read-only health task, diffed against last month | automation | a cache junction replaced by a real folder |
| Looks and sound: his eye decides | D2 gate: no merge before before/after seen (in force); E20 for formats | prose (judgment) + check | motion approved from stills |
| Evidence or label; ask ladder; brief | contracts.md + worker.md | prose (judgment) | an untested console filter reported "no errors" |
