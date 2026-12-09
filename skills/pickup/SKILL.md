---
name: pickup
description: "Load when continuing or planning work another agent started or runs in parallel, after a long pause, a compaction or a usage-limit cut."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Pickup
1. Rebuild state from git after a fetch (the owner's existing clone; compare local and remote default and the branch you resume), PRs, issues, production and sibling sessions' live plans, not from notes. A new clone is scratch.
2. Diff done against planned; name the resume point. Don't redo finished work. Anything the owner said after the handoff beats the handoff's next step. After a cut: finish or revert each agent's half-applied edit, then run the full gate.
3. Verify inherited claims on the real thing. A prior self-report is not proof, and a failed report is not lost work: read the agent's branch. Fix a wrong note in the same turn.
4. Route the rest to the matching playbook.

**Reply:** where it stopped, what you inherited, what you re-verified, the resume point.
