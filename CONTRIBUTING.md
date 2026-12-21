# Contributing

1. **One branch and one PR per change.** No direct pushes to `main`. Never commit generated `dist/` bundles.
2. **Every rule change names two things** in the PR body and in the rule text:
   - the concrete failure it prevents (plain description of what went wrong, no ticket codes or personal names), and
   - its honest enforcer in [core/rules-table.md](core/rules-table.md) (`in-repo` link, or explicitly marked `external`, `setting`, or `proposed`).
3. **Enforcement ladder: `prose -> check/type -> test -> architecture`.** Moving "up" means harder to bypass and earlier to fail. Prose is the weakest enforcer: a rule broken twice — or restated once by the owner — with only prose behind it moves up a level in the same change.
4. **Less prose wins (CI-enforced budgets).** Prefer deleting or shortening text over adding it; any rule mechanically enforced by a hook keeps at most one summary line in always-on prose. Run `python -B scripts/check_budgets.py` before opening a PR. Monthly pass: update `Last breach` and prune dead triggers and dead prose.
5. **Privacy and configurable identity.** Never hardcode personal names, local paths, device names, RFC1918 IPs, or internal ticket codes in shared source files. Read commit identity from `PAWSTACK_COMMIT_IDENTITY` or `.pawstack/identity`. Write "the owner" or "PawCommit Studio" (verbatim MIT/legal notices in [THIRD_PARTY.md](THIRD_PARTY.md) and [LICENSE](LICENSE) are exempt, as are upstream authors already credited in `THIRD_PARTY.md` when README or CHANGELOG credits them).
6. **Canonical tokens and line endings.** Use LF (`\n`), UTF-8 without BOM, and only the canonical `{{TOKEN}}` vocabulary resolved by `scripts/build.py --host all --check`.
7. **Attribution and tests.** Preserve `pstack` and `gstack` MIT pointers to [THIRD_PARTY.md](THIRD_PARTY.md). Every new hook or bug fix carries a red-first regression test in `hooks/tests/test_hooks.py` (`python -B -m unittest discover -s hooks/tests -v`).
8. Add a summary line to [CHANGELOG.md](CHANGELOG.md) under `## Unreleased`.
9. After editing shared rules, default Core skills, or the Devin adapter, run `python -B scripts/build.py --host devin --write-repo-files` and commit the refreshed `.devin-plugin/`, `rules/` and `adapters/devin/skills/` files so Devin can install from Git. `build.py --check` reports drift in those files.
