# Lifecycle hooks

Portable Python 3 (stdlib-only) hooks that move rules broken repeatedly under prose up to automated checks (`rules-table.md` E11–E15).

| Hook | Event | Matcher | Enforcer | Prevents |
|---|---|---|---|---|
| [guard-git.py](guard-git.py) | `PreToolUse` | `run_command` | E11 | `git add -A` / `git add .`, unapproved force-push to `main`/`master`, local paths or forbidden terms in commit commands |
| [check-wait-promise.py](check-wait-promise.py) | `Stop` | — | E12 | Promising *"wait N minutes and check back"* while `fullyIdle: true` and no timer was scheduled |
| [guard-shell.py](guard-shell.py) | `PreToolUse` | `run_command` | E13 | Windows PowerShell 5.1 `&&`/`||` chaining, multi-line/nested-quote `python -c`, calling missing `rg` |
| [check-rule-budget.py](check-rule-budget.py) | `SessionStart` | — | E15 | Always-on rule files silently truncating past harness byte caps (default warn `20 KB`, cap `24 KB`) |

## Adopting

**Antigravity.** Copy `hooks/` into your customization root (e.g. `.agents/hooks/` or `~/.gemini/config/hooks/`), place `hooks.json` in the customization root, and adjust relative paths if `hooks.json` sits one level above the scripts (e.g. `python ./hooks/guard-git.py`).

**Claude Code / other harnesses.** Wire the same Python scripts to the harness's `PreToolUse` (`Bash`) and `Stop` / `SessionStart` events; `_common.py` accepts both `toolCall.args.CommandLine` and `tool_input.command`.

## Safety invariants (E14)

- **Bounded stdin, never hang:** `_common.py` checks `isatty()` and caps stdin reads at 1 MiB so open-pipe shells never deadlock.
- **Fail open on malformed input:** Empty or non-JSON stdin returns `{}` or `{"decision": "allow"}` with exit code `0`.
- **Optional config via env vars:**
  - `PAWSTACK_FORBIDDEN_TERMS` — comma-separated extra terms blocked in `git commit` commands (kept out of the public repo).
  - `PAWSTACK_RULE_WARN_BYTES` / `PAWSTACK_RULE_CAP_BYTES` — override rule budget thresholds (`20000` / `24000`).
  - `PAWSTACK_SHELL` — override shell detection (`powershell5` or `posix`).

## Testing

```sh
python -m unittest discover -s hooks -v
```
