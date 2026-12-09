---
name: ship-deploy
description: "Load before deploying a service or publishing a release build."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ship and deploy
1. Quote the owner's go for this deploy, then write the rollback line.
2. Compare the new release with the running one (version, config, migrations).
3. Deploy (a shared server: through whoever owns it; Capy binding: its Captain).
4. One real user action that must work and one that must fail, run on the live thing by a thread that did not write the change.
5. Read the live result back. A command that "succeeded" is not a read.

**Reply:** rollback line, what ran live, the two results with where you read them.
