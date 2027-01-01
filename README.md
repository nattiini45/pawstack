# pawstack

Failure-driven working rules, on-demand playbooks, and zero-dependency Python 3.10+ enforcement hooks for AI coding agents working for one owner across **supported harnesses**: **Codex**, **Devin**, **Capy.ai**, **Antigravity**, **Hermes**, **Claude Code**, **Qoder**, **ZCode**, **WorkBuddy AI**, **MiniMax Code (MCode)**, **Hark**, **Vibe Code**, **StepCode**, and **Amp**.

Single canonical source (`core/`, `skills/`, `hooks/`, `adapters/`, `templates/`, `packs.json`) compiled into lean, token-budgeted per-harness bundles under gitignored `dist/<harness>/`. Harnesses are discovered from `adapters/*/manifest.json`; adding one never requires editing `scripts/`.

Pawstack is modeled after `pstack` by Lauren Tan (`poteto`) and `gstack` by Garry Tan, and builds on dozens of open-source workflows, references, helpers, and pinned upstream guides across general engineering, media, game/3D, pixel art, mobile, and audio. Every origin is listed in [Origins and attribution](#origins-and-attribution); verbatim licences for adapted material live in [THIRD_PARTY.md](THIRD_PARTY.md), [third_party/](third_party/), and each adapted skill's `NOTICE.md`, while bridged, referenced, and link-only projects keep their full licence texts upstream.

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
- `adapters/<harness>/` — Declarative `manifest.json` (tool tokens, frontmatter policy, `hooks.wiring`, `install` target/merge metadata) + <= 500 B `quirks.md` + optional `files/` templates and `assets/`, for `capy`, `antigravity`, `hermes`, `claude-code`, `qoder`, `zcode`, `hark`, `mcode`, `workbuddy`, `codex`, `devin`, `vibe-code`, `stepcode`, and `amp`.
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
python3 -B scripts/install.py --host vibe-code --pack core                  # default: $VIBE_HOME / ~/.vibe (user-level AGENTS.md + skills)
python -B scripts/install.py --host stepcode --pack dev --target-dir ~/.stepcode/plugins/pawstack # native user plugin
python3 -B scripts/install.py --host amp --pack dev                         # default: $XDG_CONFIG_HOME/amp/plugins/pawstack / ~/.config/amp/plugins/pawstack
python -B scripts/install.py --host claude-code --pack audio                # audio work (core + audio-dev + verify-and-qa + ops-and-platform)
# Devin installs from the repository itself (every host-compatible pack); see "Install in Devin" below
```

`--pack` accepts `core`, a profile (`dev`, `game`, `audio`, `game-and-media`), `all` (automatically filters host-scoped packs so `hermes-ops` installs only on `hermes`), or a comma-separated list (e.g. `--pack dev,game-3d`). Requesting an incompatible host-scoped pack fails fast with a clear error. A pack may list `recommends` in `packs.json`; `build.py` and `install.py` print a `WARNING:` line on stderr naming each recommended pack you left out and the skills it would add. `--all-profiles` applies install, `--status`, and `--uninstall` to every profile of adapters that declare `install.profiles_subdir` (Hermes).

For everyday coding use `--pack core` or `--pack dev` (omits game, pixel-art, audio, mobile, and Blender rig verticals). For a game project use `--pack game` (or `--pack dev,game-3d` / `--pack dev,pixel-art`); opt into `--pack blender-rigs` only for procedural Blender bird rigging. For plugin, DSP, mixing or music-model work use `--pack audio` (`core,audio-dev,verify-and-qa,ops-and-platform`): Core brings `look-change` (mix and master before/after), `verify-and-qa` brings `media-qa` (lossless loudness checks), and `ops-and-platform` brings `paid-spend` (before paid GPU or model calls), without pulling in game or pixel-art packs. Installing `audio-dev` alone prints a warning naming what is missing. From the installed `game-terms` folder, run `python3 scripts/game_terms.py --symptom "wet doorways glow with sky reflection"`, then `python3 scripts/game_terms.py "specular occlusion"`. The result gives a check, an optional online demo and the next workflow: `game-lookdev` for a lighting change, or `game-audit` for a read-only diagnosis. Run helpers from their skill folders with absolute paths to project inputs and outputs.

Harness notes:

- **WorkBuddy AI:** Claude-Code-compatible hooks merged into `settings.json`; approve the five pawstack entries in `/hooks`. Hooks run under Git Bash on Windows, so the installer pins an absolute, quoted interpreter (`sys.executable`, never a `WindowsApps` stub; override with `PAWSTACK_PYTHON`). Portable `dist/` keeps bare `python`.
- **MiniMax Code:** compiles a local Plugin V1 package (`.minimax-plugin/plugin.json`, `hooks/hooks.json`, MIT paw icons). Portable builds use `${PLUGIN_ROOT}`; installed builds carry concrete quoted paths, so PowerShell never expands a POSIX variable.
- **Manual-only skills** (`manual_only` in `packs.json`): Claude Code and WorkBuddy get `disable-model-invocation: true`, Qoder too (docs.qoder.com/cli/sdk/skills), Codex an `agents/openai.yaml` explicit-only policy, Devin `triggers: [user]`. Capy, Antigravity, Hermes, ZCode, MiniMax Code, Hark, Vibe Code, StepCode and Amp document no such field, so their descriptions start with `Manual-only.`
- **Hark:** the always-on core compiles to `project-skill.md` (the Hark *project skill*); playbooks become Hark custom skills. `dist/hark/hark-skills.json` carries both as `skill create` payloads. Hark has no pre-tool hooks, so `/careful`/`/freeze` are advisory and `cli_gate.py pre-pr` runs in the sandbox before each PR. Register after each install: in Hark, run `skill create` once with `project_skill` and once per entry in `custom_skills` (game and audio skills included). The installer copies each playbook's `references/`, `scripts/` and `templates/` to `/workspace/pawstack/skills/<name>/` (or `$HARK_WORKSPACE/pawstack/skills/<name>/`); a custom skill with helpers lists them under `files`, and its content names that folder so relative paths resolve. Re-run `skill create` after an update.
- **Vibe Code:** installs user-level `AGENTS.md` and `skills/` in `$VIBE_HOME` (`~/.vibe` by default), so new sessions load Pawstack globally; run `/reload` after skill changes in a live session. Project `AGENTS.md` files take precedence. Advisory only (no pre-tool hook API): run `cli_gate.py pre-pr` before each PR. Use `--target-dir <repo>` for a repo-only install (marker merge preserves existing text). If upgrading from the earlier `~/.vibe/pawstack` layout, uninstall that target first with `python -B scripts/install.py --host vibe-code --uninstall --target-dir ~/.vibe/pawstack`.
- **StepCode:** discovers personal skills from `~/.agents/skills`; restart StepCode or start a new session after install or update. The default `~/.agents` target keeps skill references concrete, and the ledger installer preserves existing same-root skills. Hooks are advisory only; run `cli_gate.py pre-pr` explicitly before publishing.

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
| `vibe-code` | file: user-level `$VIBE_HOME/AGENTS.md` | Vibe loads it in every session; hooks advisory, none wired |
| `stepcode` | file: first line of the always-on `AGENTS.md` block | hooks advisory, none wired |
| `amp` | hook: `agent.start` message, once per thread, ahead of the compiled rules | `index.ts` handles `agent.start`; the shim records each thread it has injected |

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

### Install in StepCode

Pawstack builds a native StepCode plugin under `plugins/pawstack-stepcode/`. Install the selected packs into the user-level plugin directory:

```sh
python -B scripts/build.py --host stepcode --pack dev
python -B scripts/install.py --host stepcode --pack dev --target-dir ~/.stepcode/plugins/pawstack
```

Restart StepCode or start a new session after installing or updating. StepCode discovers the plugin's skills from `~/.stepcode/plugins/pawstack/skills`; the installer records every Pawstack-owned file in `~/.stepcode/plugins/pawstack/.pawstack-manifest.json`. Run `/pawstack-core` to load the compiled core rules on demand. For always-on rules, merge the plugin's `AGENTS.md` into `~/.agents/AGENTS.md` between the `PAWSTACK:START` and `PAWSTACK:END` markers.

Pawstack hooks are advisory in StepCode; run `python -B "~/.stepcode/plugins/pawstack/hooks/shims/cli_gate.py" pre-pr` explicitly before publishing. The older `python -B scripts/install.py --host stepcode --pack dev` layout remains supported for users who want always-on rules and loose skills under `~/.agents` instead of the native plugin.

### Install in Amp

Pawstack compiles to a native Amp directory plugin: `index.ts` registers the selected skills as `pawstack:<name>`, adds the always-on rules to a thread's first turn (and again after compaction), and runs the Python guards on Amp's plugin events. Python 3.10+ must be on PATH, or set `PAWSTACK_PYTHON`.

**On one machine, for every project:**

```sh
python3 -B scripts/install.py --host amp --pack dev
amp plugins list     # pawstack should be active
```

Start a new thread, or run **Reload Configuration** in an open one. To limit Pawstack to one project, add `--target-dir <repo>/.amp/plugins/pawstack`.

**Everywhere you use Amp, including orbs:** publish the portable bundle to your personal plugin repository. Pushing publishes it to all your new threads.

```sh
amp clone user-plugins <plugins-checkout>   # first time only

# Each step runs only if the one before it worked, and the old copy is replaced only by a verified new one.
pawstack_new=""
changes="$(git -C <plugins-checkout> status --porcelain &&
  git -C <plugins-checkout> status --porcelain --ignored --untracked-files=all -- pawstack)" && test -z "$changes" &&
python3 -B scripts/build.py --host amp --pack dev &&
pawstack_new="$(mktemp -d)" && cp -R dist/amp "$pawstack_new/pawstack" && diff -r dist/amp "$pawstack_new/pawstack" &&
rm -rf <plugins-checkout>/pawstack && mv "$pawstack_new/pawstack" <plugins-checkout>/pawstack &&
git -C <plugins-checkout> add pawstack &&
{ git -C <plugins-checkout> diff --cached --quiet || git -C <plugins-checkout> commit -m "Update pawstack"; } &&
git -C <plugins-checkout> push && echo "Published" || echo "Not published; fix the problem above and run this again"
rm -rf "$pawstack_new"
```

Run the second block again to update. It stops without changing anything if the checkout has uncommitted changes, or files in `pawstack/` that Git ignores. Every pack selection fits Amp's hosted limits (500 files and 25 MiB per plugin). If both copies exist, Amp uses the one installed on the machine.

| Amp event | What Pawstack does |
|---|---|
| `agent.start` | injects the rules and session context; flags a re-sent prompt or a short question |
| `tool.call` | blocks denied calls, asks you about risky ones, showing the whole command or SQL, and rejects those when nobody can answer or the dialog cannot show all of it |
| `tool.result` | appends warnings, encoding and gate-edit notes to the result |
| `agent.end` | continues once for uncommitted or unpushed work, or a promise to wait that nothing will wake |
| `changes.prompt` | adds the pre-PR gate to the Ship and Push to Branch prompts |

What Amp cannot enforce:

- **Server-side tools send no plugin events:** `Task` itself, `code_exec`, `create_thread`, and MCP servers connected in Amp settings. The subagent-model and fan-out rules, and spend or database rules for those MCP servers, are advisory. Local tool calls made *by* a `Task` subagent are guarded.
- **Subagents do not receive the rules**, since `agent.start` fires only for user turns. Briefs must point to `worker.md`.
- **Amp does not say which calls come from a subagent**, so `git stash` is denied for the main thread too.
- **`/freeze` covers edit tools and in-place `sed`**, not other shell writes.
- **If Python is missing or a guard fails or times out, the call goes ahead.** The plugin notifies you once per thread and tells the agent with each unguarded result.
- **Amp has no compaction event**, so rules return on the next user turn after a compaction, without the pre-compaction ledger other hosts write.
- **Commands are checked as Bash.** On Windows, set `PAWSTACK_SHELL=ps51` or `pwsh` if Amp runs PowerShell there.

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

## Origins and attribution

Every upstream project whose workflows, code, helpers, ideas, facts, bridges, or pinned pointers appear in pawstack is listed below. Full commit pins and verbatim licences for adapted material live in [THIRD_PARTY.md](THIRD_PARTY.md), [third_party/](third_party/), and each adapted skill's `NOTICE.md`; bridged, referenced, and link-only projects keep their full licence texts in their own repositories.

### Core foundations & architecture

| Project | Source | Licence | What pawstack adapts | Notice |
|---|---|---|---|---|
| **pstack** (Lauren Tan / `poteto`) | https://github.com/cursor/plugins | MIT | Worker principles, enforcement ladder, rule-enforcer table, non-author verification, review/merge/ship/pickup/hand-off/unattended-run/cleanup/ops/architect/unslop/hillclimb/eval workflows | [THIRD_PARTY.md](THIRD_PARTY.md) (§1) |
| **gstack** (Garry Tan) | https://github.com/garrytan/gstack | MIT | `/careful` & `/freeze` guards, gate-integrity diff checks, HEAD-bound receipts & CLI gate, declarative multi-host compiler, context-bill checks, ledger installer, Hermes plugin pattern | [THIRD_PARTY.md](THIRD_PARTY.md) (§2) |

### Adapted playbooks, references & helpers

| Project | Source | Licence | Where used in pawstack | Notice |
|---|---|---|---|---|
| **sorrycc/skills** | https://github.com/sorrycc/skills | MIT | `eval-blind`, `ui-gate` (with embedded Playwright gate), `first-principles`, `hillclimb` (`references/perf-targets.md`), `prune`, `review` (`references/finder-angles.md`, ideas) | [third_party/sorrycc-skills.md](third_party/sorrycc-skills.md) |
| **archify / test-value** | https://github.com/tt-a1i/archify (`.agents/skills/test-value`, copy of https://github.com/tt-a1i/test-value) | MIT (skill); Apache-2.0 (archify repository) | `test-value` (three test questions, smallest-move rubric, protected classes, discriminate check, audit guide) | [third_party/archify-test-value.md](third_party/archify-test-value.md) |
| **e2e** (`writing-tests` + pointer) | https://github.com/e2e-inc/e2e | Apache-2.0 | `test-value` (determinism gate for timing/flaky tests) and optional E2E pointer in `verify-app` | [third_party/e2e.md](third_party/e2e.md) |
| **Cloudflare security-audit-skill** | https://github.com/cloudflare/security-audit-skill | MIT | `security-review` router & fallback diff-review contract (also pinned as a read-on-demand upstream bridge) | [third_party/cloudflare-security-audit.md](third_party/cloudflare-security-audit.md) |
| **oh-my-hermes** | https://github.com/rlaope/oh-my-hermes | MIT | `incident-live` (declared severity, solo-operator timeline, `incident_log.py`) and `security-review/references/threat-model.md` | [third_party/oh-my-hermes-incident.md](third_party/oh-my-hermes-incident.md), [third_party/oh-my-hermes-threat-model.md](third_party/oh-my-hermes-threat-model.md) |
| **ECC** (`mcp-dependency-review`) | https://github.com/affaan-m/ECC | MIT | `mcp-dependency-review` (`SKILL.md` and `scripts/mcp_pin_check.py` static classification rules) | [third_party/ecc-mcp-dependency-review.md](third_party/ecc-mcp-dependency-review.md) |
| **mcode-stack** (`ronny`) | https://github.com/MiniMax-AI/mcode-stack | MIT | `harness-audit` (`SKILL.md` and `references/checklists.md` long-command, long-session, context-tax, and tool-budget audits) | [third_party/mcode-stack-ronny.md](third_party/mcode-stack-ronny.md) |
| **open-3d-skills** (`frame-capture`) | https://github.com/Moh4696/open-3d-skills | MIT | `media-qa` (`scripts/web_capture.py` virtual-clock recorder and `references/virtual-clock-capture.md`) | [third_party/open-3d-skills.md](third_party/open-3d-skills.md) |
| **HyperFrames** | https://github.com/heygen-com/hyperframes | Apache-2.0 | `media-qa/references/motion-film.md` (motion doctrine & visual QA guidance, rewritten) | [third_party/hyperframes-and-mengto-skills.md](third_party/hyperframes-and-mengto-skills.md) |
| **MengTo/Skills** | https://github.com/MengTo/Skills | MIT | `media-qa/references/cut-review.md` and `templates/cut-review.md` (video cut review checklist, rewritten) | [third_party/hyperframes-and-mengto-skills.md](third_party/hyperframes-and-mengto-skills.md) |
| **trailer-tripwire** | https://github.com/EthanY33/trailer-tripwire | MIT | `media-qa/scripts/trailer_tells.py` (ffmpeg checks for machine-made trailer tells and threshold bands) | [third_party/trailer-tripwire.md](third_party/trailer-tripwire.md) |
| **App-Store-Connect-CLI** | https://github.com/rorkai/App-Store-Connect-CLI | MIT | `store-console-ops/references/app-store-connect.md` (App Store Connect CLI facts and method) | [third_party/app-store-connect-cli.md](third_party/app-store-connect-cli.md) |
| **steamworks-mcp** | https://github.com/wazzapsenk/steamworks-mcp | MIT | `store-console-ops/references/steam.md` (Steamworks builder permissions, `steamcmd` dry runs, beta uploads, content survey facts) | [third_party/steamworks-mcp.md](third_party/steamworks-mcp.md) |
| **godot-asset-ledger** | https://github.com/sik8h/godot-asset-ledger | MIT | `store-console-ops/references/steam.md` (AI-disclosure ledger method) | [third_party/godot-asset-ledger.md](third_party/godot-asset-ledger.md) |
| **z-stack** | https://github.com/duolahypercho/z-stack | MIT | `game-terms`, `game-audit`, `game-lookdev`, `turnaround-sheets`, `bird-rig` (workflows, references, and stdlib check scripts) | [THIRD_PARTY.md](THIRD_PARTY.md) (§4) |
| **Pixel Barista** (index + three repos) | https://github.com/cayden970207/pixel-barista, https://github.com/cayden970207/nb3-pixel-character-craft, https://github.com/cayden970207/nb3-pixel-scene-craft, https://github.com/cayden970207/pixel-water-and-25d-layers | MIT; CC0-1.0 art | `pixel-character-craft`, `pixel-scene-craft`, `pixel-water-and-25d-layers` (CC0 mannequins/starters, extraction/tile/water scripts, engine adapters) | [THIRD_PARTY.md](THIRD_PARTY.md) (§7) |
| **threejs-game-skills** | https://github.com/majidmanzarpour/threejs-game-skills | MIT | `web3d-vfx` (`SKILL.md`, beat-timing & budget gates) and `game-lookdev/references/premium-and-target.md` scorecard | [third_party/threejs-game-skills-and-dream-loop.md](third_party/threejs-game-skills-and-dream-loop.md) |
| **dream-loop** | https://github.com/achimala/dream-loop | MIT | `game-lookdev/references/premium-and-target.md` (target-image loop, fresh-context judge rubric, stall rules) | [third_party/threejs-game-skills-and-dream-loop.md](third_party/threejs-game-skills-and-dream-loop.md) |
| **godogen** | https://github.com/htdt/godogen | MIT | `game-headless-qa/references/godot.md` (Godot build-gate order, `SCRIPT ERROR` with exit 0, `pack()` owner chain & save-time quirks) | [third_party/game-headless-qa-godot-sources.md](third_party/game-headless-qa-godot-sources.md) |
| **gai** | https://github.com/godot-fun/gai | MIT | `game-headless-qa/references/godot.md` (per-scene leak hunt: ObjectDB/RID counts and orphan snapshots) | [third_party/game-headless-qa-godot-sources.md](third_party/game-headless-qa-godot-sources.md) |
| **unreal-5.9-skill** | https://github.com/chongdashu/unreal-5.9-skill | MIT | `game-headless-qa/references/unreal.md` (editor-ownership boundaries, build lock, BuildCookRun & commandlet facts) | [third_party/unreal-5-9-skill.md](third_party/unreal-5-9-skill.md) |
| **blender-skills** | https://github.com/EL4CTEO/blender-skills | MIT | `blender-baku` headless asset checks (`scripts/` and `references/asset-checks.md`) | [third_party/blender-asset-check-sources.md](third_party/blender-asset-check-sources.md) |
| **blender-agent-studio** | https://github.com/ifBars/blender-agent-studio | MIT | `blender-baku` headless asset checks (`scripts/` and `references/asset-checks.md`) | [third_party/blender-asset-check-sources.md](third_party/blender-asset-check-sources.md) |
| **sonic-skills** | https://github.com/kunitoki/sonic-skills | Unlicense | `audio-rt-safety`, `dsp-artifacts`, `webaudio-worklet-review`, `plugin-format-review` (VST3/CLAP/AU references) | [THIRD_PARTY.md](THIRD_PARTY.md) (§8) |
| **audio-dsp-skills** | https://github.com/cwalo/audio-dsp-skills | MIT | `dsp-verify` (`SKILL.md`, `scripts/dsp_harness.py`, `references/verification.md`) | [THIRD_PARTY.md](THIRD_PARTY.md) (§8) |
| **clap-ai-skills** | https://github.com/LX-Audiolabs/clap-ai-skills | MIT | `plugin-format-review/references/clap.md` (CLAP build-and-validate workflow) | [THIRD_PARTY.md](THIRD_PARTY.md) (§8) |
| **audio-skills** | https://github.com/strangnet/audio-skills | MIT | `plugin-format-review/references/parameters-and-state.md` (stable parameter IDs and versioned state) | [THIRD_PARTY.md](THIRD_PARTY.md) (§8) |
| **sonilo-skills** | https://github.com/sonilo-ai/skills | MIT | `game-sfx` (time-segmented SFX planning and `scripts/action_map.py` rules) | [third_party/sonilo-skills.md](third_party/sonilo-skills.md) |

### Ideas, facts & methods credited (nothing copied)

| Project | Source | Licence | Credited in pawstack | Notice |
|---|---|---|---|---|
| **The Game Dev Atlas** | https://gamedev-atlas.pages.dev | Linked only (no reuse licence) | Concept titles and URLs linked from `game-terms/references/glossary.md` | [THIRD_PARTY.md](THIRD_PARTY.md) (§5) |
| **Threejs-Awesome-Graphics-Agent-Skills** | https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills | Mixed upstream; ideas only | Per-layer isolation, clay sign-off, flicker sweeps, camera suite, sun-to-shade ratio in `game-lookdev` | [THIRD_PARTY.md](THIRD_PARTY.md) (§9) |
| **BrowserSkill** | https://github.com/Tencent/BrowserSkill | MIT | Browser login/handoff idea in `browser-handoff` | [third_party/browserskill.md](third_party/browserskill.md) |
| **mex** | https://github.com/mex-memory/mex | MIT | Past PR review threads as a verified lesson source in `session-learn` | [third_party/mex.md](third_party/mex.md) |
| **phone-harness** | https://github.com/phone-harness/phone-harness | MIT | State expected screen change before each mobile input in `device-pass` | [third_party/phone-harness.md](third_party/phone-harness.md) |
| **generator-assets** | https://github.com/laurentvv/generator-assets | MIT | Mesh-prep idea in `bird-rig/references/pipeline.md` | [third_party/generator-assets.md](third_party/generator-assets.md) |
| **dsh-blender-plugin** | https://github.com/sixtysevenlf/dsh-blender-plugin | BSD-3-Clause / GPL-3.0-or-later / MIT | Mesh-check idea in `blender-baku/references/asset-checks.md` | [third_party/dsh-blender-plugin.md](third_party/dsh-blender-plugin.md) |
| **scenario-blender-plugin** | https://github.com/scenario-labs/blender-plugin | GPL-3.0-or-later (numbers/method only) | Bounds-fit replacement-mesh numbers and method in `blender-baku` | [third_party/scenario-blender-plugin.md](third_party/scenario-blender-plugin.md) |
| **scenario-godot-plugin** | https://github.com/scenario-labs/godot-plugin | MIT | Per-asset generation provenance sidecar idea in `paid-spend` | [third_party/scenario-godot-plugin.md](third_party/scenario-godot-plugin.md) |
| **gdUnit4** & **gdUnit4-action** | https://github.com/godot-gdunit-labs/gdUnit4, https://github.com/godot-gdunit-labs/gdUnit4-action | MIT | Exit 103 & unpinned-defaults facts in `game-headless-qa/references/godot.md` | [third_party/game-headless-qa-godot-sources.md](third_party/game-headless-qa-godot-sources.md) |
| **godot_doctor**, **gdstyle**, **GDScript-formatter** | https://github.com/codevogel/godot_doctor, https://github.com/atelico/gdstyle, https://github.com/GDQuest/GDScript-formatter | MIT | `--quit-after` and GDScript lint/format facts in `game-headless-qa/references/godot.md` | [third_party/game-headless-qa-godot-sources.md](third_party/game-headless-qa-godot-sources.md) |

### Pinned upstream guidance bridges (fetched on demand, never bundled)

Routed via `scripts/upstream_refs.py` (`fetch all` / `path <family> <file>`):

| Family | Source | Licence | Routed from | Notice |
|---|---|---|---|---|
| `engineering` | https://github.com/mattpocock/skills | MIT | `feature-flow` | [THIRD_PARTY.md](THIRD_PARTY.md) (§3) |
| `modern-web-guidance` | https://github.com/GoogleChrome/modern-web-guidance | Apache-2.0 | `ui-route` | [THIRD_PARTY.md](THIRD_PARTY.md) (§3) |
| `ui-sdk` | https://github.com/vercel-labs/ui | Apache-2.0 | `ui-route` | [THIRD_PARTY.md](THIRD_PARTY.md) (§3) |
| `impeccable` | https://github.com/pbakaus/impeccable | Apache-2.0 | `ui-route` | [THIRD_PARTY.md](THIRD_PARTY.md) (§3) |
| `security-audit` | https://github.com/cloudflare/security-audit-skill | MIT | `security-review` | [third_party/cloudflare-security-audit.md](third_party/cloudflare-security-audit.md) |

### Optional external tools referenced (owner installs separately, never bundled)

| Tool | Source | Licence | Referenced from | Notice |
|---|---|---|---|---|
| **Baku** (`ba` Blender CLI) | https://github.com/anomalyco/baku | GPL-3.0-or-later | `blender-baku` | [THIRD_PARTY.md](THIRD_PARTY.md) (§6) |
| **Tear** (model-based testing) | https://github.com/anomalyco/tear | MIT | `tear-model-test` | [skills/tear-model-test/SKILL.md](skills/tear-model-test/SKILL.md) |
| **Lumina SFX** | https://github.com/LuminaBench/lumina-sfx | MIT code; library terms | `game-sfx` | [third_party/sonilo-skills.md](third_party/sonilo-skills.md) |
| **simplify-codebase** | https://github.com/tt-a1i/simplify-codebase | MIT | `architect` | [third_party/simplify-codebase.md](third_party/simplify-codebase.md) |
| **trailer-kit** | https://github.com/IFAKA/trailer-kit | MIT | `content-cold-start` | [third_party/trailer-kit.md](third_party/trailer-kit.md) |
| **Audio copyleft tools** (`JUCE`, `pedalboard`, `matchering`, `LMMS`, `pluginval`, `Ardour`) | https://github.com/juce-framework/JUCE, https://github.com/spotify/pedalboard, https://github.com/sergree/matchering, https://github.com/LMMS/lmms, https://github.com/Tracktion/pluginval, https://github.com/Ardour/ardour | AGPL-3.0 / GPL-2.0 / GPL-3.0 (separate programs only) | `audio-dev` (`audio-licence-guard`, `plugin-format-review`) | [THIRD_PARTY.md](THIRD_PARTY.md) (§8), [tool-licences.md](skills/audio-licence-guard/references/tool-licences.md) |
| **Audio weak-copyleft tools** (`FluidSynth`, `libsndfile`, `FFmpeg`) | https://github.com/FluidSynth/fluidsynth, https://github.com/libsndfile/libsndfile, https://github.com/FFmpeg/FFmpeg | LGPL-2.1 / LGPL-2.1-or-later (or GPL build) | `audio-dev`, `media-qa` | [tool-licences.md](skills/audio-licence-guard/references/tool-licences.md) |
| **Audio permissive tools & SDKs** (`CLAP`, `clap-validator`, `sfizz`, `nih-plug`, `DPF`, `iPlug2`, `mido`) | https://github.com/free-audio/clap, https://github.com/free-audio/clap-validator, https://github.com/sfztools/sfizz, https://github.com/robbert-vdh/nih-plug, https://github.com/DISTRHO/DPF, https://github.com/iPlug2/iPlug2, https://github.com/mido/mido | MIT / BSD-2-Clause / ISC / zlib-style | `audio-dev` (`plugin-format-review`, `sfz-instrument-build`) | [tool-licences.md](skills/audio-licence-guard/references/tool-licences.md) |
| **Open-weight music models** (`ACE Music V1 Flash`, `ACE-Step 1.5`, `YuE2`) | https://github.com/ACE-Music/ACE-Music-V1-Flash, https://github.com/ACE-Music/ACE-Step-1.5, https://github.com/multimodal-art-projection/YuE | Apache-2.0 / MIT code (model weight licences vary) | `music-model-colab-run`, `audio-licence-guard` | [tool-licences.md](skills/audio-licence-guard/references/tool-licences.md) |

### Pinned upstream link pointers (`third_party/upstream-links.md`, read on demand, never bundled)

Registered as `"kind": "link"` families in `scripts/upstream_refs.py` (skipped by `fetch all`; fetched only on request via `fetch <family>`):

| Family | Source | Licence | Topic |
|---|---|---|---|
| `godot-skill` | https://github.com/haxqer/godot-skill | MIT | Godot stdlib GDScript linter & API lookup |
| `godot-agent-gda` | https://github.com/aigengame/godot-agent | MIT | Godot `gda` CLI for live in-game checks (no MCP) |
| `gdharness` | https://github.com/Aureliolo/gdharness | MIT | Godot editor-attached debugger (pointer only) |
| `godot-mcp-bridge` | https://github.com/TomasLucasUTN/godot-mcp-bridge | MIT | Godot live-editor bridge with breakpoints (pointer only) |
| `godot-mcp-native-gdmcp` | https://github.com/yurineko73/Godot-MCP-Native | MIT | Godot `gdmcp` CLI to a live editor |
| `rider-skills` | https://github.com/JetBrains/rider-skills | Apache-2.0 | JetBrains Rider & Unreal guidance |
| `cinetic` | https://github.com/Leonxlnx/cinetic | MIT | Launch and explainer film direction |
| `scenario-blender-expert` | https://github.com/scenario-labs/skills | MIT | Headless Blender `bx_audit` delivery gate |
| `img2threejs` | https://github.com/img2threejs/img2threejs | Apache-2.0 | Image to three.js (one-off project install) |
| `gltf-transform` | https://github.com/donmccurdy/glTF-Transform | MIT | glTF-Transform CLI docs (GLB inspect, compress, resize) |
| `stylized-components` | https://github.com/cortiz2894/stylized-components | MIT | Stylized water, grass, and light lookdev reference |
| `handcast-abilities` | https://github.com/achrefelouafi/HandCastAbilityThreeJS | MIT | Aimed-ability VFX reference in three.js |
| `ashfox` | https://github.com/sigee-min/ashfox | MIT | Assets as code (voxel/low-poly props, sprites, SFX) |
| `modly-cli` | https://github.com/lightningpixel/modly | MIT | Local image-to-3D CLI (EU weights caveat noted) |
| `reference-asset-compiler` | https://github.com/raydeStar/reference-asset-compiler | MIT | Staged, hash-logged 3D generation |
| `meshy-modeling-spec` | https://github.com/meshy-dev/meshy-dcc-core | MIT | Spec-first modeling with measured proportions |
| `anydoc` | https://github.com/firecrawl/anydoc | MIT | Document-to-Markdown converter |
| `botmaker` | https://github.com/techjanitor/botmaker | MIT | Hermes bot profile setup |
| `unreal-engine-skills` | https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin | MIT | Epic's Unreal editor toolset flow (pointer only; CLI/commandlets only in pawstack) |
| `hermes-gameforge` | https://github.com/DECRUX9812/hermes-plugin-gameforge | MIT | Hermes game workflow plugin |
| `notfair-plugin` | https://github.com/nowork-studio/notfair-plugin | MIT | SEO, GEO, analytics, and marketing guidance |

Notice file: [third_party/upstream-links.md](third_party/upstream-links.md).

## Licence

MIT, see [LICENSE](LICENSE). Verbatim licences for adapted material live in [THIRD_PARTY.md](THIRD_PARTY.md), [third_party/](third_party/), and each adapted skill's `NOTICE.md`; bridged, referenced, and link-only projects keep their full licence texts in their own repositories.
