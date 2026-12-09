# Hooks

Zero-dependency Node.js (>= 20) guards enforcing the mechanical rules in [rules-table.md](../rules-table.md).

| Script | Hook point | Enforces | Failure prevented |
|---|---|---|---|
| `pre-commit-guard.mjs` | Git `pre-commit` | E2, E9, E11 | Wrong commit author, local paths/private IPs/secrets, `.agents/`/`.work/`/`.qa/`/oversized files, Python `open()`/`read_text()`/`write_text()` missing `encoding=` (Windows `cp1252` crash) |
| `pre-push-gate.mjs` | Git `pre-push` | E2, E12 | Direct pushes to `main`/`master`, wrong-remote pushes in dual-repo checkouts, bad commit author or leaked paths in commit messages/branch names |
| `pre-tool-shell-guard.mjs` | Agent `PreToolUse` (shell) | E13 | `git add -A`/`.`, `git reset --hard`, `git clean -f`, `git push --force`, PowerShell 5.1 `&&`/`||` and bare `curl` alias failures, printing `.env.local` or service-account JSON |

## Wiring Git hooks

Point a repo's `.husky/` or `.git/hooks/` at your local copy of `pawstack/hooks/`:

```sh
# .git/hooks/pre-commit (or .husky/pre-commit)
node /path/to/pawstack/hooks/pre-commit-guard.mjs
```

```sh
# .git/hooks/pre-push (or .husky/pre-push)
node /path/to/pawstack/hooks/pre-push-gate.mjs "$@"
```

To enforce a single allowed remote in dual-remote checkouts, set:

```sh
git config pawstack.allowedRemote origin
```

or place the allowed remote name/URL fragment in `.pawstack-remote` at the repo root.

## Wiring the PreToolUse shell guard

In harnesses supporting `PreToolUse` hooks (such as Claude Code `.claude/settings.json`), hook shell/Bash tool calls into `pre-tool-shell-guard.mjs`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "node /path/to/pawstack/hooks/pre-tool-shell-guard.mjs"
          }
        ]
      }
    ]
  }
}
```

It reads JSON (`tool_input.command` or `command`) from `stdin` and exits `2` with an actionable reason on `stderr` when blocked. You can also test a command directly:

```sh
node hooks/pre-tool-shell-guard.mjs --cmd "npm test && npm run build" --platform win32
```

## Running the test suite

```sh
node --test hooks/test-hooks.mjs
```

## Escape hatches

- `PAWSTACK_SKIP_HOOKS=1` — bypass `pre-commit-guard.mjs` or `pre-push-gate.mjs` for an exceptional run.
- `PAWSTACK_ALLOW_MAIN_PUSH=1` — allow pushing directly to `main`/`master` in `pre-push-gate.mjs`.
- `PAWSTACK_ALLOW_ANY_AUTHOR=1` — skip the `nattiini45` author/committer check (or set `PAWSTACK_REQUIRED_AUTHOR`).
- `PAWSTACK_PRIVACY_TERMS=/path/to/terms.txt` — optional newline-separated list of private terms (`#` comments ignored).
- `PAWSTACK_MAX_FILE_BYTES` — override the 5 MB staged file limit.
- Inline `pawstack-allow` comment — exempt an intentional test fixture or example line from privacy/UTF-8 checks.
