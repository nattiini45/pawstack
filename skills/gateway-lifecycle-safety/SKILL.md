---
name: gateway-lifecycle-safety
description: "Load before restarting, killing or updating a gateway, desktop backend, bridge, watchdog or other long-lived agent process."
---

# Gateway lifecycle safety

1. Identify the process by PID, command line, parent, start time, job object and the sessions/services it hosts. A process name alone is not identity.
2. Never kill by raw PID or process tree. PIDs are reused and `/T` has killed the live gateway. Do not kill the process carrying the current conversation.
3. Read the approved restart path and any hold/watchdog state. Use the platform service, scheduled task, control socket or owner-approved helper; do not invent a new killer.
4. Preserve in-flight work. Record active sessions and workers before the restart, then check which were interrupted afterwards.
5. After restart, read health, platform connection and the next real turn back. A started process is not a working gateway.
6. For updates, check whether the update restarts the gateway and whether a source-update tail is unfinished. Re-apply local patches only through the approved update procedure.
7. Prove the whole supervision chain: detection, notification, remediation, delivery and cleanup. A crash watchdog is not a freeze watchdog; sample stalls separately and keep maintenance/startup-progress markers visible to the restarter.

**Prevents:** killing the user's live session, PID-reuse deaths, restart loops, and reporting a process as healthy before its platforms answer.

**Reply:** process identity, live sessions affected, restart path used, health/platform read-back, interrupted work, rollback.
