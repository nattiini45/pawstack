---
name: game-loop-lens
description: Audit a game's core loop, pacing and retention hooks. Genre filters, file:line evidence and anti-dark-pattern rules.
triggers:
  - user
---
<!-- AUTO-GENERATED from skills/game-loop-lens/SKILL.md — do not edit directly -->
# Game loop lens
Read-only until the owner asks to build. Audit a game's core loop, retention hooks and pacing against 20 classic mechanics, keeping only what fits the genre and ethics bar. Complements `game-audit` (technical craft and rendering).

## 1. Genre and ethics filter
Before grading, state the game's genre, pacing (turn-based vs. real-time, solo vs. competitive PvP), and monetization stance. Mark clashes `N/A` up front with a one-line reason (e.g. twitch timing or shrinking zones in turn-based board games, strict RPS counters in blind PvP, spatial Metroidvania gates in arena games).

## 2. Grade with evidence
Inspect the live code and grade each applicable group `HAVE`, `PARTIAL`, `MISSING` or `N/A` with `file:line` evidence (never guess `HAVE`; mark `PARTIAL` when only one mode or character has it):
1. **Decisions and stakes**: visible risk vs. safe route before commitment; press-your-luck banking where a slip stings; one scarce resource with two competing uses (earned by active play, not free waiting); non-trivial counters or colliding systemic rules.
2. **Pacing and momentum**: escalating combo/streak feedback (visual + pitch); telegraphed danger (wind-up, fast strike, punishable recovery); rare earned power spikes with a clear end warning; tension-and-release breathing room; converging endgame pressure.
3. **Retry and mastery loop**: honest "so close" progress bar + personal-best marker directly above retry on defeat (never faked); `< 1 s` single-tap retry with no menus, confirms or unskippable death screens; personal-best ghost pace (never only an unreachable world record); skill-gated shortcuts or multi-use progression tools.
4. **Variety and progression**: pick-one-of-three behavioural upgrades (not flat +5% bumps); multiplicative tag synergies; fair comeback chances that fade as the gap closes (never hidden leader nerfs); rare free-only surprise rewards with a pity floor (never sold for real money).
5. **Real-time only** (`N/A` for turn-based): small perfect-timing window (80–120 ms) with an unmistakable cue while normal timing still succeeds.

## 3. Triage
Split `MISSING` and `PARTIAL` findings into:
- **Low-risk UI/loop wins**: no rules or balance changes (e.g. defeat progress bar, sub-second retry, personal-best pace).
- **Rules or mode candidates**: touches core rules, balance, economy or a new mode (note balance/migration cost).

## Rules
- Evidence or label: cite `file:line` or state "none found".
- Never recommend paid randomised rewards, faked near-misses, or invisible rubber-banding.
- Pair visible UI changes with `look-change` and rendering/craft audits with `game-audit`.

**Reply:** genre and constraints, compact status table with `file:line` evidence, top 3–5 ranked gaps (low-risk vs. rules/mode), explicit `N/A` exclusions, nothing edited.
