---
name: capture-harness
description: "Load before judging anything visual or moving on a real build (web page, canvas, 3D, game, render) and before sending frames or clips to the owner."
---
# Capture harness
1. One command produces the captures: fixed views (including the camera the user plays with), fixed start state, time that can be paused and stepped. Add a debug entry point if the build has none.
2. Run it on the real build: the web build in the owner's own browser plus one other, the release build on the device, not the editor or a render tool. Kill leftover browsers and engine processes first; take the machine's render lock if it has one.
3. Record every console level (log, warn, error, page errors, failed requests). Plant one warning and see the capture catch it before claiming "no errors".
4. Performance numbers only on an idle GPU and CPU; write the load beside the number.
5. Motion: a clip of at least two seconds at real frame rate, MP4 in true colour, plus the numbers that matter (speed, jitter, slide, stuck events). Stills never pass motion.
6. Baseline before the change with the same command; after the change, diff against the last accepted frames.
7. Open every frame and clip yourself. Cut what has a known defect. Send reference | before | after boards.
8. Delete the harness output from scratch before reporting; keepers go to the archive.

**Reply:** command, build and browser or device used, console result with the planted case, clips and boards sent, what you could not play.
