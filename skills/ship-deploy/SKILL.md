---
name: ship-deploy
description: "Load before deploying a service, pushing database migrations, or publishing a release build."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ship and deploy
1. Write the rollback line first.
2. Compare the new release with the running one (version, config, migrations). Migrations: list remote against local and dry-run before pushing.
3. Deploy (a shared server: through whoever owns it; Capy binding: its Captain).
4. One real user action that must work and one that must fail, run on the live thing by a thread that did not write the change.
5. Read the live result back. A command that "succeeded" is not a read.

**Reply:** rollback line, what ran live, the two results with where you read them.
