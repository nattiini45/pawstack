---
name: ops-change
description: "Load before changing a service, config or data on a server or another box."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ops change on a box
1. Read the last ~30 lines of the box's ops log.
2. Back up what you edit (<file>.bak-<date>-<reason>).
3. Prove the one fact that makes an irreversible step safe; no proof, no step. Before touching shared machine env vars or connectors, check sibling projects/processes and probe live auth with a read-only call rather than trusting a config or account list.
4. Change. Read the result back.
5. Log the change with its rollback right away.
6. Replay the incident or the check that prompted the change.

**Reply:** what changed, the read-back, the rollback, what is still open.
