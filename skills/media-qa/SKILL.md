---
name: media-qa
description: "Load before generating, mixing, or approving audio, TTS/voice clones, video renders, or cutout art."
---
# Media QA
1. Get sign-off on the script, storyboard, or cheap variants before spending generation credits; check free/subscription quota and name API cost before switching to paid APIs.
2. Scrub scripts for cross-language homographs and awkward abbreviations before TTS. Generate multi-part narration in one continuous take (or locked seed) so timbre never shifts across cuts.
3. Audition audio losslessly: download full-quality WAV/FLAC outputs and measure loudness/spectrum (`ebur128`, pure-vowel high-frequency noise) — never judge audio from compressed inline previews.
4. Verify video/motion as video, not stills alone: generate high-fps clips at transition seams and check reaction-after-event timing against real frame/word timestamps.
5. Verify cutout art/chroma keys composited over dark backgrounds (`#0B1020`) to catch halo/fringe defects before bundling.
6. Enforce encoding invariants: convert to `rgba` before `pad` (avoid odd-height `libx264` crashes), end BT.709 filtergraphs with explicit `setparams`, disable `alimiter` auto-makeup (`level=disabled`), and re-run QA after any rebuild.

**Reply:** assets produced, lossless/video/seam checks read back, defects caught and fixed, cost or quota used.
