---
name: pickup
description: "Load when continuing work another agent started, after a long pause, after a context compaction, or when writing a handoff."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Pickup
1. Rebuild state from git, PRs, issues and production, not from notes. Docs are suspect until checked.
2. List what is still in flight: running agents and their callbacks, background jobs and their output paths, uncommitted files and whose they are.
3. Diff done against planned; name the resume point. Don't redo finished work.
4. Verify inherited claims on the real thing. A prior self-report is not proof; "completed" and "failed" are both checked against the artifacts.
5. Another agent's report is superseded with a note, never rewritten.
6. Route the rest to the matching playbook.

**Handoff (writing one):** the same six items, as a file the next session reads first.

**Reply:** where it stopped, what you inherited, what is in flight, what you re-verified, the resume point.
