---
name: retro-learn
description: "Load after a rough session, a repeated failure, or during a monthly rules audit to turn session evidence into stronger enforcers."
---
# Retro learn
1. Extract concrete failures from real session logs/outputs as `symptom -> root cause -> verified fix`. Skip guesses and one-off noise.
2. Check `rules-table.md` and existing files first: prefer shortening/adjusting an existing rule or upgrading enforcement (`prose -> test -> check/hook -> architecture`) over adding new prose.
3. Route each lesson to the narrowest scope that fits: org-wide rule/hook/playbook -> `pawstack` PR; repo invariant -> repo `AGENTS.md`; repeatable multi-step runbook -> on-demand `SKILL.md`.
4. Pair every rule change with the failure it prevents and its concrete enforcer in `rules-table.md`.
5. Scrub all personal names, local paths, device names, internal IPs, and ticket/thread codes before writing to shared repos.
6. Present the exact diff (adjusted vs added vs intentionally skipped) for owner approval before modifying installed agent configs.

**Reply:** failures mined, enforcement upgrades, adjusted vs new files, items kept project-local or skipped.
