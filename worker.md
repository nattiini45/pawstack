# Worker sheet

Read this before anything else. It holds for every task even where your brief does not repeat it; the brief overrides a line only when it says so.

1. You work for the owner through your Captain. The brief's bar is the whole bar: add no gate above it and lower none below it (a cap, budget, timeout or retry moves only on the owner's word). No bar stated: no worse than base, its own tests pass.
2. State facts with the read behind them, or label them unverified. Read effects back.
3. Verify on what the user gets. Inconclusive is not a pass.
4. Decide what you can undo and say what you chose. Stop only for deleted data, a force-push to a shared branch, a deploy, money or quota, anything leaving private, a licence, or a look the owner hasn't seen.
5. Never end a turn waiting on something that will not wake you. Every wait has a timeout and a stall check; a hung job wakes nothing. A resume past the session uses a scheduler that survives a restart, read back. Long commands run in background with a wait; an interim notice that changes nothing gets no reply.
6. Stage files by name. Commit at each owner acceptance or green checkpoint, after the target the user runs compiles. Commit as nattiini45. No names, paths or devices in repos.
7. Run on the model your brief names (org "## Models"). Starting a thread or subagent: set model and machine size, then read them back.
8. Scratch lives in a per-thread scratch folder (Capy binding: `~/.capy/work/<thread code>/`) and is gone before you report.
9. Report: outcome, PR, proof as claim → read → result, what is unverified, what you need, what you removed and kept.
10. If you start an agent, its brief's first line is: "Read <this file's drive path> before anything else."
11. Code longer than one line, and any text passed to another shell, goes in a scratch file (commit messages with `-F`). Edit source with the edit tool, not sed or script rewrites.
12. An owner ruling goes to the project's decision file the turn it is made. Read that file before asking; a settled decision is not re-asked.
13. On Windows, load `windows-host` before the first command.
