<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# The brief
Every brief carries: the goal in the owner's words; a done check that can fail; the proof to bring back; what the user sees in the shipped build; known facts (what already runs for this job included: services, connectors, accounts), each marked "read at <SHA or date>" or "suspect, verify"; base branch and head read now, and a first step that proves the worker's HEAD contains it; out of scope; where the check runs. The bar in the brief is the whole bar. A steer to a running thread names the instruction it replaces and is acknowledged before work continues. Models: point to the single model table, never copy ids; it maps each role (explore, build, verify, review, judge) to model and effort.

*Prevents: a brief without scope let an agent widen a UI change. The owner: "It should. NOT. expand the chatbox".*
