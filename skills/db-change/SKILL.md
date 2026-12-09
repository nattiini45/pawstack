---
name: db-change
description: "Load before any schema or data change on a hosted database, or when a migration tool reports history drift."
---
# Database change
1. Fetch and fast-forward the checkout; a stale checkout shows drift that is not there.
2. Read the project ref the repo pins and the one your CLI or connector is linked to. They differ: stop and say so.
3. Back up the migration-history table to a file before any repair.
4. Write the change as a migration file in the repo. Prove it on a local stack, inside a transaction you roll back.
5. Apply it only the way the owner named (usually their own `db push`), with their go. Never through ad-hoc SQL or a connector's apply.
6. Read back: the history row exists under the file's version, and the live definitions match the file (fingerprint functions and indexes). Rename the file if the tool recorded another version.
7. Never `repair --status reverted` a version whose SQL is live. Recover a missing file from the history table's stored statements instead.
8. Code that needs the migration ships after the migration is live.

**Reply:** the project ref read back, the file and version, how it was applied and on whose go, local against remote history after the change.
