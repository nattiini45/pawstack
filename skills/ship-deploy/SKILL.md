---
name: ship-deploy
description: "Load before deploying a service, publishing a release build, or making anything public: a repo, a tag, a package."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ship and deploy
1. Write the rollback line first.
2. Compare the new release with the running one (version, config, migrations). A dry run produces the publish set with a digest; the live step refuses if the set differs.
3. Going public: read the visibility, then scan everything leaving (history, fixtures, test data, docs, images) with the E2 list; fix by amending before the push, not after.
4. Deploy (a shared server: through whoever owns it; Capy binding: its Captain). A CI job that gains a token holds only that permission; third-party binaries are pinned by version and hash.
5. One real user action that must work and one that must fail, run on the live thing by a thread that did not write the change.
6. Read the live result back. A command that "succeeded" is not a read.

**Reply:** rollback line, what was scanned, what ran live, the two results with where you read them.
