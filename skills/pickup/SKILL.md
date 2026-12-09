---
name: pickup
description: "Load when continuing work another agent started, after a long pause, or after a context compaction."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Pickup
1. Rebuild state from git, PRs, issues and production, not from notes. Start with the uncommitted count, running jobs, held locks and other agents in the repo.
2. Read the owner's decision file. A settled decision is not re-asked.
3. Diff done against planned; name the resume point. Don't redo finished work.
4. Verify inherited claims on the real thing. A prior self-report is not proof.
5. Route the rest to the matching playbook.

**Reply:** where it stopped, what you inherited, what you re-verified, the resume point.
