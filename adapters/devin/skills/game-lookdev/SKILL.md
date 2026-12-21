---
name: game-lookdev
description: Load before lighting, material or post work on a 3D scene. Pick only the tech the game needs, switch-gate it, three capture-and-critique rounds.
---
<!-- AUTO-GENERATED from skills/game-lookdev/SKILL.md — do not edit directly -->
<!-- Adapted from z-stack (MIT), github.com/duolahypercho/z-stack at 61d2853, plugins/z-stack/skills/game-cinematic. Licence notice: NOTICE.md in this skill's folder. -->
# Game lookdev

Turn flat, plastic or too-clean real-time 3D into grounded, cinematic frames inside the frame budget, on any renderer. Run commands from this skill's folder. For "looks fake/flat/washed out", "add rain reflections", "add GI", "fix tone mapping or grain".

Beside this file: `references/workflow.md` (each step in detail), `references/layer-attribution.md` (layer at fault, clay sign-off, camera moves) and, only as step 1 selects: `references/lighting-and-tech-catalog.md`, `references/cinematography-and-atmospherics.md`, `references/lighting-and-wetness.md`, `references/aging-and-roughness.md`, `references/tonemapping-and-optics.md`, `references/engine-adapters.md`; `scripts/lookdev_check.py` (stdlib checks).

1. **Whole game first:** house rules (frame budget, switch convention, GPU limits), mood, world content, cameras, engine and frame time, what exists. Write a **tech selection matrix**: each candidate `NEEDED`, `TUNE EXISTING` or `SKIP + why`, with a ms budget. Capture 3-6 matched baseline shots and the bench frame time before any edit.
2. **Audit raw inputs:** every term brightening shadows, flat roughness clamps, razor edges, per-channel clipping, lifted blacks, grain before TAA. Audit-only requests stop here with matrix, file:line audit and plan.
3. **Implement only what was selected, each behind a kill switch:** A lighting and GI, B cinematography, C materials and wear, D wetness and occlusion, E atmosphere and lens, F tone map and optical texture.
4. **Capture, critique, refine, three rounds by default** (macro, close-up, motion and switches), re-capturing the baseline shots:
```
python3 scripts/lookdev_check.py compare --before base/wide.png --after r1/wide.png --json-out r1/wide.json
python3 scripts/lookdev_check.py squint r1/wide.png --out r1/wide-squint.png
python3 scripts/lookdev_check.py curve --toe-power 1.6 --contrast 1.35 --grey-display 0.20 --white-x 2.16
```
`compare` exits 1 on a no-op edit (`--strict`: on warnings); `--expect-identical` proves a switch-off restores the baseline; `curve` exits 1 on a broken tone curve. `attribute` ranks the layer at fault; `flicker` flags motion-only shimmer; `ref` reference gaps, `sunsky` sun/shade EV. Open every frame yourself; numbers rank, never approve.

## Rules
- 2D pixel-art scenes: `pixel-scene-craft`.
- Only the tech the game needs and can afford; subtract fake light before adding post.
- Blender with `ba` (Baku): `blender-baku` for the session, snapshot and contact-sheet loop.
- Every addition has a switch, a measured ms cost on the bench path and matched captures.
- Mood, wear, warmth and grain strength are the owner's: matched A/B pairs, owner picks (`look-change`).

**Reply:** selection matrix, critique log per round, before/after files with lookdev_check output and frame-time deltas, switches proven to restore baseline, open taste choices, what was not verified.
