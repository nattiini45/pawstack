---
name: browser-handoff
description: "Load when browser automation hits a hard block: blocked file upload, interrupted blob download, login/2FA/CAPTCHA, or disconnected remote browser."
---
# Browser handoff
1. Stop on the first hard block (`NAVIGATION_NEEDS_PERMISSION`, interrupted `blob:` download with null path, CAPTCHA/anti-bot gate, 2FA/login wall, or missing remote DevTools port). Never loop or attempt workarounds.
2. Finish every automatable step first (forms, settings, copy, builds, asset prep) so the owner has only the blocked action left.
3. Park the active browser tab directly on the exact upload drop zone, download item, or login page.
4. Hand off in one short message: why it needs the owner, the direct URL/tab, and exact file paths or steps ready for one action.
5. Once confirmed, locate downloaded files or verify the uploaded/authenticated state by reading it back before continuing.

**Reply:** what was completed automatically, exact blocker, parked URL/tab, exact owner action needed.
