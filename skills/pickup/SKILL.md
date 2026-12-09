---
name: pickup
description: "Load when continuing work another agent started or after a long pause."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Pickup
1. Rebuild state from git (fetch remotes, check active worktrees and any companion/asset repos), PRs, issues, session history, ops logs and production, not from notes.
2. Diff done against planned; name the resume point. Don't redo finished work. Treat status docs and prior self-reports as claims to verify, not as the state.
3. Verify inherited claims on the real thing. Re-read any fact old enough to have changed; a green check on an old head is not evidence for the current head.
4. Route the rest to the matching playbook.
5. Resolve project identity from git remote, package metadata and the active worktree; maintain an explicit alias map. Inspect the live schema (`PRAGMA table_info` or equivalent) before querying a state database.
6. Before declaring a credential/integration missing, list the approved profiles/projects searched and verify with a free/read-only endpoint. Never print secret values.
7. Prefer a durable handoff with goal, latest owner decision, exact revision, completed/failed/skipped work, evidence, resume command, next wake and open questions. Remove stale duplicate sections; conversational memory is not the handoff.

**Reply:** where it stopped, what you inherited, what you re-verified, the resume point, stale claims corrected, schema/identity/credential scope checked.
