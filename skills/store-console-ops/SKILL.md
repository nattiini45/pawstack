---
name: store-console-ops
description: "Load when configuring mobile app store consoles (Google Play Console) or billing backends (RevenueCat) for a release."
---
# Store console ops
1. Read the live codebase first so factual declarations (ads, auth, privacy URL, SDKs) come from verified code, not memory.
2. Separate factual declarations from legal judgment calls; confirm every legal declaration with the owner one decision at a time before submitting.
3. On bulk country pricing pages (170+ rows), run select-all/apply in one script step and immediately filter to one verification country before capturing snapshots to avoid DOM timeouts.
4. Verify VAT-on-top math on the filtered country row before activating prices (bulk EUR inputs add local VAT in EU markets).
5. Never inspect, paste, or log billing/store secret keys in chat or commits. Confirm `testMode` / debug flags are disabled and live version codes exceed the store before building a release bundle.
6. Route hard-blocked asset/bundle uploads through `skills/browser-handoff` (never retry blocked uploads in a loop).

**Reply:** console/billing settings verified, prices read back, declarations pending owner call, parked uploads.
