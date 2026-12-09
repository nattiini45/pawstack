---
name: game-headless-qa
description: "Load before Godot/other engine headless tests, imports, CI parity, performance or leak work."
---

# Game headless QA

1. Pin the engine version and verify the binary/package hash. Never silently substitute a newer engine.
2. Require headless import to exit zero **and** be free of bridge/script errors. Require a positive smoke marker, not merely process completion.
3. Prove fixtures are non-vacuous: a missing cache/fixture must fail, then restore it and pass.
4. Keep one authoritative fast/full suite list and diff it against CI arguments so exclusions cannot drift.
5. Run the same tests in clean Windows and Linux/container environments; provision isolated services and retain full coverage.
6. Preserve behavior with differential replay/digests and soak tests. Never weaken a threshold to get green.
7. Record p50/p95, machine load and margin. A tiny margin is fragile, not comfortable.
8. Capture shutdown ObjectDB/resource leaks and compare against a baseline; unresolved leaks remain open.
9. For orchestrated or research-only runs, verify mode flags and prompts reach every sub-task and inspect output shape rather than trusting "complete".

**Prevents:** vacuous green tests, stale `res://` snapshots, OS-only failures, hidden performance regressions and leaks.

**Reply:** engine hash, import/smoke markers, fixture canaries, suite parity, performance margin, leak delta, open failures.
