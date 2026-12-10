---
name: gateway-lifecycle-safety
description: Load before restarting a gateway or agent daemon. Process identity first, approved restart path, in-flight sessions kept, health read back.
pack: hermes-ops
manual_only: true
---
# Gateway lifecycle safety
1. Identify the process by PID, command line, parent, start time, job object and the sessions or platforms it hosts. A process name alone is not identity. Check every host it runs on (PC, VPS, render box) separately.
2. Never kill by raw PID or process tree. PIDs are reused, and a tree kill has taken down the live gateway. Never kill the process carrying the current conversation.
3. Read the approved restart path and any hold, lock or watchdog state. Use the platform service, scheduled task, control socket or owner-approved helper; do not invent a new killer.
4. Preserve in-flight work: record active sessions, workers and cron jobs before the restart, then check which were interrupted afterwards.
5. After a restart, read health, the lock state, each platform connection and the next real turn back. A started process is not a working gateway.
6. Updates: check whether the update restarts the gateway and whether a source-update tail is unfinished. Re-apply local patches only through the approved update procedure.
7. Prove the supervision chain with a staged drill: detection, notification, remediation, delivery, cleanup. A crash watchdog is not a freeze watchdog; sample stalls separately, and never restart through a maintenance or startup-progress marker.

**Reply:** process identity per host, live sessions affected, restart path used, health, lock and platform read-back, interrupted work, rollback.
