---
name: commit
description: "Load when the owner says commit, commit and push, or commit and PR."
---
# Commit
1. `git status`: sort every entry into this change, earlier work that belongs with it, and local-only. Ask only about the unclear ones.
2. Branch: the PR's own branch, or a new one off a base read now. Never commit to local main.
3. Stage by name. Scan the staged diff for names, paths, devices and secret values.
4. Message in the repo's style (read AGENTS.md or CONTRIBUTING.md, else recent log). Author nattiini45.
5. Push and PR only when asked; then run CI's checks locally first, PR against the owner's fork, title in the repo's PR-title style.
6. Read back: `git log -1`, `git status`, the PR's base and head.

**Reply:** commit hash and subject, what was left out and why, push/PR state read back.
