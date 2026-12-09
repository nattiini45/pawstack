---
name: hand-off
description: "Load when the owner mentions limits, a reboot, sleep, a pause or a fresh session, when a usage-limit warning appears, or before a compaction."
---
# Hand off
1. Park running work: stop it, or name what still runs and when it ends.
2. Land or name every piece of unfinished work: commit it, push a WIP branch, or list branch, SHA and path. Nothing stays only in a working tree.
3. Write the handoff in the repo or project memory, not in scratch. Include state read now (SHAs, PRs, builds with hashes), the owner's standing rules and grants with their scope, answers given this session, decisions owed, and the next step with what triggers it.
4. A thread that did not write the handoff plans the next step from it alone and checks every fact and command against the repo. Fix every gap it names.
5. Give the owner a paste-ready opener for the next session that starts with "read <handoff> and verify it read-only".
6. If the run should resume by itself after a usage limit, follow unattended-run step 3a.

**Reply:** the handoff path, what is still running, what is unpushed, what the owner owes.
