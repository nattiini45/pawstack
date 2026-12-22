# pawstack

Failure-driven working rules, on-demand playbooks, and zero-dependency Python 3.10+ enforcement hooks for AI coding agents working for one owner across **twelve harnesses**: **Codex**, **Devin**, **Capy.ai**, **Antigravity**, **Hermes**, **Claude Code**, **Qoder**, **ZCode**, **WorkBuddy AI**, **MiniMax Code (MCode)**, **Hark**, and **Vibe Code**.

Single canonical source (`core/`, `skills/`, `hooks/`, `adapters/`, `templates/`, `packs.json`) compiled into lean, token-budgeted per-harness bundles under gitignored `dist/<harness>/`. Harnesses are discovered from `adapters/*/manifest.json`; adding one never requires editing `scripts/`.

Pawstack is heavily modeled after pstack by Lauren Tan (poteto), adapting and extending its engineering philosophy for multiple AI coding agents. It also incorporates ideas and workflows from gstack and z-stack. See [Third-party notices](THIRD_PARTY.md) for attribution and licenses.

## Failure classes answered

| Failure class | Answered by |
|---|---|
| Unverified claims, stale audits, unproved "flaky", silent skips | [core/contracts/evidence-or-label.md](core/contracts/evidence-or-label.md) |
| Stand-in "done", mocked defaults, tablet-only mobile checks, zero-run-green | [core/contracts/done-means-users-path.md](core/contracts/done-means-users-path.md), [scripts/gate_diff.py](scripts/gate_diff.py) |
| Unseen UI/audio changes, GIF/compressed previews, oscillating visual loops | [core/contracts/looks-and-sound.md](core/contracts/looks-and-sound.md), [skills/look-change/SKILL.md](skills/look-change/SKILL.md) |
| Acting on remarks/questions/Retry as a go, unquoted spend, permission drift | [core/contracts/ask-ladder.md](core/contracts/ask-ladder.md), [skills/decision-lock/SKILL.md](skills/decision-lock/SKILL.md) |
| Unscoped briefs, drift, missing caps, unreadable reports | [core/contracts/the-brief.md](core/contracts/the-brief.md) |
| Secret leaks in chat/repos/PRs, prompt injection from untrusted inputs | [core/contracts/security-and-secrets.md](core/contracts/security-and-secrets.md), [hooks/core/guard_privacy.py](hooks/core/guard_privacy.py) |
| Destructive shell commands, out-of-scope edits, bulk `git add`, CI burn, PS 5.1/UTF-8 traps, unwakened waits, 24 KB rule truncation | [core/worker.md](core/worker.md), [core/rules-table.md](core/rules-table.md), [hooks/README.md](hooks/README.md) |

## Repository layout

- `core/` — Always-on source: 6 contracts (`core/contracts/*.md`), 12-item `core/worker.md`, canonical rule registry (`core/rules-table.md` `E1`–`E30` + `D2`, plus one row per file in `core/rules.d/`), `core/session-start.md` (the session-start line), and `core/models.example.md`.
- `packs.json` & `skills/<name>/SKILL.md` — on-demand playbooks in packs and named profiles (`dev`, `game`, `audio`, plus compatibility alias `game-and-media`). `packs.json` is the single source of truth for pack membership (`description`, `default`, `hosts`, `recommends`, `skills`), `profiles`, and `manual_only`. `python -B scripts/build.py --list-packs` prints every profile, pack, host total, and skill description; this README keeps no skill lists or counts.
  - **Core Pack (`core`, default on every harness):** resume and hand off work, commit, review, merge, ship, look changes, unattended runs, swarms, ops changes, cleanup and safety.
  - **General opt-in packs (included in `--pack dev`):** `design-and-plan`, `engineering-flow` and `web-ui` (both route to pinned upstream skills, see *Upstream guidance* below), `verify-and-qa` (includes `media-qa` for real-medium audio/video QA), `ops-and-platform`, `meta-and-specialized`.
  - **Domain & harness opt-in packs:**
    - `game-3d` (all compiled hosts): headless engine QA (Godot/Unreal), 3D/game glossary and audits, lookdev, turnaround sheets, Blender CLI workflows, and Web3D VFX. Bundles include Markdown references, Python helpers and the adapted skills' notices; a skill whose helpers need Blender, NumPy or an owner-installed tool says so. Hark exports list each helper file and name its installed folder; Devin's repository install carries every host-compatible pack.
    - `pixel-art` (all compiled hosts): engine-neutral pixel-art character sprite sheets, 2:1 isometric scenes, and stepped pixel water with 2.5D depth layers.
    - `blender-rigs` (all compiled hosts): specialized procedural Blender rigging pipelines (`bird-rig`), isolated so general game or audio installs never see it unless requested.
    - `mobile-and-store` (all hosts): store console work, local-first mobile security, cold-start content.
    - `audio-dev` (all compiled hosts): audio plugin, DSP and music-model work, with licence notices in each skill folder; loudness checks stay in `media-qa` (`verify-and-qa`).
    - `hermes-ops` (`hermes` only): gateway lifecycle, provider failover, review automation, memory migration.
- `hooks/` — Zero-dependency Python 3.10+ stdlib 3-layer engine: pure `hooks/core/`, portable `hooks/git/`, thin per-harness `hooks/shims/` (including `cli_gate.py`, `hermes_plugin/` and the opt-in `pawlearn.py` loop, see `hooks/LEARN.md`; its scratch cleanup is report-only and deletes nothing, deletion is deferred), and `hooks/tests/test_hooks.py`.
- `adapters/<harness>/` — Declarative `manifest.json` (tool tokens, frontmatter policy, `hooks.wiring`, `install` target/merge metadata) + <= 500 B `quirks.md` + optional `files/` templates and `assets/`, for `capy`, `antigravity`, `hermes`, `claude-code`, `qoder`, `zcode`, `hark`, `mcode`, `workbuddy`, `codex`, `devin`, and `vibe-code`.
- `templates/` — Reusable `handoff.md`, `run-receipt.json`, `deletion-manifest.md`, and `rules-manifest.json`.
- `scripts/` — Zero-dependency Python compiler (`build.py`), idempotent SHA-256 ledger installer (`install.py`), CI context-bill gate (`check_budgets.py`), anti-reward-hacking diff scanner (`gate_diff.py`), shared embedded-file verifier (`embedded_files.py`), cross-platform worktree/scratch auditor (`worktree_audit.py`), and formula-safe TSV decision logger (`decision_log.py`).
- `dist/` — Gitignored compiled per-harness bundles.

## Quickstart (build, verify, install)

Requires **Python 3.10+** (standard library only; no `npm`, `node`, or `bun` required).

```sh
# 1. Compile Core, general dev profile, or every host-compatible pack (`build.py --list-packs` prints counts)
python -B scripts/build.py --host all --pack core
python -B scripts/build.py --host all --pack dev
python -B scripts/build.py --host all --pack all

# 2. Verify determinism, token resolution, and context budgets across every harness
python -B scripts/build.py --host all --pack all --check
python -B scripts/check_budgets.py

# 3. Run the hook & regression test suite
python -B -m unittest discover -s hooks/tests -v

# 4. Install for a harness (add --dry-run to preview; omit --target-dir to use host default)
python -B scripts/install.py --host antigravity --pack dev                  # default: ~/.gemini/config/plugins/pawstack
python -B scripts/install.py --host claude-code --pack core                 # default: ~/.claude
python -B scripts/install.py --host hermes --pack dev --all-profiles        # default: $HERMES_HOME / ~/.hermes (+ profiles/*)
python -B scripts/install.py --host qoder --pack core                       # default: ~/.qoder
python -B scripts/install.py --host zcode --pack core                       # default: ~/.zcode
python -B scripts/install.py --host capy --pack core --target-dir <drive>   # Capy.ai drive
python -B scripts/install.py --host workbuddy --pack dev                    # default: $WORKBUDDY_CONFIG_DIR / ~/.workbuddy-ai
python -B scripts/install.py --host mcode --pack dev                        # default: $MINIMAX_DATA_DIR/plugins/pawstack / ~/.minimax/plugins/pawstack
python3 -B scripts/install.py --host hark --pack core                       # default: $HARK_WORKSPACE/pawstack / /workspace/pawstack
python3 -B scripts/install.py --host vibe-code --pack core                  # default: ~/.vibe/pawstack; per-repo: --target-dir <repo>
python -B scripts/install.py --host claude-code --pack audio                # audio work (core + audio-dev + verify-and-qa + ops-and-platform)
# Devin installs from the repository itself (every host-compatible pack); see "Install in Devin" below
```

`--pack` accepts `core`, a profile (`dev`, `game`, `audio`, `game-and-media`), `all` (automatically filters host-scoped packs so `hermes-ops` installs only on `hermes`), or a comma-separated list (e.g. `--pack dev,game-3d`). Requesting an incompatible host-scoped pack fails fast with a clear error. A pack may list `recommends` in `packs.json`; `build.py` and `install.py` print a `WARNING:` line on stderr naming each recommended pack you left out and the skills it would add. `--all-profiles` applies install, `--status`, and `--uninstall` to every profile of adapters that declare `install.profiles_subdir` (Hermes).

For everyday coding use `--pack core` or `--pack dev` (omits game, pixel-art, audio, mobile, and Blender rig verticals). For a game project use `--pack game` (or `--pack dev,game-3d` / `--pack dev,pixel-art`); opt into `--pack blender-rigs` only for procedural Blender bird rigging. For plugin, DSP, mixing or music-model work use `--pack audio` (`core,audio-dev,verify-and-qa,ops-and-platform`): Core brings `look-change` (mix and master before/after), `verify-and-qa` brings `media-qa` (lossless loudness checks), and `ops-and-platform` brings `paid-spend` (before paid GPU or model calls), without pulling in game or pixel-art packs. Installing `audio-dev` alone prints a warning naming what is missing. From the installed `game-terms` folder, run `python3 scripts/game_terms.py --symptom "wet doorways glow with sky reflection"`, then `python3 scripts/game_terms.py "specular occlusion"`. The result gives a check, an optional online demo and the next workflow: `game-lookdev` for a lighting change, or `game-audit` for a read-only diagnosis. Run helpers from their skill folders with absolute paths to project inputs and outputs.

Harness notes:

- **WorkBuddy AI:** Claude-Code-compatible hooks merged into `settings.json`; approve the five pawstack entries in `/hooks`. Hooks run under Git Bash on Windows, so the installer pins an absolute, quoted interpreter (`sys.executable`, never a `WindowsApps` stub; override with `PAWSTACK_PYTHON`). Portable `dist/` keeps bare `python`.
- **MiniMax Code:** compiles a local Plugin V1 package (`.minimax-plugin/plugin.json`, `hooks/hooks.json`, MIT paw icons). Portable builds use `${PLUGIN_ROOT}`; installed builds carry concrete quoted paths, so PowerShell never expands a POSIX variable.
- **Manual-only skills** (`manual_only` in `packs.json`): Claude Code and WorkBuddy get `disable-model-invocation: true`, Qoder too (docs.qoder.com/cli/sdk/skills), Codex an `agents/openai.yaml` explicit-only policy, Devin `triggers: [user]`. Capy, Antigravity, Hermes, ZCode, MiniMax Code, Hark and Vibe Code document no such field, so their descriptions start with `Manual-only.`
- **Hark:** the always-on core compiles to `project-skill.md` (the Hark *project skill*); playbooks become Hark custom skills. `dist/hark/hark-skills.json` carries both as `skill create` payloads. Hark has no pre-tool hooks, so `/careful`/`/freeze` are advisory and `cli_gate.py pre-pr` runs in the sandbox before each PR. Register after each install: in Hark, run `skill create` once with `project_skill` and once per entry in `custom_skills` (game and audio skills included). The installer copies each playbook's `references/`, `scripts/` and `templates/` to `/workspace/pawstack/skills/<name>/` (or `$HARK_WORKSPACE/pawstack/skills/<name>/`); a custom skill with helpers lists them under `files`, and its content names that folder so relative paths resolve. Re-run `skill create` after an update.
- **Vibe Code:** advisory only (no pre-tool hook API); run `cli_gate.py pre-pr` before each PR. Vibe Code reads repo-level `AGENTS.md`, so per-repo rules install with `--target-dir <repo>` (marker merge preserves existing text); the default `~/.vibe/pawstack` target is a convention to confirm against the host's config dir.

### Session-start line

Every session opens with `Don't settle for functional when exceptional is an option.`, delivered once through the earliest surface each host reads (`session_start` in `adapters/<id>/manifest.json`, enforced by `TestSessionStartLine`):

| Adapter | Surface | Proof |
|---|---|---|
| `claude-code` | hook: `SessionStart` `additionalContext`, once per `session_id` | manifest wires `SessionStart` first |
| `workbuddy` | hook: `SessionStart` `additionalContext`, once per `session_id` | manifest wires `SessionStart` first |
| `mcode` | hook: `SessionStart` `additionalContext`, once per `session_id` | manifest wires `SessionStart` first |
| `antigravity` | hook: `SessionStart` `injectSteps`, once per session id | manifest wires `SessionStart` first |
| `hermes` | hook: `pre_llm_call` context on the first turn only | `pre_llm_call` is the hook that returns context in the manifest; `is_first_turn` marks session start |
| `capy` | file: first line of the always-on `AGENTS.md` block | no native hooks (`hooks.mode: advisory`) |
| `hark` | file: first line of the project skill (`project-skill.md`) | no hooks (`hooks.mode: advisory`) |
| `zcode` | file: first line of the always-on `AGENTS.md` block | hooks advisory, none wired |
| `codex` | hook: plugin `SessionStart` `additionalContext`, once per `session_id`, ahead of the compiled rules | plugin `hooks/hooks.json` wires only `SessionStart` |
| `devin` | file: first line of the always-on rule (`rules/pawstack-core.md`, `trigger: always_on`) | no Devin hooks (`hooks.mode: advisory`) |
| `qoder` | file: first line of the always-on `AGENTS.md` block | manifest wires no `SessionStart` (first wired hook is per prompt) |
| `vibe-code` | file: first line of the always-on `AGENTS.md` block | hooks advisory, none wired |

Hook hosts keep the line out of their rules file, so no host gets it twice. File hosts add 60 B of always-on text.

### Upstream guidance (opt-in)

`engineering-flow`, `web-ui` and `verify-and-qa` route to five upstream skill sets pinned in `scripts/upstream_refs.py` and credited in `THIRD_PARTY.md` and `third_party/`. A host that already has them installed uses its own copies. Elsewhere, fetch the pinned guidance once as data (optional; needs `git` and network):

```sh
python -B scripts/upstream_refs.py fetch all      # pinned commit, family folder only, hooks/submodules/LFS off
python -B scripts/upstream_refs.py status         # verified / UNAVAILABLE per family; links listed unfetched
```

`third_party/upstream-links.md` also lists link families: pinned pointers to tools from the starred-repo review that no skill routes to. `fetch all` skips them; `fetch <family>` reads one as data on request.

Checkouts go to `~/.cache/pawstack/upstream` (override `--dir` or `PAWSTACK_UPSTREAM_DIR`), outside the install target. Installed skills call the installed copy (`<root>/scripts/upstream_refs.py path <family> <file>`), which re-verifies commit, tree id and a clean family root plus licence files (no edits, untracked files, hiding index flags or symlinks) on every read, and serves Markdown only. A fetched family folder can contain upstream scripts (impeccable's `scripts/` launcher, for example): they arrive as part of the pinned tree but are never served or run, and nothing downloads their binaries, CLIs or npm packages; the skills say so. `fetch` repairs only a slot it created, fetching the new checkout first and keeping the old one beside it (`<rev>.replaced-*`); any other directory in a slot is refused and left untouched. Without a verified checkout the skills use their own fallback and label it. Read each upstream licence in its checkout before relying on it.

### Codex native plugin

Build the selected packs locally before registering the marketplace. The generated bundle is not checked in, so register this checkout rather than its GitHub URL. Run from the repository root:

```sh
python -B scripts/build.py --host codex --pack core
codex plugin marketplace add .
codex plugin add pawstack@pawstack-local
```

Open a new local Codex chat and invoke a Pawstack skill, such as **pickup**. For automatic rule context, review the plugin's **SessionStart** hook in Codex (Settings → Hooks or `/hooks`). Only the approved hook reads the compiled rules; it does not block commands, and `/careful` and `/freeze` are advisory. Run the pre-PR gate explicitly. Python 3.10+ must be on PATH for the hook (use `python3` on macOS/Linux).

Codex lists skills inside a budget: 2% of the model's context window, or 8,000 characters when the window is unknown (some catalog paths always use the fallback). Past it, every description is cut evenly from its end, and past names alone, skills are dropped. The all-pack listing needs about 3,200 tokens, so set a token budget in `~/.codex/config.toml`:

```toml
[skills]
max_context_tokens = 5000
```

To update, rebuild with the desired packs, then remove and re-add `pawstack@pawstack-local` so Codex copies the new bundle. Review the hook again if Codex requests it. To remove the plugin, run `codex plugin remove pawstack@pawstack-local`.

### Install in Devin

In [Customize → Plugins](https://app.devin.ai/customize?tab=plugins), choose **Add plugin → From repository** and enter `nattiini45/pawstack`. Choose **Personal** to load Pawstack in your own future sessions across repositories. You can also install from the Devin CLI:

```sh
devin plugins install nattiini45/pawstack
```

The plugin loads the Core contracts and worker guidance in every session through `rules/pawstack-core.md` and exposes every host-compatible skill (all packs except Hermes-only `hermes-ops`, about 2 MB of committed files) under `/pawstack:` (for example `/pawstack:pickup`). Pawstack's Python checks run on demand from the repository root, and its safety boundaries are advisory in Devin.

Because Devin reads the repository, the plugin files are committed: `.devin-plugin/plugin.json`, `rules/pawstack-core.md` and `adapters/devin/skills/`. They are compiled from `adapters/devin/manifest.json` (`repo_files`) like every other adapter. After changing shared rules, any skill or the Devin adapter, run `python -B scripts/build.py --host all --pack all --write-repo-files` and commit the result; `build.py --host all --pack all --check` reports any drift.

### Install in Antigravity

Pawstack ships modular native Antigravity plugins under `plugins/` so everyday sessions stay lean instead of loading every domain vertical at once:

- **`plugins/pawstack/` (enabled by default):** always-on `rules/AGENTS.md`, root `hooks.json`, general engineering playbooks (`dev` profile: `core` + `design-and-plan`, `engineering-flow`, `web-ui`, `verify-and-qa` incl. `media-qa`, `ops-and-platform`, `meta-and-specialized`), `hooks/`, `scripts/`, `templates/`, and notices.
- **Opt-in domain add-ons (`"disabled": true` in `plugin.json`, skills + notices only — no duplicate rules or hooks):** `plugins/pawstack-game/` (`game-3d`), `plugins/pawstack-pixel-art/` (`pixel-art`), `plugins/pawstack-audio/` (`audio-dev`), `plugins/pawstack-mobile/` (`mobile-and-store`), and `plugins/pawstack-rigs/` (`blender-rigs`).

- **From this checkout (via `plugins.json`):** add `{"entries": [{"path": "<path-to-pawstack>/plugins"}]}` to `~/.gemini/config/plugins.json` (global) or `.agents/plugins.json` (workspace). Point `path` at the parent `plugins/` directory, since Antigravity scans each entry one level deep. Only `pawstack` loads automatically; the five domain add-ons appear in Antigravity's plugin list switched off until you toggle them on in Settings or via `agy plugin enable pawstack-audio` (or filter per workspace with `include_only`). The `SessionStart` hook injects the loaded `PAWSTACK_PLUGIN_ROOT` so `<PAWSTACK_PLUGIN_ROOT>` references in rules, worker briefs, and helper commands resolve directly inside this checkout with no separate global install.
- **Copy into the global plugin folder (any pack or profile):** run `python -B scripts/install.py --host antigravity --pack dev` (default: `~/.gemini/config/plugins/pawstack`; pass `--pack core`, `--pack audio`, `--pack game`, or `--pack all` as needed). For existing flat installs under `~/.gemini/config`, run `python -B scripts/install.py --host antigravity --uninstall --target-dir ~/.gemini/config` first so rules, skills, and hooks are not loaded twice.

`plugins/pawstack/hooks.json` uses relative `./hooks/shims/antigravity.py` paths (Antigravity runs plugin hooks with the plugin directory as cwd). Note that `python` must be on `PATH` when using the committed plugin directly; `hooks.json` covers `SessionStart`, `PreToolUse` (`run_command`, `write_file`/`edit_file`/`read_file`, `write_to_file`/`replace_file_content`/`view_file`, `swarm`, `invoke_subagent`, `run_workflow`), and `Stop`.

Because `plugins/` is committed, rebuild it after changing shared rules, skills, hooks, or `adapters/antigravity/`: run `python -B scripts/build.py --host all --pack all --write-repo-files` and commit the result; `build.py --host all --pack all --check` catches drift.

### External pack sources

A toolkit that lives in another repository can ship its own packs in pawstack skill format and be installed alongside pawstack's skills. Its location stays out of this repo: list it in a private sources file on the installing machine, then select its packs as `<source>:<pack>`:

```json
{"schema_version": 1, "sources": {
  "mytools": {"git": "https://git.example.invalid/team/mytools.git", "rev": "0123456789abcdef0123456789abcdef01234567"},
  "localtools": {"path": "~/src/localtools"}}}
```


```sh
python -B scripts/install.py --host claude-code --pack core,mytools:main --sources ~/.config/pawstack/sources.json
python -B scripts/check_budgets.py --sources ~/.config/pawstack/sources.json
```

- **Kinds:** `{"git": "<url>", "rev": "<40-hex commit>"}` (fetched once into `~/.cache/pawstack/sources/<name>/<rev>`, override with `--sources-cache`; branches and tags are refused; if the server refuses to serve a commit directly, its branches and tags are fetched and the pinned commit must be among them) or `{"path": "<local checkout>"}`.
- **Toolkit layout:** `pawstack-pack.json` (`schema_version`, `name`, `packs` with `skills`, optional `entry_skill` and `manual_only`) plus `skills/<skill>/SKILL.md`. Skills pass the same name, description and body budgets as pawstack's own and may not reuse a pawstack skill name (checked for the packs you select). Like pawstack's own skills, each ships its `NOTICE.md`, `references/*.md`, `scripts/*.py` and `templates/*.json|md`; other files stay behind. Nested frontmatter mappings, such as a harness's `metadata:` block, are accepted and dropped on every harness; flat keys follow each adapter's frontmatter policy.
- **Trust:** only `pawstack-pack.json` and the listed skills' folders are read, and helper scripts are copied, never run; git hooks, submodules and LFS filters are disabled during fetch, symlinks are refused, and nothing from the toolkit runs. A modified cached checkout is refused. Keep credentials in the machine's git credential helper, never in the sources file; if a URL carries them, git's error output is withheld. Review the toolkit's diff before changing `rev`; the installer prints `source <name>: <old> -> <new>` and the per-file changes. A `path` source whose `pawstack-pack.json` changed prints `source <name>: path manifest <old sha> -> <new sha>`.
- **Lifecycle:** the ledger records each source's kind, rev and manifest hash (never its URL); `--status` shows them, a rev bump prunes retired skills, and `--uninstall` removes them. An unreachable source with no cached rev stops the install before anything is written. `--pack all` includes every source's packs. Only sources whose packs are selected are recorded; installing again without `--sources`, or with packs that exclude a source, prunes that source's skills and drops it from the ledger.

Set commit identity per machine or repo via `PAWSTACK_COMMIT_IDENTITY` or `.pawstack/identity` (never hardcode personal names in shared repos).

## Context budgets (CI-enforced)

- Compiled always-on (`core/contracts/*` + `core/worker.md` + `adapters/<host>/quirks.md`, plus `core/session-start.md` on `session_start: rules` hosts): **<= 7.5 KB target / 10.0 KB hard cap** (leaving >= 14 KB headroom below Antigravity's 24 KB truncation ceiling).
- Core Pack passive frontmatter (every Core skill): **<= 2.5 KB target / 4.0 KB hard cap**; every skill `description` <= 160 chars with a <= 57-char trigger-first lead (Hermes `SKILL_PROMPT_DESC_LIMIT=60`).
- Every skill body: **<= 3.0 KB target / 8.0 KB hard cap**.

## Proposing a change

Branch, edit canonical source (never `dist/`), run `build.py --check`, `check_budgets.py`, and `unittest`, and open a PR. To add a harness, create `adapters/<id>/manifest.json` (with `install` and `hooks` blocks) and `quirks.md`; `build.py` rejects portable path tokens that drift from the install layout. See [CONTRIBUTING.md](CONTRIBUTING.md).

Most shared files stay out of a change's diff, so parallel PRs rarely conflict:

- **Changelog:** one bullet in a new `changelog.d/<slug>.md`, never a line in `CHANGELOG.md`. `python -B scripts/changelog.py check` validates entries; `python -B scripts/changelog.py fold "<heading>"` moves them into `CHANGELOG.md` at release.
- **Credits:** a new source gets its own `third_party/<slug>.md` (heading `# <Source> (<licence>)`, licence text verbatim), shipped wherever `THIRD_PARTY.md` ships; `THIRD_PARTY.md` keeps its sections 1 to 9 and gets no new ones.
- **Skills:** add the skill to its pack's `skills` list (and `manual_only` where it applies) in `packs.json`. Counts and host totals are derived from `packs.json` (`build.py --list-packs`), in tests and in `check_budgets.py`.
- **Rules:** a new row is `core/rules.d/<slug>.md`; enforcer cells name a test module or shared class, not each skill's test class.
- **Tests:** a skill's tests go in their own `hooks/tests/test_skill_<name_with_underscores>.py`, not at the end of `test_hooks.py`. Hyphens in the skill name become underscores: `unittest discover` silently skips a file name that is not a valid module name.
- **Generated files:** a conflict in the committed Devin plugin (`.devin-plugin/`, `rules/`, `adapters/devin/skills/`) is resolved by rebuilding (`python -B scripts/build.py --host all --pack all --write-repo-files`) and committing the result, never by hand-merging.

`python -B scripts/merge_sim.py` checks this: it adds a different skill on two branches from the same base, merges both and runs the gates on the result.

## Licence

MIT, see [LICENSE](LICENSE). Adapted `pstack` and `gstack` notices: [THIRD_PARTY.md](THIRD_PARTY.md).
