# Hooks

Mechanical enforcers for rules that kept breaking with only prose behind them (CONTRIBUTING rule 3). Each check names the failure it answers. The counts come from the session audit in `proposals/claude-code-desktop-212-sessions.md`; each count here is the narrow failure the rule catches, so it is lower than the ledger's theme count. Node 18+ only, with no dependencies. Every check fails open: a missing `gh`, no network or a parse error lets the call through.

Proposed, not installed. Nothing here is active on any machine until the owner wires it up as described below.

## Claude Code hooks (`claude-code/`)

One entry script, `pawstack-hook.mjs`, handles four events. The rules are pure functions in `rules.mjs`.

Claude Code's PreToolUse has no warn-only output. The script therefore uses **deny** for mechanical rules, where the reason is shown to the agent. It uses **ask** for calls the owner decides, where the owner sees a prompt. Stop blocks once (`stop_hook_active` prevents a loop).

| Rule | Event / tool | Verdict | Failure it answers (sessions) | False positives |
|---|---|---|---|---|
| `shell-mismatch` | Pre / Bash | deny | PowerShell or cmd syntax sent to Bash (36 sessions, 107 parse errors) | A cmdlet name outside quotes in a POSIX command (rare) |
| `inline-script` | Pre / Bash, PowerShell (`<<` heredocs fed to an interpreter; not PowerShell here-strings) | deny | Heredoc Python or Node scripts breaking on quoting (12+ sessions) | Scripts over 40 lines that would have worked |
| `windows-tmp` | Pre / Read, Write, Edit | deny | `/tmp` paths that a Windows program cannot see (9+ sessions) | None seen |
| `bounded-wait` | Pre / background shell | deny | An 87 h wait loop, 2,143 stuck adb clients, `tail -f` that never ended (10+ sessions) | A background loop whose stop the regex cannot see (`timeout`, `SECONDS`, a counter and `-ge N` pass) |
| `no-bypass` | Pre / shell | deny | `--admin` fallbacks, `--no-verify`, signing switched off, force-push, all baked into scripts | None (`--force-with-lease` passes) |
| `ci-spend` | Pre / shell | deny | Empty commits pushed to retrigger a review bot, rerunning all paid CI (4 sessions) | None seen |
| `no-push-default` | Pre / shell | ask | Direct push to a protected `main`; a push that auto-deployed before the owner was ready | Repos that commit to main by design: add `.pawstack/allow-default-push` |
| `merged-pr` | Pre / `git push` | deny | Commits pushed to a PR that had already merged or closed (7 sessions); checked per pushed branch | A reused branch name |
| `one-push-per-round` | Pre / `git push` | ask | Fix pushes while the last round's checks still ran (25+ rounds in 3 sessions) | A slow optional check (the owner approves) |
| `merge-pin`, `merge-go` | Pre / `gh pr merge` | deny / ask | Merges not pinned to the verified head; auto-merge armed without a go | None seen |
| `repo-private` | Pre / `gh repo` | deny | "No repo should ever be public", restated in briefs | Going public, which is the owner's call |
| `public-text` | Pre / `gh pr\|issue\|release\|api` | deny | Private facts, local paths and a private email in PR bodies, changelogs and repo settings (4 sessions) | Grows with the term list. Keep it curated |
| `pr-title` | Pre / `gh pr create\|edit` | deny | PR titles failing the repo's Conventional Commits check (6 sessions) | Only runs where the repo has a title workflow |
| `worktree-place` | Pre / shell | deny | Nine worktrees at a drive root; a `node_modules` junction emptied the main checkout twice | A drive-root folder the owner wants |
| `db-change` | Pre / MCP SQL, `supabase` CLI | deny / ask | Schema applied through the connector and never committed, so drift reappeared "since weeks" (14 sessions) | Keywords inside dollar-quoted bodies |
| `subagent-model`, `fan-out` | Pre / Agent, Workflow | deny / ask | Subagents inheriting the session model; weekly limits hit 9+ times (30+ sessions restated the model) | Profiles with a pinned `model:` pass. A Workflow passes if `model:` appears anywhere in its script |
| stop-check | Stop | block once | Leftover background tasks, uncommitted edits found by the next session (8 sessions), unpushed commits | Deliberate WIP: the agent names it and stops |
| session context | SessionStart | context | Work built on a stale local main (16+ sessions, one full redo); questions asked again after compaction | None (one fetch, 15 s cap) |

Install for Claude Code:
1. Clone pawstack and set `PAWSTACK` to the clone's path in your shell profile.
2. Merge `claude-code/settings.example.json` into `~/.claude/settings.json` (user) or `.claude/settings.json` (project).
3. Optional per-repo files in `.pawstack/`:
   - `private-terms`: one term per line, `re:` for a regex.
   - `allow-default-push`: an empty file.
   - `worktree-root`: a path relative to the repo.
   - `identity`: `Name <email>`.
   - `ci-local`: one command.
   - `wrong-names`: one misspelling per line.
4. A user-wide term list goes in `~/.pawstack/private-terms`.

Environment variables: `PAWSTACK_FANOUT_LIMIT` (default 10, as in worker.md item 7; the owner is asked each time the session's agent count passes a multiple of it). `PAWSTACK_ALLOW_DEFAULT_PUSH` and `PAWSTACK_SKIP_CI_LOCAL` are for the owner's own shell only.

## Git hooks (`git/`)

These install machine-wide, so clones an agent makes get them too: `git config --global core.hooksPath "$PAWSTACK/hooks/git"`. That setting replaces per-repo hooks, so first check that no repo you use relies on its own (husky, lefthook, or Git LFS, whose `pre-push` uploads the large files). In those repos, call these scripts from the repo's hook instead; for LFS, keep `git lfs pre-push "$@"` in that hook, and do not run `git lfs install` while the global path points here.

- **pre-commit** blocks:
  - staged `.env*` files (except `.example`, `.sample`, `.template`, `.dist`) and `.claude/settings.local.json`;
  - an author or committer that is not `.pawstack/identity` (or `PAWSTACK_GIT_IDENTITY`). This catches identity drift at the first bad commit, not at push time;
  - a staged `package-lock.json` written under a different Node major than CI pins;
  - local user paths, private terms and known misspellings in added lines.
- **pre-push** blocks:
  - pushes to `main` or `master` (unless `.pawstack/allow-default-push` exists);
  - the same leak scan over the lines of commits no remote has yet (a merge of main brings in other people's commits; those are skipped);
  - those commits with the wrong author;
  - a failing `.pawstack/ci-local` gate (the repo's own CI-equivalent command), so a push is never the first run of CI's checks.

## Tests

`node --test hooks/test/hooks.test.mjs`. It covers every rule above. It also runs the entry script end to end, and runs the pre-commit hook in a throwaway repo.
