# Third-party notices

Parts of this repository adapt ideas, wording, workflows and code from three MIT-licensed projects: **pstack** (Lauren Tan), **gstack** (Garry Tan) and **z-stack** (duola). Each adapted file carries a pointer to this notice. All three upstream licences are preserved verbatim below. It also adapts the Pixel Barista pixel-art skills (MIT code and documentation, CC0-1.0 art); their licences are in section 7. The audio-dev pack adapts four audio skill repositories (Unlicense and MIT); their licences are in section 8.

---

## 1. pstack (MIT)

Source: `github.com/cursor/plugins`, folder `pstack`, commits `faa9c56d0f8034ef75948c7f0dc411ff2d950251` and release `v0.15.51`.

```
MIT License

Copyright (c) 2026 Lauren Tan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Pieces adapted from pstack

| pawstack file | pstack concept adapted | Upstream source |
|---|---|---|
| `core/worker.md` | Holds for every task; brief bar is the whole bar; blocking floor; decide undoable choices; subagents never prompt humans; fresh subagents by default; child brief line-1 pointer | `skills/poteto-mode/worker.md`, `skills/poteto-mode/SKILL.md` |
| `core/contracts/*`, `core/rules-table.md`, `CONTRIBUTING.md` | Enforcement ladder (`prose -> check/type -> test -> architecture`), rule-enforcer table, "broken twice moves up", dead-prose pruning, red-first check proof, anti-sycophancy | `skills/correct/SKILL.md`, `skills/no-prose/SKILL.md`, `skills/poteto-mode/SKILL.md` |
| `core/contracts/done-means-users-path.md` | Non-author verdict requirement; green CI is not a verdict | `skills/poteto-mode/playbooks/shipping.md` |
| `skills/look-change/SKILL.md` | Baseline before change; no baseline, no claim; keep/revert iteration | `skills/poteto-mode/playbooks/visual-parity.md`, `playbooks/hillclimb.md` |
| `skills/review/SKILL.md` | Proven-by-run adversarial review; drop unverified nits; blocking floor | `skills/interrogate/SKILL.md` |
| `skills/merge-train/SKILL.md` | Conflicts -> threads -> CI; bottom-up verified land; `git patch-id` verdict carry; read merge back; watching never authorises merging | `playbooks/babysit.md`, `playbooks/shipping.md` |
| `skills/ship-deploy/SKILL.md` | Read live result back; reported success is not a read | `playbooks/shipping.md` |
| `skills/unattended-run/SKILL.md`, `scripts/decision_log.py` | Failing finish predicate; event wakes with timer fallback; keep/revert; append-only `decisions.tsv` with formula-injection neutralization | `playbooks/autonomous-run.md`, `skills/show-me-your-work/SKILL.md` |
| `skills/pickup/SKILL.md`, `skills/hand-off/SKILL.md` | Rebuild state from ground truth; verify inherited claims; safe pause and resume | `playbooks/session-pickup.md`, `playbooks/pause-safely.md` |
| `skills/cleanup/SKILL.md`, `scripts/worktree_audit.py` | Worktree audit from `git worktree list`; cross-check active runs; remove then prune; free space before/after | `playbooks/worktree-cleanup.md`, `worktree-audit.sh` |
| `skills/ops-change/SKILL.md`, `skills/why-and-how/SKILL.md` | 5-rung safety proof ladder (`blast-radius`) and archaeology (`why`/`how`) | `skills/blast-radius/SKILL.md`, `skills/why/SKILL.md`, `skills/how/SKILL.md` |
| `skills/architect/SKILL.md`, `skills/unslop/SKILL.md`, `skills/hillclimb/SKILL.md`, `skills/verify-app/SKILL.md`, `skills/session-learn/SKILL.md`, `skills/eval-blind/SKILL.md` | Design/arena framing, prose unslop, frozen-harness hillclimbing, verification-skill authoring, 6-month reflection filter, blinded evals; uniform numbered steps + `**Reply:**` line | `skills/{architect,arena,unslop,hillclimb,create-verification-skill,reflect,eval}/SKILL.md` |

Not taken from pstack: 24 standalone `principle-*` skill folders, Cursor-only `/loop`/Origin/Bugbot/`automations/benny`, `statechart` (TLA+/Lean), `ketchup-video`, and runtime-translation docs.

---

## 2. gstack (MIT)

Source: `github.com/garrytan/gstack`, release `v1.110.1.0`.

```
MIT License

Copyright (c) 2026 Garry Tan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Pieces adapted from gstack

| pawstack file | gstack concept adapted | Upstream source |
|---|---|---|
| `hooks/core/guard_destructive.py`, `skills/safety-guard/SKILL.md` | `/careful` two-tier destructive-command guard (`HIGH` hard-deny, scratch/build allowlist, `MEDIUM` ask, headless `ask -> warn` degradation) | `careful/bin/check-careful.sh` |
| `hooks/core/guard_freeze.py`, `skills/safety-guard/SKILL.md` | `/freeze` / `/unfreeze` fail-closed canonicalized edit boundary | `freeze/bin/check-freeze.sh` |
| `scripts/gate_diff.py`, `skills/review/SKILL.md`, `skills/ship-deploy/SKILL.md` | Gate-integrity anti-reward-hacking (`RH-1..RH-16`) and zero-run-green (`PL-1..PL-2`) checks | `review/gate-integrity.md` |
| `templates/run-receipt.json`, `skills/merge-train/SKILL.md`, `skills/ship-deploy/SKILL.md`, `hooks/shims/cli_gate.py` | HEAD-bound ship receipt, `--match-head-commit`, stamp version at merge, pre-PR CLI gate for PR tools that bypass git hooks | `capy/README.md`, `capy/skill/gstack/SKILL.md` |
| `scripts/build.py`, `scripts/install.py`, `scripts/check_budgets.py`, `adapters/*`, `hooks/shims/hermes_plugin/` | Declarative multi-host compiler architecture, allowlist/denylist frontmatter transforms, Hermes 57-char lead & inline YAML escaping, honest advisory safety banner, Core vs Opt-in packs, CI context-bill check, SHA-256 install ledger, marker-bounded rule injection, Hermes `pre_llm_call` plugin pattern | `hosts/define-host.ts`, `gen-skill-docs.ts`, `lib/harness-register.ts`, `docs/context-bill.md` |

Not taken from gstack: the 2.9 MB / 65-skill catalog, eval-null skills (`/plan-ceo-review`, `/investigate`, `/cso`), bash/Bun/Node setup chain, headless Chromium `browse` daemon, and committed multi-host renders.

Licence note: MIT requires the copyright and permission notices with copies, so both notices are kept verbatim above and referenced — not repeated — in adapted files.

---

## 3. Referenced skill sets (not bundled)

`skills/feature-flow` and `skills/ui-route` are pawstack's own wording. They route to the upstream skills below: through the host's own install when present, or through `scripts/upstream_refs.py`, which reads a pinned checkout the user fetches on request into a cache outside this repository. No upstream text, reference file, script or binary is copied into this repository or its builds; nothing upstream is executed, and pins change only by a reviewed edit. Each project keeps its own licence, which ships inside the fetched checkout.

| Upstream | Pinned commit | Family root read | Licence | Routed from |
|---|---|---|---|---|
| `github.com/mattpocock/skills` | `5863806dd4e15c63174bee4e7515a4256792ecfa` | `skills` | MIT | `skills/feature-flow` |
| `github.com/GoogleChrome/modern-web-guidance` | `4dd968349e54ca45a05dd5c818fb035c9054b022` | `skills/modern-web-guidance` | Apache-2.0 | `skills/ui-route` |
| `github.com/vercel-labs/ui` | `c53df2f45c7502bebf0f52619dfe75007a309eb6` | `packages/core/skills/ui-sdk` | Apache-2.0 | `skills/ui-route` |
| `github.com/pbakaus/impeccable` (tag `skill-v4.8.1`) | `924bbd194d02e5e15a227e75b5901fb0d7a4ecad` | `.agents/skills/impeccable` | Apache-2.0 | `skills/ui-route` |

---

## 4. z-stack (MIT)

Source: `github.com/duolahypercho/z-stack`, commit `61d28532ea82012162a5fc0ed82072b0542caf56` (2026-12-11), folder `plugins/z-stack/skills`. The repository root and plugin folder carry the same licence; no nested or third-party terms, art or binary assets were found.

```
MIT License

Copyright (c) 2026 duola

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Each adapted skill ships this notice in full as `NOTICE.md` beside its `SKILL.md`, and Hark's text-only `hark-skills.json` appends it to the skill's content, so the notice travels with every installed or exported copy.

### Pieces adapted from z-stack

| pawstack file | z-stack material adapted | Upstream source |
|---|---|---|
| `skills/game-terms/references/glossary.md` | Meaning and check for each of the 308 vocabulary terms in 19 sections; the complaint-to-terms pairs of its symptom rows (aliases, the tell-apart column, workflow pointers and the Pawstack terms section are pawstack's own) | `game-audit/references/vocabulary.md`, `game-audit/SKILL.md` |
| `skills/game-audit/SKILL.md`, `references/full-audit.md`, `references/auditor-brief.md`, `references/plan-template.md`, `scripts/audit_tally.py` | Audit workflow, five tracks and grep stems, triage, plan template and item rules, status tally (rewritten to fail on unknown statuses, missing evidence and empty audits) | `game-audit/SKILL.md`, `references/*.md`, `scripts/tally.py` |
| `skills/game-lookdev/SKILL.md`, `references/*.md`, `scripts/lookdev_check.py` | Whole-game tech selection, radiometric audit, six lookdev pillars, critique rounds; the six lighting/material/tone references (fact-checked and edited); image regression and tone-curve checks (rewritten with exit codes, squint thumbnail and kill-switch mode) | `game-cinematic/SKILL.md`, `references/*.md`, `scripts/cinematic_check.py` |
| `skills/turnaround-sheets/SKILL.md`, `references/generation.md`, `scripts/align_turnaround.py` | Anchor-first four-view generation, pose and camera rules, dual-pose sets, alignment (rewritten without Pillow, plus a `check` mode) | `tpose-turnaround/SKILL.md`, `scripts/align_turnaround.py`, `bird/SKILL.md` |
| `skills/bird-rig/SKILL.md`, `references/*.md`, `scripts/*.py` | Dual-mesh rig workflow, 52-bone spec, weight and bind rules, eyelid and beak build, six actions and timeline, call and wing-flap audio sync, critique sheets, demo render (rig and render scripts exit nonzero on failed checks; `make_test_bird.py` is pawstack's own fixture) | `bird/SKILL.md`, `scripts/rig_bird_blender.py`, `scripts/render_bird_demo.py`, `scripts/analyze_audio.py` |

Not taken from z-stack: `ambitious`, `ui-demo`, `evidence` and `pr-evidence` (general engineering, outside the game pack; `look-change` already covers before/after proof); the paid 3D and audio generator clients, provider installer and bundled hosted MCP configuration (`bird/scripts/generate_3d.py`, `generate_audio.py`, `setup_providers.py`, `references/providers.md`, `mcp_providers.json`, `.mcp.json`, `mcp_config.json`); plugin and marketplace manifests.

---

## 5. The Game Dev Atlas (linked, not bundled)

`skills/game-terms/references/glossary.md` links the 308 craft terms and the Systems correctness overview to The Game Dev Atlas (`gamedev-atlas.pages.dev`, routes `/worlds/<world>/<concept>`). No reuse licence was found, so only concept titles and URLs are used; none of its explanations, demos, code or images are copied. All 309 titles, worlds and concept IDs matched the live site's route data on 2026-12-16.

---

## 6. Baku (referenced, not bundled)

`skills/blender-baku` is pawstack's own wording. It tells an agent to run Baku's `ba` command (`github.com/anomalyco/baku`, `anoma.ly/baku`) as a separate program that the owner installs with Baku's official script, and to read the skill Baku ships inside its own install folder. Baku is licensed GPL-3.0-or-later because it links Blender in-process. pawstack copies none of its text, code or skill, bundles or downloads none of its files, and configures no MCP server for it. The skill's commands were checked against Baku 0.7.4 (`ba 0.7.4 (61a78b8 2026-12-16)`, Blender 5.3.0) on Linux x86_64 on 2026-12-17.

---

## 7. Pixel Barista (MIT; CC0-1.0 art)

Pixel Barista (`github.com/cayden970207/pixel-barista`, index at `199f52b844e1d39b1bfe1094d8f8d087e41bd614`) collects three skill repositories by the same author. Each is adapted into one on-demand skill in the game-and-media pack, with the `nb3-` prefix dropped from the skill name. Scripts and documentation are used under MIT; mannequin and pose-card art is CC0-1.0. No image file ships: the mannequins are regenerated by the bundled generators (pixel-identical to the pinned commit, checked against `scripts/mannequin_manifest.py`) the 34 action-card images are packed as data in `scripts/npc_actions_data.py`, and the style starters are packed byte for byte in `scripts/starters_data.py`. Engine files (GDScript, shaders, HTML, JavaScript, C#) sit in references as sha256-checked blocks that `scripts/embedded_files.py` unpacks. The upstream workflows were written for and tested with one paid image model (Nano Banana 3); pawstack turns each generation step into a provider-neutral request with a script gate and marks upstream results as tested on that model only.

Each adapted skill ships its repository's licence in full as `NOTICE.md` beside its `SKILL.md`.

| pawstack skill | Upstream repository and commit | Adapted | Not taken |
|---|---|---|---|
| `skills/pixel-character-craft` | `nb3-pixel-character-craft` at `519beae0b306bdc26e19b371b8ad16fd8456d641` | Workflow and references; mannequin generators, strip extraction, stabilising and sheet assembly from `tools/` (exit codes added, an `action_64` archetype for the 128x72 action cards, an empty-frame crash fixed); CC0 mannequins and pose cards (regenerated or packed as data); the 37 `starters/` files (style starters, restyle cards, catalog and showcase, packed byte for byte in `scripts/starters_data.py`) under the CC0 grant of the index LICENSE at `199f52b844e1d39b1bfe1094d8f8d087e41bd614`, which names `skills/nb3-pixel-character-craft/{starters,mannequins,samples}/`; this repository's own LICENSE does not list `starters/`. `sheet_atlas.py`, `embedded_files.py`, the engine adapters and the generator contracts are pawstack's own. | `samples/` showcase media, `viewer/`, the QC board and GIF outputs |
| `skills/pixel-scene-craft` | `nb3-pixel-scene-craft` at `37dfea47b0590c6a65ceeba2c266a9c8be0c6517` | Workflow and references; `scripts/domino_v52.py` (with `atomic_domino.py` folded in), `asset_extractor_v2.py`, `audit_map_completeness.py`, `qa_scene_audit.py`, `water_25d_utils.py`, `domino_tile_tools.py` (ImageMagick replaced by Pillow); the three.js greybox exporter from `threejs_7pass_template.html` (rewritten so every map pass renders). Failed checks now exit 1, and the first tile is aligned against its guide. `scene_maps.py` and `export_greybox_maps.py` are pawstack's own. | `samples/`; `domino_pixel_pipeline.mjs` (Node plus ImageMagick, superseded; its patch step was ported); `toapis_nb3.py` (a paid client for a third-party proxy); `tests/`, which the LICENSE does not cover |
| `skills/pixel-water-and-25d-layers` | `pixel-water-and-25d-layers` at `d6106a27308fcb06f6b93765408a9f91769f115f` | Layer contract, water archetypes and pipeline from `SKILL.md`, `README.md` and `references/`; `scripts/pixel_layer_utils.py` (ImageMagick replaced by a stdlib PNG reader and writer; `render_water_frame` kept as the reference renderer; subcommands with exit codes added) and `qa_walk_depth.py` (failed checks now exit 1; the overlay and meta arguments fixed); the Godot shaders and templates (a fixed-time uniform added; the mirrored click-to-move row and R = 127 walkable bugs fixed), embedded in references. The three.js, canvas, HLSL and Unity ports, `make_fixture.py` and `godot_check.py` are pawstack's own. | `samples/` showcase media; README install and showcase text |

### pixel-barista

Source: `github.com/cayden970207/pixel-barista` at `199f52b844e1d39b1bfe1094d8f8d087e41bd614`.

```
Pixel Barista — Dual License
============================

1. Art Assets, Starters, Mannequins, Pose Cards & Showcase Media (CC0 1.0 Universal)
------------------------------------------------------------------------------------
All original visual assets in this repository — including `assets/`, `showcase/`,
and `skills/nb3-pixel-character-craft/{starters,mannequins,samples}/` — are
dedicated to the public domain under the Creative Commons Zero v1.0 Universal
(CC0 1.0) Public Domain Dedication:

  https://creativecommons.org/publicdomain/zero/1.0/

To the extent possible under law, the authors have waived all copyright and
related or neighboring rights to these clean-room original assets. You may copy,
modify, distribute, and use them in personal or commercial games without asking
permission or providing attribution.

2. Scripts, Shaders, Engine Templates, Viewer & Documentation (MIT License)
---------------------------------------------------------------------------
Copyright (c) 2026 cayden970207 (Pixel Barista)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### nb3-pixel-character-craft

Source: `github.com/cayden970207/nb3-pixel-character-craft` at `519beae0b306bdc26e19b371b8ad16fd8456d641`.

```
Dual License for nb3-pixel-character-craft
==========================================

All mannequins, pose cards, scripts, and documentation in this repository
are 100% clean-room original works created from scratch.

------------------------------------------------------------------------
PART 1: ART ASSETS & MANNEQUINS (mannequins/, samples/) — CC0 1.0 Universal
------------------------------------------------------------------------

Creative Commons Legal Code — CC0 1.0 Universal

The person who associated a work with this deed has dedicated the work to
the public domain by waiving all of his or her rights to the work worldwide
under copyright law, including all related and neighboring rights, to the
extent allowed by law.

You can copy, modify, distribute and perform the work, even for commercial
purposes, all without asking permission.

Full text: https://creativecommons.org/publicdomain/zero/1.0/legalcode

------------------------------------------------------------------------
PART 2: CODE, TOOLS, VIEWER & DOCUMENTATION (tools/, viewer/, *.md) — MIT License
------------------------------------------------------------------------

MIT License

Copyright (c) 2026 nb3-pixel-character-craft contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### nb3-pixel-scene-craft

Source: `github.com/cayden970207/nb3-pixel-scene-craft` at `37dfea47b0590c6a65ceeba2c266a9c8be0c6517`.

```
Dual License — nb3-pixel-scene-craft (Pixel Barista)

1. Visual Showcase Samples (`samples/`): CC0 1.0 Universal (Public Domain)
   https://creativecommons.org/publicdomain/zero/1.0/

2. Scripts, Prompts & Documentation (`scripts/`, `references/`, `*.md`): MIT License

Copyright (c) 2026 cayden970207

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### pixel-water-and-25d-layers

Source: `github.com/cayden970207/pixel-water-and-25d-layers` at `d6106a27308fcb06f6b93765408a9f91769f115f`.

```
Dual License — pixel-water-and-25d-layers (Pixel Barista)

1. Visual Showcase Samples (`samples/`): CC0 1.0 Universal (Public Domain)
   https://creativecommons.org/publicdomain/zero/1.0/

2. Shaders, Templates, Scripts & Documentation (`shaders/`, `templates/`, `scripts/`, `references/`, `*.md`): MIT License

Copyright (c) 2026 cayden970207

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 8. Audio-dev pack sources (Unlicense; MIT)

The `audio-dev` pack adapts four agent-agnostic audio skill repositories, each pinned to the commit read on 2026-12-20. Every adapted file names its source in a header comment, and each adapted skill ships the full licence text of every source it uses as `NOTICE.md` beside its `SKILL.md` (Hark's `hark-skills.json` appends it to the skill's content). sonic-skills is public domain; it needs no notice and is credited anyway. `render-regression`, `sfz-instrument-build`, `music-model-colab-run` and `audio-licence-guard`, and their scripts, are pawstack's own.

| Source | Commit | Licence | pawstack files | Adapted | Not taken |
|---|---|---|---|---|---|
| `github.com/kunitoki/sonic-skills` | `8b6dcfe89030d7de9ba9d6afcc2d927fb11fe7fa` | Unlicense | `skills/audio-rt-safety` (SKILL.md, `references/realtime-violations.md`, `references/performance-patterns.md`), `skills/dsp-artifacts` (SKILL.md, `references/artifact-patterns.md`, `references/numerics-pitfalls.md`), `skills/webaudio-worklet-review` (SKILL.md, `references/webaudio-violations.md`), `skills/plugin-format-review` (SKILL.md, `references/vst3.md`, first part of `references/clap.md`, `references/au.md`) | Review steps and checklists condensed in pawstack wording; reference files copied with skill names changed to pawstack's | `juce-*`, `yup-*`, `game-audio-*`, `dsp-algorithm-guide`, `webaudio-guide`, the two explainer skills, the `bootstrap` installer, `backdrop.jpg` |
| `github.com/cwalo/audio-dsp-skills` | `f9adc736a3ccdcec386bb64256bd081f1bbc2c95` | MIT | `skills/dsp-verify` (SKILL.md, `scripts/dsp_harness.py`, `references/verification.md`) | Contract-first workflow and default gates condensed; `dsp_harness.py` modified: explicit UTF-8 encodings on four `open()` calls, `null` and `blocksize` fail on channel-count, length and sample-rate mismatches, `--flat` fails on silent or incoherent output, `gen blocks` rejects `--max-block` below 1, further input checks listed in its header; verification reference with the render-program pointer reworded | Other references (filters, dynamics, languages and render programs), evals, icons, plugin and marketplace manifests |
| `github.com/LX-Audiolabs/clap-ai-skills` | `8a3b57694378ab806703be484a8bd494c705c9d2` | MIT | second part of `skills/plugin-format-review/references/clap.md` | Build-and-validate workflow, lifecycle and thread notes, state round trip, validator failure table, condensed | Per-extension reference files, setup and bindings notes |
| `github.com/strangnet/audio-skills` | `24d961b418c9ad4a7e2c68fcd5d3b0be5bf02c6f` | MIT | `skills/plugin-format-review/references/parameters-and-state.md` | Parameter, versioned-state, preset and migration rules, condensed | Hardware-specific (MPC) rules, the `audio-dsp` and `audio-portable-core` skills, the JUCE and WebView skills, scripts, evals, examples |

Referenced, not bundled: the GPL and AGPL tools these skills name (pluginval, pedalboard, matchering, LMMS, Ardour and its MCP surface, JUCE under AGPL) are linked and run as separate programs only; their licences and sources are listed in `skills/audio-licence-guard/references/tool-licences.md`.

### sonic-skills (Unlicense)

```
This is free and unencumbered software released into the public domain.

Anyone is free to copy, modify, publish, use, compile, sell, or
distribute this software, either in source code form or as a compiled
binary, for any purpose, commercial or non-commercial, and by any
means.

In jurisdictions that recognize copyright laws, the author or authors
of this software dedicate any and all copyright interest in the
software to the public domain. We make this dedication for the benefit
of the public at large and to the detriment of our heirs and
successors. We intend this dedication to be an overt act of
relinquishment in perpetuity of all present and future rights to this
software under copyright law.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS BE LIABLE FOR ANY CLAIM, DAMAGES OR
OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR
OTHER DEALINGS IN THE SOFTWARE.

For more information, please refer to <https://unlicense.org>
```

### audio-dsp-skills (MIT)

```
MIT License

Copyright (c) 2026 cwalo

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### clap-ai-skills (MIT)

```
MIT License

Copyright (c) 2026 the authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### audio-skills (MIT)

```
MIT License

Copyright (c) 2026 Patrick Strang

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 9. Threejs-Awesome-Graphics-Agent-Skills (ideas credited, nothing copied)

`skills/game-lookdev/references/layer-attribution.md`, the motion round in `skills/game-lookdev/references/workflow.md` and the `flicker`, `attribute`, `ref` and `sunsky` subcommands of `skills/game-lookdev/scripts/lookdev_check.py` are pawstack's own wording and code. Their ideas come from `github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills` at `9384ecd3073733427b21748eb07d10b288142392` (skills `threejs-visual-validation`, `threejs-temporal-stability`, `threejs-reference-reading` and `threejs-lighting-and-gi`): per-layer isolation views, a symptom-to-layer table, single-sided clay sign-off, sub-pixel flicker sweeps, a camera-move suite, the sun-to-shade ratio and reading a reference before measuring. Ideas are not covered by copyright, so this is a courtesy credit, repeated in the skill's `NOTICE.md`. No sentence, table, threshold set, code, shader, script, example or asset is copied; the upstream `measure.py` (Pillow and NumPy) was neither copied nor run, and the subcommands are written from scratch on the skill's existing stdlib PNG reader.

Why nothing is copied: the repository's `LICENSE` says MIT, but its `package.json` declares `MIT AND GPL-3.0-only`, three bundled examples adapt GPL-3.0 projects (`wet-puddle-rain`, `deformable-sand`, `simulated-tearable-denim`), and its `source_materials/THIRD_PARTY_NOTICES.md` lists `rocksdanister/rain` (used by its window-rain shader) as "no license observed; treated as MIT", while that project's own `License.txt` grants CC BY-NC-SA 3.0, which forbids commercial use. Read on 2026-12-20. With licences that cannot be trusted file by file, pawstack takes no expression from it.

---

## 10. HyperFrames (Apache-2.0) and MengTo/Skills (MIT)

Two `media-qa` references are rewritten in pawstack's own words from the sources below; no code, script, asset or example output is copied. Each adapted file names its source on its first line, and `skills/media-qa/NOTICE.md` carries both licences in full with a statement of changes, as Apache-2.0 section 4 asks. HyperFrames ships no NOTICE file at the pinned commit.

| pawstack file | Upstream and commit | Adapted | Not taken |
|---|---|---|---|
| `skills/media-qa/references/motion-film.md` | `github.com/heygen-com/hyperframes` at `690fe87d7ec3e0944914eba558af1d8394d5d2d4`: `.agents/skills/motion-doctrine/SKILL.md`, `skills/hyperframes/references/motion.md` | The seam rules (one vector across a cut, cut mid-motion, carriers, the depth-axis scale sign), one dominant direction with the other vectors kept for meaning, the pause test, same-frame feedback, stillness before a separate payoff, timing and ease defaults, the beat grid | The `npx hyperframes` CLI, seam scripts and vector ledger, the house "LEFT" default and the rule that it supersedes other guidance, transition recipes, render-time blur, title recipes, the usage beacon |
| `skills/media-qa/references/cut-review.md`, `templates/cut-review.md` | `github.com/MengTo/Skills` at `b94a46da91b50358f961db38ad27c37ac10beb69`: `agent-skills/video-editing/review-video-scenes/SKILL.md`, `references/what-to-flag.md` | What may change before approval, the scene map, the listen-only and watch-only passes, confirmed / taste / needs-evidence, what to flag, timecoded decision rows with stable IDs, approval bound to one change and range, the after-edit check | The author's presenter, avatar, accent and tool rules, `scene_audit.py` and its tests, the review helper, the other 309 skills |

### HyperFrames

```
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to the Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by the Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding any notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   Copyright 2026 HeyGen, Inc.

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
```

### MengTo/Skills

```
MIT License

Copyright (c) 2026 Meng To

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 11. Blender asset-check sources (MIT)

The headless checks in `skills/blender-baku/scripts/` (`check_core.py`, `mesh_check.py`, `roundtrip_check.py`, `run_check.py`) and `references/asset-checks.md` are pawstack's own rewrite of checks from two projects, pinned to the commits read on 2026-12-20. Per check, the smaller and clearer approach of the two was kept and restructured: the bpy side only extracts plain lists, and every judgement runs in stdlib Python that tests drive without Blender. Each adapted file names its sources in its first lines, and `skills/blender-baku/NOTICE.md` carries both licences in full. `scripts/make_test_asset.py`, the round-trip vertex mapping, the `motion` warning, the report schema and the exit codes are pawstack's own. Nothing from either project runs at build or install, and neither project's MCP server, installer or plugin is used.

| Source | Commit | Licence | Adapted | Not taken |
|---|---|---|---|---|
| `github.com/EL4CTEO/blender-skills` | `164b01d081a3a45920402b527c0dddb4b02a3b14` | MIT (root `LICENSE`; `license: MIT` in every skill) | From `skills/blender-asset-qa/scripts/qa_check.py`: inconsistent winding by directed edges, inside-out closed parts by signed volume, non-manifold and open-boundary edges, zero-area faces, faces on empty or missing material slots, z-fighting and back-to-back faces by sampled points on coplanar triangles, floating and enclosed parts by contact and ray parity, UV overlap on a 128-cell raster, unweighted and over-influenced skinned vertices, negative and unapplied scale. From `skills/blender-export-pipelines/scripts/check_export.py`: meshes with no faces, a missing active UV map and non-finite UVs; export, reset to an empty factory scene, re-import and compare evaluated vertices per frame against a first-frame vertex mapping. From `skills/blender-game-optimization/scripts/mesh_stats.py`: per-object stats. From `skills/blender-core/scripts/run_in_blender.py`: a stdlib launcher that finds Blender and maps results to exit codes. From `shared/_bpyx.py`: the `1-24:4` frame syntax whose stride still samples the last frame | `.hermes-plugin` (always-on prompt text), lookdev, render, compositing and the other skills, `check_addon.py` and the add-on template (GPL default), the docs site and its OFL font, installers, the rest of `_bpyx.py`, texture-file and colour-space checks, platform budgets |
| `github.com/ifBars/blender-agent-studio` | `3f4fc0a26825806beee455b7831ca56b3b70f045` | MIT (root `LICENSE`; `"license": "MIT"` in the plugin manifest) | From `plugins/blender-agent-studio/skills/blender-asset-validation`: the gate, contextual-check and warning split and the timeout gate (`references/quality-gates.md`); non-finite vertices and transforms as a gate, zero-length edges and faces on empty material slots as warnings, skipping the glTF importer's `glTF_not_exported` helpers (`scripts/inspect_asset.py`); names, actions and frame ranges kept after re-import; evaluated per-frame sampling of explicit mesh targets (`scripts/inspect_motion.py`) | The MCP server (Bun), Rust runtime, live-viewport add-on, the network asset scripts (Pixabay, Poly Haven, Mixamo), render-evidence, likeness and reference-camera scripts and their tests, `diagnose_topology.py` (its zero-area and zero-length findings are folded into the mesh check), the docs site and its OFL font |

### blender-skills licence (MIT)

```
MIT License

Copyright (c) 2026 EL4CTEO

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### blender-agent-studio licence (MIT)

```
MIT License

Copyright (c) 2026 Bars

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 12. open-3d-skills (MIT)

Source: `github.com/Moh4696/open-3d-skills` at `abb53d2322de84e18c644c4fb43bbddd2cb6ca7e` (2026-11-30), folder `skills/frame-capture`. The repository root carries the licence below; the demo assets are generated in code and none are taken.

| pawstack file | Adapted | Not taken |
|---|---|---|
| `skills/media-qa/scripts/web_capture.py` | The virtual clock (page clocks, rAF queue, CSS animations and `<video>` seeked to virtual time), scroll keys with eased segments, pointer drift, the ready and settle pre-roll, the H.264 encoder settings, and the side-by-side or stacked comparison, merged into one CLI. pawstack added exit codes, `verify`, the capture manifest, `new Date()` on the virtual clock, videos resuming from their own position, failed clips kept apart from the last good one, and failures for static captures, page errors, unseekable videos, stalled seeks, identical before/after pairs and mixed rates. | `serve.py` (skill scripts never import networking modules; any Range-capable dev server does the job), Pillow labels and rounded panels (ffmpeg `drawtext` instead), the cached-Chromium search, the Lenis switch |
| `skills/media-qa/references/virtual-clock-capture.md` | Run steps, choreography, making a page recordable, browsers and fair-comparison rules, rewritten for pawstack | Delivery advice for social platforms; the other eight skills of the repository |

```
MIT License

Copyright (c) 2026 exploraX

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
