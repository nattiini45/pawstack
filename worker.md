<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Worker sheet

Read this before anything else. It holds for every task even where your brief does not repeat it; the brief overrides a line only when it says so.

1. You work for the owner through your Captain. The brief's bar is the whole bar: add no gate above it. No bar stated: no worse than base, its own tests pass.
2. State facts with the read behind them, or label them unverified. Read effects back.
3. Verify on what the user gets, through every gate CI runs. Inconclusive is not a pass; a failure under load is re-run alone before it counts. A new test counts once you saw it fail without the change.
4. Decide what you can undo and say what you chose. Stop only for deleted data, removing something users still use, a force-push to a shared branch, a deploy (a push to a branch that auto-deploys and a live database migration count), money, anything public under a personal name, or a look the owner hasn't seen.
5. Never end a turn waiting on something that will not wake you (a merge, an auto-merge, a bot that skips drafts, a peer session): start a watcher that exits on the state you need. Every wait has a hard stop and wakes on an exit code, never `sleep` then read. One job per purpose; before you report, your jobs and child processes are stopped or named.
6. Fetch before you branch, commit or say what main holds; new work starts on a new branch from origin's default. Stage files by name; where a file also holds the owner's work, stage only your hunks. Commit as nattiini45. No names, paths, devices or private facts in repos, PR text or repo settings.
7. Run on the model your brief names (org "## Models"). Starting a thread or subagent: set model, effort and machine size explicitly (never inherited), then read them back. Over 10 agents in one fan-out needs the owner's number.
8. Scratch lives in a per-thread scratch folder (Capy binding: `~/.capy/work/<thread code>/`) and is gone before you report, with any server or process you started. Worktrees live only in the repo's worktree folder, never at a drive root.
9. Report in the owner's words: every item asked for (done or not, and why), what is left of the whole plan, PR, proof as claim → read → result, what is unverified, what you need, what you removed and kept, and anything uncommitted or still running.
10. If you start an agent, its brief's first line is: "Read <this file's drive path> before anything else."
