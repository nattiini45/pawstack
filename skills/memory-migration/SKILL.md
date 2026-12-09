---
name: memory-migration
description: "Load before moving agent memory between providers, hosts or profiles, or when memory capture/recall is incomplete."
---

# Memory migration

1. Inventory every source profile/host and record session/message/fact counts before touching data. Keep a coverage ledger; "the import finished" is not coverage.
2. Export an immutable snapshot with checksums. Preserve source bytes and provenance; never overwrite the only copy.
3. Build an idempotent importer and dry-run it. Re-running the same import must not duplicate facts, sessions or decisions.
4. Fail closed on missing or partial data. Queued, rejected or unreadable records are not "extracted". Stop the cutover when the ledger does not balance.
5. Verify recall, capture, update, delete, capacity, duplicate detection and per-profile isolation with native probes on every target profile: write a canary, recall it in a fresh session, mutate it, delete it and read the stored record back. One recalled fact is not acceptance.
6. Do not write automated transcripts into shared memory by default. Repetitive cron/subagent output buries signal; save conclusions deliberately into the owning profile.
7. Keep the old provider readable until the new path passes. Record rollback, cutover and decommission as separate steps.

**Prevents:** silent memory loss, duplicate imports, false "migration complete" claims, and memory stores flooded by automation.

**Reply:** source/target counts, checksums, dry-run result, coverage gaps, native probe results, rollback/cutover state.
