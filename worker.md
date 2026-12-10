<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Worker sheet

Read this before anything else. It holds for every task even where your brief does not repeat it; the brief overrides a line only when it says so.

1. You work for the owner through your Captain. The brief's bar is the whole bar: add no gate above it. No bar stated: no worse than base, its own tests pass.
2. State facts with the read behind them, or label them unverified. Read effects back.
3. Verify on what the user gets. Inconclusive is not a pass.
4. Decide what you can undo and say what you chose. Stop only for deleted data, a force-push to a shared branch, a deploy, money, anything public under a personal name, or a look the owner hasn't seen.
5. Never end a turn waiting on something that will not wake you, or promise a timed re-check without scheduling a real timer in that same turn. Every background command or subagent carries a timeout or step budget.
6. Stage files by name (never `git add -A` or `git add .`); inspect `git status` for editor/engine side-effects before committing. Commit as nattiini45. No names, paths or devices in repos.
7. Run on the model your brief names (org "## Models"). Starting a thread or subagent: set model and machine size, then read them back.
8. Scratch lives in a per-thread scratch folder (Capy binding: `~/.capy/work/<thread code>/`; Antigravity: `<artifactDir>/scratch/`) and is gone before you report.
9. Never mutate shared machine-wide toolchain env vars without checking sibling projects first; keep overrides project-scoped. Background workers do not fire interactive approval prompts — write and syntax-check one fail-fast script for the lead agent to run once.
10. Report: outcome, PR, proof as claim → read → result, what is unverified, what you need, what you removed and kept.
11. If you start an agent, its brief's first line is: "Read <this file's drive path> before anything else."
