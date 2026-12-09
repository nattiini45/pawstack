---
name: local-first-mobile-security
description: "Load when reviewing or changing local-first mobile trust boundaries: deep links, files, restore, database rows or provider output."
---

# Local-first mobile security

1. Enumerate on-device boundaries: intents/deep links, shared files, backup/restore, database rows, provider output, calendar/cloud side effects and the build pipeline.
2. Test hostile-but-parseable inputs: traversal, absolute paths, oversized counts, invalid row values, malformed containers and unauthenticated bytes.
3. Require scheme, containment and size checks before file reads; normalize paths before write/delete.
4. Bound every count and loop before allocation or transaction work.
5. Render and confirm the actual action parameters, not only labels.
6. Redact before truncation and test providers with absent prefixes.
7. Treat restored data as untrusted; validate row values and side effects before startup sweeps.
8. Re-open every high-severity finding in source before reporting it. Keep a claim → locator → evidence ledger.
9. Keep deterministic regressions in the product repo; do not put project-specific exploit details into shared pawstack text.

**Prevents:** happy-path reviews missing restored-data deletion, path traversal, unbounded allocation and redaction-order bugs.

**Reply:** boundaries tested, hostile fixtures, source-reopened findings, regressions added, unverified paths.
