---
name: secret-handling
description: "Load before accepting, storing, sharing, rotating or cleaning up credentials, tokens, passwords or privileged accounts."
---

# Secret handling

1. Never request, repeat, paste or log a secret in chat. Use the harness vault, OAuth/device flow or a protected secret file; config references the file, not the value.
2. Grant each agent only the credentials and scopes it needs. Test the effective identity on the intended target and a non-target.
3. Do not place secrets in command arguments, installer source, skill text, commit history or shared credential stores.
4. Redaction is not deletion. On exposure, stop, identify the affected secret and consumers without printing it, rotate/revoke, remove temporary copies, and state what remains in history.
5. Temporary credentials and privileged accounts need an expiry and a verified cleanup step.
6. Before executing a downloaded binary, verify source, signature where available and checksum; run it only in a minimal sandbox with no network, read-only system files, no special permissions, resource limits and the smallest mount set.
7. Read back permissions, effective identity and cleanup. A file transfer or account creation is not proof of least privilege.

**Prevents:** echoed secrets, shared admin tokens, temporary privilege leftovers and unreviewed binary execution.

**Reply:** secret class, storage/scope, effective identity probe, exposure/rotation state, temporary-resource cleanup, sandbox receipt.
