<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Secret handling

Never request, repeat, paste or log a secret in chat. Use the harness vault, OAuth/device flow, or a protected secret file; reference the file from config instead of copying its value. Grant each agent only the credentials and scopes it needs, and test the effective identity on the intended target and a non-target.

Redaction is not deletion. On exposure, stop, name the affected secret and consumers without printing the value, rotate or revoke it, remove temporary copies, and state what cannot be removed from history. Temporary credentials and privileged accounts need an expiry and a verified cleanup step. Never execute a downloaded binary before provenance, checksum and sandbox review.

*Prevents: a password was echoed in chat, a worker read a shared admin token, a temporary account outlived its task, and an unreviewed binary ran on the owner's machine.*
