---
name: workspace-preflight
description: "Load before terminal, file or git work in an unfamiliar repo, after a pickup, or when paths/cwd keep failing."
---

# Workspace preflight

1. Read `pwd`, `git rev-parse --show-toplevel`, current branch and `git status --short` before editing. For worktrees, read `git worktree list`; never assume the main checkout is the active one.
2. Verify every input path exists. If it does not, search for the file or list the directory; do not retry the same path or guess a replacement.
3. On Windows, name the shell you are actually in. Bash builtins may use `/c/...`; native programs (`git`, `node`, `python`, Gradle, adb) need `C:/...`. Normalize build environment variables with the host converter when the build tool requires it. Invoke scripts with an explicit interpreter; make server-facing Git noninteractive and disable credential-helper UI in agent runs.
4. Use the tool's background flag for long builds/tests, with a completion notification or explicit wait. A shell `&` is not a background job the tool can track.
5. After a path, encoding or cwd failure, fix the environment before re-running the work. A second identical command is not a diagnosis.
6. Before patching, re-read the current file and make `old_string` unique. A stale or ambiguous patch is a signal to re-read, not to retry.
7. Scope author, committer, token and MCP identity per tool and remote. Test one target and one non-target remote; never share an admin credential with a worker.

**Prevents:** repeated file-not-found errors, patches against stale text, Windows path conversion failures, and untracked background jobs.

**Reply:** workspace, branch, paths verified, shell/path convention, background jobs started, anything still unverified.
