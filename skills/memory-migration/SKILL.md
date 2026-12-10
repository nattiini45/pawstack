---
name: memory-migration
description: Load before migrating agent memory across profiles. Checksummed snapshot, idempotent dry-run, coverage ledger, fresh-session canary, restore test.
pack: hermes-ops
manual_only: true
---
# Memory migration
1. Inventory every source profile and host and record session, message and fact counts before touching data. Keep a coverage ledger; "the import finished" is not coverage.
2. Read the live schema of every source and target store before querying or writing it.
3. Export an immutable snapshot with checksums. Preserve source bytes and provenance; never overwrite the only copy. Test restoring the snapshot before cutover.
4. Build an idempotent importer and dry-run it. Re-running the same import must not duplicate facts, sessions or decisions.
5. Fail closed on missing or partial data. Queued, rejected or unreadable records are not "extracted". Stop the cutover when the ledger does not balance.
6. Verify each target profile with native probes in a fresh session: write a canary, recall it, update it, delete it, read the stored record back, and check isolation from other profiles. One recalled fact is not acceptance.
7. Do not write automated transcripts (cron, subagents) into shared memory by default; save conclusions deliberately into the owning profile.
8. Never modify owner rule files such as `SOUL.md` during a migration; they are not memory.
9. Keep the old provider readable until the new path passes. Rollback, cutover and decommission are separate steps, each read back.

**Reply:** source and target counts, checksums, restore test, dry-run result, coverage gaps, native probe results, rollback and cutover state.
