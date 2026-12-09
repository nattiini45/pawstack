---
name: ops-change
description: "Load before changing a service, config or data on a server or another box."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ops change on a box
1. Read the last ~30 entries of the box's shared ops log. On a shared box, append a START line before long work and one end line after it: time, agent, change, rollback, reference. No secrets.
2. Back up what you edit (<file>.bak-<date>-<reason>).
3. Prove the one fact that makes an irreversible step safe; no proof, no step. Migrations, decommissions, new services, firewall/SSH changes and capacity increases belong to the box owner unless already delegated.
4. Change. Read the result back.
5. Log the change with its rollback right away.
6. Replay the incident or the check that prompted the change. Never run load/capacity tests on a shared production box; use the owner-designated test host and its concurrency/memory limits.
7. For network failures, establish consumer path, listener bind, namespace, route and protocol before probing. Test from the consumer's source/namespace; compare direct vs proxy; after two falsified hypotheses capture packets instead of mutating again.
8. Before a destructive mutation or retirement, inventory dependencies, routes, timers, alerts, credentials and repositories; record snapshot/backup, restore command, expected diff and postcondition. Archive first; verify the intended endpoint is gone and the intended service is quiet.
9. For config changes, identify the consuming process, active profile, scope precedence and generator before editing. Update the generator, probe the exact runtime route and read back the user-visible effect.
10. A watchdog is live only after a staged drill proves detection, notification, remediation, delivery and cleanup. Monitor liveness and stall latency separately; a crash watchdog is not a freeze watchdog.

**Reply:** what changed, the read-back, the rollback, the ops-log line, dependency/visibility blast radius, watchdog-chain proof, what is still open.
