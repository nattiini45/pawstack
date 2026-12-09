---
name: visual-audit
description: "Load when verifying web or PWA UI across desktop and mobile viewports, or when interactive browser DevTools cannot connect."
---
# Visual audit
1. Start the app bound to `127.0.0.1` and wait for HTTP 200. On Windows sandboxes, start, probe, and stop server + headless Chrome in one command so localhost is reachable.
2. Launch headless Chrome (`--headless=new`, `--remote-debugging-port`) with an isolated `--user-data-dir` inside scratch; never touch the owner's real profile.
3. Test every changed route and interactive state across three viewports: desktop (`1440x900`), mobile (`390x844`), and narrow mobile (`360x800`).
4. Assert DOM invariants on every screen: zero uncaught exceptions or console errors, no horizontal overflow (`scrollWidth <= innerWidth`), interactive tap targets >= 44px on mobile, and no clipped text containers.
5. Capture full-page and viewport PNGs and **open every PNG yourself** — DOM metrics never catch text overlap, awkward wrapping, contrast, or hierarchy defects.
6. Stop both headless Chrome and the dev server before reporting, and delete scratch captures not kept as before/after proof.

**Reply:** viewports tested, routes checked, DOM failures fixed, screenshots inspected, cleanup confirmed.
