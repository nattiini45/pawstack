---
name: harness-audit
description: Load before changing an adapter, hook or harness. Evidence checklists for long commands, compaction, context cost and orphan cleanup.
---
<!-- AUTO-GENERATED from skills/harness-audit/SKILL.md — do not edit directly -->
<!-- pawstack's own wording; adapted from mcode-stack (MIT), github.com/MiniMax-AI/mcode-stack at 0db1b4f, stacks/ronny. Licence notice: NOTICE.md in this skill's folder. -->
# Harness audit
A harness change fails quietly: a hook that never fires after compaction, a background task nobody stops, a per-turn block that breaks the prompt cache. Audit the harness you touch before the change merges, with the four checklists in `references/checklists.md`.

1. **Scope.** Name the adapters touched (`adapters/<id>/manifest.json`, `quirks.md`, shims under `hooks/shims/`) and the ones not touched. A shared change in `hooks/core/` or the build script touches every adapter: audit each one or say which you left out.
2. **Pick the lists.** Shell, background or wait behaviour: Long commands. `PreCompact`, session start, memory or hand-off: Compaction and long sessions. Always-on text, skill list, tool definitions, per-turn injections: Context cost. Hooks, install targets, ledgers or uninstall: Orphan cleanup. A new harness gets all four.
3. **Answer every item with evidence:** file and line, manifest key, or a command you ran. No evidence: `unknown`, never a guess. Host behaviour pawstack cannot see (the host's cache lifetime, its compaction trigger) is `unknown` with the doc or test that would settle it.
4. **Measure, don't estimate.** From the pawstack checkout root: static figures before and after from `python -B ./scripts/check_budgets.py`: always-on bytes, frontmatter totals and heaviest skill-body bytes (report shipped-reference size changes separately). On a fresh checkout run `python -B ./scripts/build.py --host all --pack all` (no `--write-repo-files`, so stale committed Devin files stay visible), then `--check` for drift; install old and new versions with `python -B ./scripts/install.py --host <id> --pack <p> --target-dir <scratch>` and compare ledger paths with the bundle (`--status` checks ledger health only). When the base lacks the host, note no prior host budget or upgrade baseline exists, install into an empty scratch target, compare its ledger with the bundle, reinstall to check idempotence, and verify `--uninstall`. Runtime request parts need a host trace; write `unknown` without one.
5. **Behaviour tests where the host runs:** start a long command, then other work (does it hang?); move it to the background (one process or two?); stop the agent (does the task stop?); compact before reading a finished result (is it still surfaced?). Not run: say so and why.
6. **Fix or file.** A `fail` on a touched adapter is fixed in the same change with a red-first test in `hooks/tests/`; one on an untouched adapter is reported, not fixed in passing.

**Reply:** adapters covered and not covered; per list a table of item, pass, fail or `unknown`, evidence; behaviour tests run or skipped; budget numbers before and after; top three fixes.
