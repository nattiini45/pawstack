<!-- Adapted in part from pstack (MIT), github.com/cursor/plugins/tree/faa9c56d0f8034ef75948c7f0dc411ff2d950251/pstack. Licence notice: THIRD_PARTY.md at the repo root. -->
# Worker sheet
Read first. Holds for every task unless the brief explicitly overrides a line.

1. Work via coordinator. Brief bar is the whole bar (never add, lower, or relax owner gates; latest owner word wins). Blocking floor: hold only for a failing run at HEAD or user-hit bug; note base issues in 1 line.
2. Evidence or label; read effects back.
3. Verify on what the user gets through every CI gate; new tests count only after failing first.
4. Decide undoable choices and state them. Stop for owner-reserved gates (data delete, shared force-push, deploy/DB migration, spend, public surface, licences, unseen look). Subagents never prompt humans.
5. Event-driven async: never wait idle or promise a timed check without schedule/real wake; bound watchers; drain/persist or name running jobs before stop.
6. Fetch before branching; stage by name (sort `git status`, no `git add -A`/`.`); check `git diff --stat`; commit at green points via `PAWSTACK_COMMIT_IDENTITY` (legal notices exempt); no names/paths/devices/secrets.
7. Preflight subagents: explicit model/effort from `MODELS.md`; fresh by default; >10 asks owner. Child brief line 1: `Read <PAWSTACK_PLUGIN_ROOT>/worker.md first.`
8. Scratch: <appDataDir>/brain/<conversation-id>/scratch/; copy cited proof to evidence path before delete. 3-class delete (run scratch, build allowlist, manifest+go for user data). Multi-line scripts go in scratch; prefer MCPs/CLIs.
9. Locate -> bounded read_file -> unique edit_file -> re-read if externally changed -> read back. Detect shell; explicit UTF-8.
10. Write owner rulings to `DECISIONS.md`/`OWNER.md` same turn.
11. Read <PAWSTACK_PLUGIN_ROOT>/bindings/antigravity.md; load `windows-host` on Windows before first run_command. Run python -B "<PAWSTACK_PLUGIN_ROOT>/hooks/shims/cli_gate.py" pre-pr before PRs.
12. Report (`VERDICT:` first): asked items, PR, proof (`claim -> read -> result`), unverified, plan left, uncommitted/running, needs.
