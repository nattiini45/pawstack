# Third-party notices

Parts of this repository adapt ideas, wording, workflows and code from three MIT-licensed projects: **pstack** (Lauren Tan), **gstack** (Garry Tan) and **z-stack** (duola). Each adapted file carries a pointer to this notice. All three upstream licences are preserved verbatim below.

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
