---
name: game-audit
description: Load to audit a game against 308 craft terms. HAVE/PARTIAL/MISSING with file:line evidence, then a phased plan with switches, costs and checks.
pack: game-and-media
---
<!-- Adapted from z-stack (MIT), github.com/duolahypercho/z-stack at 61d2853, plugins/z-stack/skills/game-audit. Licence notice: THIRD_PARTY.md at the repo root. -->
# Game audit

Grade the game against the craft with evidence, then plan the fixes. **Full audit** ("what is my game missing") or **focused audit** of one complaint ("feels floaty", "stutters"). Read-only until the owner asks for changes.

The vocabulary is the `game-terms` glossary, `../game-terms/references/glossary.md` (308 audit terms in 19 sections, each with a meaning, a check, aliases and a demo link). Beside this file: `references/full-audit.md` (each step in detail), `references/auditor-brief.md` (brief per track, grep stems), `references/plan-template.md`, `scripts/audit_tally.py`.

## Full audit
1. **Rules first**: house rules (frame budget, quality bars, flag convention, owner priorities); uncommitted work and its owner.
2. **Map the code**: where each system lives, how features switch, the mode players launch.
3. **Five read-only tracks** (Feel, Play and interface, Systems, Performance and nature, Image), one brief each, parallel where the host allows (`fanout-and-swarm`). Skip a track that cannot apply and say why.
4. **`GAME-AUDIT.md`**, uncommitted: one `| term | status | evidence | opportunity |` table per section. Status: `HAVE`, `HAVE (off)`, `PARTIAL`, `MISSING`, `N/A`, plus `+ bug`. Evidence: file:line, a flag, or "none found".
5. **Verify** every bug and headline by opening the cited lines; a subagent's grade is a lead.
6. **Count, never estimate**: `python3 scripts/audit_tally.py GAME-AUDIT.md --write`. Exit 1: unknown status, graded row without evidence, no graded rows, or skipped terms (`--require-all`).
7. **Triage** each PARTIAL/MISSING row: Build, Reframe, or Leave out with a reason. Never drop one silently.
8. **`GAME-IMPROVEMENT-PLAN.md`** from the template: Phase 0 bugs and measurements, then lanes; each item has a switch, check and size.

## Focused audit (one complaint)
1. Quote the complaint and run `python3 ../game-terms/scripts/game_terms.py --symptom "<complaint>"`; it returns the likely terms and how to tell them apart. Read 3-8 of those terms.
2. Grep the usual spellings, read hits, grade each term yourself.
3. Rank causes; one line each: why it fits, where it lives, the check that proves the fix.
4. Return a ready-to-run prompt: terms, starting values, kill switch, check. No files unless asked.

## Rules
- Evidence or it did not happen: PARTIAL over a guessed HAVE, or when only an unlaunched mode has it.
- Code reading is not a visual or feel verdict: look items close with real-build before/after and the owner's pick (`look-change`), runtime items with p50/p95 on the bench path (`game-headless-qa`).
- House rules outrank the vocabulary; tune before adding. New features get a kill switch, cost and check.
- Describe techniques neutrally, never "make it like <title>".

**Reply:** tally totals, five headline findings with evidence, phases one line each, exclusions, owner decisions, both file paths, nothing committed.
