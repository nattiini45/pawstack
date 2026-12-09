---
name: ship-deploy
description: "Load before deploying a service or publishing a release build."
---
<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Ship and deploy
1. Write the rollback line first.
2. Compare the new release with the running one (version/build code, prod vs test/debug flags, config, migrations, privacy/legal URLs, companion overlays). Read the running state; do not infer it from the last deploy note.
3. Deploy (a shared server: through whoever owns it; Capy binding: its Captain). An existing approval covers the deploy and its verification; ask again only if scope, cost, account, risk, data boundary or a contradicting fact changed.
4. One real user action that must work and one that must fail, run on the live thing by a thread that did not write the change.
5. Read the live result back. A command that "succeeded" is not a read.
6. Deploy from a reproducible clone/ref, identify every changed component, health-check each and preserve data volumes. Read the served bundle/live route back; merge logs and board cards are not live proof.
7. A finished APK/AAB/release artifact is a delivery event even when no decision is required. Report path, hash, version, ABI/signature where relevant, and install-only vs launch/smoke status.

**Reply:** rollback line, what ran live, the two results with where you read them, approval used, artifact/component provenance, anything still open.
