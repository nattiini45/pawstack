#!/usr/bin/env python3
"""Idempotent, SHA-256 ledger-tracked installer for pawstack across every configured harness.

Zero external dependencies (Python 3.10+ stdlib only).
Harnesses, default targets and hook-merge styles come from adapters/<id>/manifest.json.
Features:
- Marker-bounded AGENTS.md / CLAUDE.md merge (preserves all user text outside markers)
- Never touches SOUL.md (Hermes) or preferences.yaml (Capy)
- Windows-safe atomic temp-write + os.replace() copy-swap (refuses symlinks)
- Concrete quoted `python -B "<abs-path>"` hook wiring with explicit timeouts
- Optional per-repo git hook install chaining existing hooks
- Full --dry-run, --status, and clean --uninstall
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as paw_build  # noqa: E402
import sources as paw_sources

LEDGER_NAME = ".pawstack-manifest.json"
MARKER_START = paw_build.MARKER_START
MARKER_END = paw_build.MARKER_END
FORBIDDEN_FILES = frozenset({"SOUL.md", "soul.md", "preferences.yaml"})
PAWSTACK_HOOK_TAG = "hooks/shims/"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write_bytes(dest: Path, data: bytes) -> None:
    if dest.is_symlink():
        raise RuntimeError(f"Refusing to overwrite symlink: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.pawstack-tmp.{os.getpid()}"
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def merge_marked_block(existing: str | None, block: str, path_label: str) -> str:
    """Insert or replace strictly between PAWSTACK markers, preserving all outer text."""
    block_lf = paw_build.normalize_lf(block).strip("\n") + "\n"
    if not block_lf.startswith(MARKER_START + "\n") or not block_lf.rstrip("\n").endswith(MARKER_END):
        raise ValueError(f"Block missing pawstack markers for {path_label}")

    if existing is None or existing == "":
        return block_lf

    norm = paw_build.normalize_lf(existing)
    starts = [m.start() for m in re.finditer(rf"^{re.escape(MARKER_START)}$", norm, flags=re.MULTILINE)]
    ends = [m.end() for m in re.finditer(rf"^{re.escape(MARKER_END)}$", norm, flags=re.MULTILINE)]

    if len(starts) == 0 and len(ends) == 0:
        sep = "" if norm.endswith("\n\n") else ("\n" if norm.endswith("\n") else "\n\n")
        return norm + sep + block_lf
    if len(starts) == 1 and len(ends) == 1 and starts[0] < ends[0]:
        end_pos = ends[0]
        if end_pos < len(norm) and norm[end_pos] == "\n":
            end_pos += 1
        return norm[: starts[0]] + block_lf + norm[end_pos:]
    raise ValueError(
        f"Malformed pawstack markers in {path_label} (found {len(starts)} start, {len(ends)} end); repair manually."
    )


def strip_marked_block(existing: str, path_label: str) -> str | None:
    """Remove only the pawstack marked block; return None if file becomes empty."""
    norm = paw_build.normalize_lf(existing)
    starts = [m.start() for m in re.finditer(rf"^{re.escape(MARKER_START)}$", norm, flags=re.MULTILINE)]
    ends = [m.end() for m in re.finditer(rf"^{re.escape(MARKER_END)}$", norm, flags=re.MULTILINE)]
    if len(starts) == 0 and len(ends) == 0:
        return norm
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError(f"Malformed pawstack markers in {path_label}; refusing to edit.")
    start_pos = starts[0]
    end_pos = ends[0]
    if end_pos < len(norm) and norm[end_pos] == "\n":
        end_pos += 1
    before = norm[:start_pos]
    after = norm[end_pos:]
    if before.endswith("\n\n") and after == "":
        before = before[:-1]
    elif before == "" and after.startswith("\n"):
        after = after.lstrip("\n")
    combined = before + after
    return None if combined.strip() == "" else combined


def _known_hook_shims() -> frozenset[str]:
    """Python shim file names referenced by any adapter's hooks block (plus historical ones)."""
    shims = {"antigravity.py", "claude_code.py", "qoder.py", "zcode.py", "workbuddy.py", "mcode.py"}
    for host in paw_build.discover_harness_ids(paw_build.REPO_ROOT):
        try:
            manifest = json.loads(paw_build.read_utf8(paw_build.REPO_ROOT / "adapters" / host / "manifest.json"))
        except (OSError, ValueError):
            continue
        shim = str((manifest.get("hooks") or {}).get("shim") or "")
        if shim.endswith(".py") and shim != "cli_gate.py":
            shims.add(shim)
    return frozenset(shims)


_HOOK_SHIMS = _known_hook_shims()


def _is_pawstack_hook_entry(entry: Any) -> bool:
    raw = json.dumps(entry)
    return PAWSTACK_HOOK_TAG in raw and any(shim in raw for shim in _HOOK_SHIMS)


def _manifest_for(host: str | None, root: Path | None = None) -> dict[str, Any] | None:
    if not host:
        return None
    path = (root or paw_build.REPO_ROOT) / "adapters" / host / "manifest.json"
    if not path.is_file():
        return None
    return json.loads(paw_build.read_utf8(path))


def _hook_style(host: str | None) -> str:
    manifest = _manifest_for(host)
    hook_merge = ((manifest or {}).get("install") or {}).get("hook_merge") or {}
    if hook_merge.get("style"):
        return str(hook_merge["style"])
    return "named" if host == "antigravity" else "claude"


def _dump_json_config(obj: Any) -> bytes:
    # ensure_ascii=False keeps non-ASCII values in the user's settings readable (no \\uXXXX rewrite).
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def merge_hook_settings(existing_raw: str | None, patch_cfg: dict[str, Any], host: str) -> dict[str, Any]:
    """Idempotently merge pawstack hooks into settings.json or Antigravity hooks.json without clobbering user entries."""
    base: dict[str, Any] = json.loads(existing_raw) if existing_raw and existing_raw.strip() else {}
    if not isinstance(base, dict):
        raise ValueError(f"Existing hook config for {host} is not a JSON object")

    if _hook_style(host) == "named":
        # Named style (Antigravity hooks.json): top-level named hook keys (e.g. "pawstack": {...}).
        for hook_name, hook_spec in patch_cfg.items():
            base[hook_name] = hook_spec
        return base

    if "env" in patch_cfg:
        env_obj = dict(base.get("env", {})) if isinstance(base.get("env"), dict) else {}
        for k, v in patch_cfg["env"].items():
            env_obj.setdefault(k, v)
        base["env"] = env_obj

    hooks_obj = dict(base.get("hooks", {})) if isinstance(base.get("hooks"), dict) else {}
    for event_name, new_entries in patch_cfg.get("hooks", {}).items():
        current = hooks_obj.get(event_name, [])
        if not isinstance(current, list):
            current = []
        kept = [item for item in current if not _is_pawstack_hook_entry(item)]
        hooks_obj[event_name] = kept + list(new_entries)
    base["hooks"] = hooks_obj
    return base


def strip_hook_settings(existing_raw: str, host: str | None = None) -> dict[str, Any]:
    base = json.loads(existing_raw)
    if not isinstance(base, dict):
        return base
    if _hook_style(host) == "named":
        base.pop("pawstack", None)
        for key in list(base.keys()):
            if _is_pawstack_hook_entry(base[key]):
                base.pop(key, None)
        return base
    hooks_obj = base.get("hooks")
    if isinstance(hooks_obj, dict):
        cleaned: dict[str, Any] = {}
        for event_name, entries in hooks_obj.items():
            if not isinstance(entries, list):
                cleaned[event_name] = entries
                continue
            kept = [item for item in entries if not _is_pawstack_hook_entry(item)]
            if kept:
                cleaned[event_name] = kept
        if cleaned:
            base["hooks"] = cleaned
        else:
            base.pop("hooks", None)
    return base


def _expand_target(raw: str) -> Path:
    return Path(os.path.expanduser(raw))


def default_target_dir(host: str) -> Path:
    """Resolve the install target from adapters/<host>/manifest.json `install`.

    Order: the first set `target_env` variable (+ optional suffix), then `default_target`,
    then the first existing `fallback_targets` entry when the default does not exist.
    """
    manifest = _manifest_for(host)
    if manifest is None:
        raise ValueError(f"Unknown harness {host!r}: adapters/{host}/manifest.json not found")
    inst = manifest.get("install") or {}
    for env_spec in inst.get("target_env", []):
        val = os.environ.get(str(env_spec.get("var", "")), "").strip()
        if val:
            suffix = str(env_spec.get("suffix") or "").strip("/")
            return Path(val) / suffix if suffix else Path(val)
    default = _expand_target(str(inst["default_target"]))
    if not default.exists():
        for fb in inst.get("fallback_targets", []):
            fb_path = _expand_target(str(fb))
            if fb_path.exists():
                return fb_path
    return default


def profile_dirs(target_dir: Path, host: str | None) -> list[Path]:
    """Existing per-profile directories under <target>/<install.profiles_subdir>/ (e.g. Hermes profiles)."""
    manifest = _manifest_for(host)
    subdir = ((manifest or {}).get("install") or {}).get("profiles_subdir")
    if not subdir:
        return []
    profiles_root = target_dir.resolve() / str(subdir)
    if not profiles_root.is_dir():
        return []
    return [
        child
        for child in sorted(profiles_root.iterdir())
        if child.is_dir() and not child.is_symlink() and not child.name.startswith(".")
    ]


def install_git_hooks(
    repo_dir: Path,
    installed_hooks_dir: Path,
    dry_run: bool,
    actions: list[str],
) -> list[str]:
    """Install per-repo pre-commit and pre-push wrappers chaining any existing hooks."""
    git_hooks_dir = (
        repo_dir / ".git" / "hooks"
        if (repo_dir / ".git").is_dir()
        else repo_dir / ".pawstack" / "git-hooks"
    )
    hooks_posix = installed_hooks_dir.resolve().as_posix()
    written: list[str] = []

    for hook_name, py_script in (("pre-commit", "pre_commit.py"), ("pre-push", "pre_push.py")):
        dest = git_hooks_dir / hook_name
        chain_file = git_hooks_dir / f"{hook_name}.pre-pawstack"
        wrapper = (
            "#!/usr/bin/env bash\n"
            "# PAWSTACK-MANAGED GIT HOOK — chains prior hook if present.\n"
            "set -e\n"
            f'if [ -x "{chain_file.as_posix()}" ]; then "{chain_file.as_posix()}" "$@"; fi\n'
            f'python -B "{hooks_posix}/git/{py_script}" "$@"\n'
        ).encode("utf-8")

        if dest.exists() and not dest.is_symlink():
            cur = dest.read_bytes()
            if b"PAWSTACK-MANAGED GIT HOOK" not in cur:
                actions.append(f"chain existing git hook: {dest} -> {chain_file}")
                if not dry_run:
                    atomic_write_bytes(chain_file, cur)
            elif cur == wrapper:
                actions.append(f"unchanged git hook: {dest}")
                written.append(dest.as_posix())
                continue
        actions.append(f"write git hook: {dest}")
        if not dry_run:
            atomic_write_bytes(dest, wrapper)
            try:
                os.chmod(dest, 0o755)
            except OSError:
                pass
        written.append(dest.as_posix())

    if not (repo_dir / ".git").is_dir():
        actions.append(f"note: run `git -C \"{repo_dir.as_posix()}\" config core.hooksPath \"{git_hooks_dir.as_posix()}\"`")
    return written


def load_ledger(target_dir: Path) -> dict[str, Any] | None:
    ledger_path = target_dir / LEDGER_NAME
    if not ledger_path.is_file():
        return None
    return json.loads(ledger_path.read_text(encoding="utf-8"))


def _source_label(entry: dict[str, Any] | None) -> str:
    if not entry:
        return "none"
    return str(entry.get("rev") or entry.get("kind") or "?")[:12]


def _source_change(old: dict[str, Any] | None, new: dict[str, Any] | None) -> str:
    old_label, new_label = _source_label(old), _source_label(new)
    if old and new and old_label == new_label:
        old_sha = str(old.get("manifest_sha256", "?"))[:12]
        new_sha = str(new.get("manifest_sha256", "?"))[:12]
        return f"{old_label} manifest {old_sha} -> {new_sha}"
    return f"{old_label} -> {new_label}"


def _remove_empty_parents(path: Path, stop: Path) -> None:
    while path != stop and path.is_relative_to(stop) and path.is_dir() and not any(path.iterdir()):
        path.rmdir()
        path = path.parent


def _bundle_skills(files: dict[str, bytes], skills_subdir: str) -> set[str]:
    """Skill names shipped by a bundle: each direct `<skills_subdir>/<skill>/SKILL.md` entry point only."""
    prefix = tuple(part for part in skills_subdir.strip("/").split("/") if part)
    names = set()
    for rel in files:
        parts = Path(rel).parts
        if len(parts) == len(prefix) + 2 and parts[:len(prefix)] == prefix and parts[-1] == "SKILL.md":
            names.add(parts[-2])
    return names


def _pack_set(pack_arg: str) -> frozenset[str]:
    return frozenset(part.strip() for part in pack_arg.split(",") if part.strip())


def _skill_owners(
    root: Path, packs_data: dict[str, Any], host: str, pack_arg: str, bundle_skills: set[str], toolkits: list[Any] | None
) -> dict[str, str]:
    """Who owns each installed skill: "builtin" for pawstack's own catalog, "toolkit:<source>" for a sourced pack.

    Only the toolkit packs this host and `--pack` actually select count; unselected packs of the same source do not.
    """
    builtin = {s for info in packs_data["packs"].values() for s in info["skills"]}
    merged, _ = paw_build.merge_toolkits(root, packs_data, toolkits or [], selected_packs=[])
    selected_packs = paw_build.select_packs(merged, pack_arg, host=host)
    from_toolkit: dict[str, str] = {}
    for kit in toolkits or []:
        for pack, info in kit.packs.items():
            if f"{kit.name}:{pack}" in selected_packs:
                for skill in info.get("skills", []):
                    from_toolkit[skill] = f"toolkit:{kit.name}"
    return {skill: ("builtin" if skill in builtin else from_toolkit.get(skill, "unknown")) for skill in sorted(bundle_skills)}


def run_install(
    root: Path,
    host: str,
    pack_arg: str,
    target_dir: Path,
    repo_dir: Path | None,
    dry_run: bool,
    toolkits: list[Any] | None = None,
    allow_removed_skills: bool = False,
) -> int:
    target_dir = target_dir.resolve()
    manifest, _ = paw_build.load_adapter(root, host)
    rules_rel = manifest["paths"]["rules_file"]
    bundle = paw_build.build_host_bundle(root, host, pack_arg, install_root=target_dir, toolkits=toolkits)
    packs_data = paw_build.load_packs(root)
    for line in paw_build.pack_recommend_warnings(packs_data, pack_arg, host):
        print(line, file=sys.stderr)

    prior_ledger = load_ledger(target_dir) or {}
    prior_files: dict[str, str] = dict(prior_ledger.get("files", {}))
    actions: list[str] = []
    prior_sources: dict[str, Any] = prior_ledger.get("sources") or {}
    new_sources: dict[str, Any] = json.loads(bundle["build-manifest.json"]).get("sources") or {}
    skills_subdir = manifest["paths"]["skills_subdir"].strip("/")
    new_skills = _bundle_skills(bundle, skills_subdir)
    new_owners = _skill_owners(root, packs_data, host, pack_arg, new_skills, toolkits)
    prior_owners: dict[str, str] | None = prior_ledger.get("skill_owners")
    if (prior_ledger and not allow_removed_skills and _pack_set(str(prior_ledger.get("packs", ""))) == _pack_set(pack_arg)):
        prior_skills = set(prior_ledger.get("skills") or _bundle_skills({rel: b"" for rel in prior_files}, skills_subdir))
        if prior_owners is None and not prior_sources:
            prior_owners = {skill: "builtin" for skill in prior_skills}
        protected = []
        for skill in sorted(prior_skills - new_skills):
            owner = (prior_owners or {}).get(skill)
            if owner == "builtin" or owner is None:
                protected.append(skill)
            elif owner.startswith("toolkit:") and prior_sources.get(owner.split(":", 1)[1]) == new_sources.get(owner.split(":", 1)[1]):
                protected.append(skill)
        bundle_hashes = {rel: sha256_bytes(data) for rel, data in bundle.items()}

        def unchanged_toolkit(skill: str) -> bool:
            new_owner = new_owners.get(skill, "")
            if not new_owner.startswith("toolkit:"):
                return False
            source = new_owner.split(":", 1)[1]
            if source not in prior_sources or prior_sources.get(source) != new_sources.get(source):
                return False
            prefix = f"{skills_subdir}/{skill}/"
            prior = {rel: sha for rel, sha in prior_files.items() if rel.startswith(prefix)}
            return prior == {rel: sha for rel, sha in bundle_hashes.items() if rel.startswith(prefix)}

        replaced = []
        for skill in sorted(prior_skills & new_skills):
            owner = (prior_owners or {}).get(skill)
            new_owner = new_owners.get(skill, "")
            if new_owner == owner or new_owner == "builtin":
                continue
            if owner == "builtin":
                replaced.append(f"{skill} (built-in -> {new_owner})")
            elif owner is None:
                if not unchanged_toolkit(skill):
                    replaced.append(f"{skill} (unknown (earlier ledger) -> {new_owner})")
            else:
                replaced.append(f"{skill} ({owner} -> {new_owner})")
        if protected or replaced:
            what = []
            if protected:
                what.append("remove installed skill(s) " + ", ".join(protected))
            if replaced:
                what.append("replace built-in skill(s) " + ", ".join(replaced))
            raise RuntimeError(
                "Refusing to " + " and ".join(what) + " while installing the same packs: a built-in skill folder is "
                "missing from this checkout, or a toolkit source did not change (an earlier ledger cannot tell a "
                "retired toolkit skill from a missing one); restore them, or re-run with --allow-removed-skills if the "
                "change is intended"
            )
    for name in sorted(set(prior_sources) | set(new_sources)):
        old, new = prior_sources.get(name), new_sources.get(name)
        if old != new:
            actions.append(f"source {name}: {_source_change(old, new)}")
    new_ledger_files: dict[str, str] = {}

    # Guardrail: never touch forbidden user files (SOUL.md, preferences.yaml)
    for rel in bundle:
        if Path(rel).name in FORBIDDEN_FILES:
            raise RuntimeError(f"Refusing to emit forbidden user file: {rel}")

    # 1. Rules file: marker-bounded merge
    rules_dest = target_dir / rules_rel
    existing_rules = rules_dest.read_text(encoding="utf-8-sig") if rules_dest.is_file() else None
    merged_rules = merge_marked_block(existing_rules, bundle[rules_rel].decode("utf-8"), str(rules_dest))
    merged_rules_bytes = merged_rules.encode("utf-8")
    if existing_rules is not None and paw_build.normalize_lf(existing_rules).encode("utf-8") == merged_rules_bytes:
        actions.append(f"unchanged rules: {rules_rel}")
    else:
        actions.append(f"merge rules: {rules_rel}")
        if not dry_run:
            atomic_write_bytes(rules_dest, merged_rules_bytes)

    # 2. All other bundle files (copy-swap with ownership check)
    skip_direct = {rules_rel}
    hook_merge = (manifest.get("install") or {}).get("hook_merge") or {}
    if hook_merge.get("file") and hook_merge.get("file") == hook_merge.get("patch") and hook_merge["file"] in bundle:
        # The live config file is merged (step 3), never overwritten wholesale.
        skip_direct.add(hook_merge["file"])

    for rel, data in sorted(bundle.items()):
        if rel in skip_direct:
            continue
        dest = target_dir / rel
        if dest.is_symlink():
            raise RuntimeError(f"Refusing symlink destination: {dest}")
        new_sha = sha256_bytes(data)
        if dest.is_file():
            cur_bytes = dest.read_bytes()
            cur_sha = sha256_bytes(cur_bytes)
            if cur_sha == new_sha:
                new_ledger_files[rel] = new_sha
                continue
            if rel in prior_files and cur_sha != prior_files[rel]:
                backup = dest.with_name(f"{dest.name}.edited-{int(time.time())}")
                actions.append(f"backup user-edited file: {rel} -> {backup.name}")
                if not dry_run:
                    atomic_write_bytes(backup, cur_bytes)
            elif rel not in prior_files:
                raise RuntimeError(
                    f"Unowned file already exists at {dest} (not in {LEDGER_NAME}); move it aside before installing."
                )
        actions.append(f"write: {rel}")
        if not dry_run:
            atomic_write_bytes(dest, data)
            if dest.suffix == ".sh" or dest.name in ("pre-commit", "pre-push"):
                try:
                    os.chmod(dest, 0o755)
                except OSError:
                    pass
        new_ledger_files[rel] = new_sha

    # 3. Merge live hook config (manifest install.hook_merge: settings.json or named hooks.json)
    live_hook_cfg_rel: str | None = None
    hook_patch_src: str | None = None
    if hook_merge.get("file") and hook_merge.get("patch") in bundle:
        live_hook_cfg_rel = str(hook_merge["file"])
        hook_patch_src = str(hook_merge["patch"])

    if live_hook_cfg_rel and hook_patch_src:
        settings_dest = target_dir / live_hook_cfg_rel
        existing_settings = settings_dest.read_text(encoding="utf-8-sig") if settings_dest.is_file() else None
        patch_cfg = json.loads(bundle[hook_patch_src].decode("utf-8"))
        merged_cfg = merge_hook_settings(existing_settings, patch_cfg, host)
        merged_bytes = _dump_json_config(merged_cfg)
        if existing_settings is not None and paw_build.normalize_lf(existing_settings).encode("utf-8") == merged_bytes:
            actions.append(f"unchanged hook settings: {live_hook_cfg_rel}")
        else:
            actions.append(f"merge hook settings: {live_hook_cfg_rel}")
            if not dry_run:
                atomic_write_bytes(settings_dest, merged_bytes)

    # 4. Prune files owned in prior ledger that are no longer in this pack selection
    for old_rel, old_sha in sorted(prior_files.items()):
        if old_rel in new_ledger_files:
            continue
        old_dest = target_dir / old_rel
        if old_dest.is_file() and not old_dest.is_symlink():
            cur_bytes = old_dest.read_bytes()
            if sha256_bytes(cur_bytes) == old_sha:
                actions.append(f"prune retired file: {old_rel}")
                if not dry_run:
                    old_dest.unlink()
                    _remove_empty_parents(old_dest.parent, target_dir)
            else:
                backup = old_dest.with_name(f"{old_dest.name}.edited-{int(time.time())}")
                actions.append(f"preserve edited retired file: {old_rel} -> {backup.name}")
                if not dry_run:
                    atomic_write_bytes(backup, cur_bytes)
                    old_dest.unlink()

    # 5. Optional per-repo git hooks
    git_hooks_written: list[str] = []
    if repo_dir is not None:
        git_hooks_written = install_git_hooks(repo_dir.resolve(), target_dir / "hooks", dry_run, actions)

    # 6. Write SHA-256 ledger
    ledger_obj = {
        "schema_version": 1,
        "host": host,
        "packs": pack_arg,
        "rules_file": rules_rel,
        "rules_block_sha256": sha256_bytes(bundle[rules_rel]),
        "live_hook_config": live_hook_cfg_rel,
        "git_hooks": git_hooks_written,
        "files": new_ledger_files,
        "skills": sorted(new_skills),
        "skill_owners": new_owners,
    }
    if new_sources:
        ledger_obj["sources"] = new_sources
    ledger_bytes = (json.dumps(ledger_obj, indent=2) + "\n").encode("utf-8")
    ledger_path = target_dir / LEDGER_NAME
    if not (ledger_path.is_file() and ledger_path.read_bytes() == ledger_bytes):
        actions.append(f"write ledger: {LEDGER_NAME}")
        if not dry_run:
            atomic_write_bytes(ledger_path, ledger_bytes)

    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}pawstack install ({host}, pack={pack_arg}) -> {target_dir}")
    changed = [a for a in actions if not a.startswith("unchanged")]
    print(f"{prefix}  files tracked: {len(new_ledger_files)}, actions: {len(changed)} changed / {len(actions)} total")
    for line in changed:
        print(f"  - {line}")
    note = (manifest.get("install") or {}).get("post_install_note")
    if note and not dry_run:
        print(f"{prefix}  next: {note}")
    return 0


def run_uninstall(target_dir: Path, dry_run: bool) -> int:
    target_dir = target_dir.resolve()
    ledger = load_ledger(target_dir)
    if ledger is None:
        print(f"No {LEDGER_NAME} found in {target_dir}; nothing to uninstall.")
        return 0

    actions: list[str] = []
    # 1. Strip marked block from rules file
    rules_rel = ledger.get("rules_file")
    if rules_rel:
        rules_dest = target_dir / rules_rel
        if rules_dest.is_file() and not rules_dest.is_symlink():
            stripped = strip_marked_block(rules_dest.read_text(encoding="utf-8-sig"), str(rules_dest))
            if stripped is None:
                actions.append(f"remove rules file (pawstack-only): {rules_rel}")
                if not dry_run:
                    rules_dest.unlink()
            else:
                actions.append(f"strip pawstack block from rules: {rules_rel}")
                if not dry_run:
                    atomic_write_bytes(rules_dest, stripped.encode("utf-8"))

    # 2. Strip pawstack hook entries from merged settings.json
    live_cfg = ledger.get("live_hook_config")
    if live_cfg:
        cfg_dest = target_dir / live_cfg
        if cfg_dest.is_file() and not cfg_dest.is_symlink():
            cleaned = strip_hook_settings(cfg_dest.read_text(encoding="utf-8-sig"), host=ledger.get("host"))
            actions.append(f"strip pawstack hooks from: {live_cfg}")
            if not dry_run:
                if not cleaned:
                    cfg_dest.unlink()
                else:
                    atomic_write_bytes(cfg_dest, _dump_json_config(cleaned))

    # 3. Remove owned files (preserving any user-edited copies)
    for rel, expected_sha in sorted(ledger.get("files", {}).items()):
        dest = target_dir / rel
        if not dest.is_file() or dest.is_symlink():
            continue
        cur_bytes = dest.read_bytes()
        if sha256_bytes(cur_bytes) == expected_sha:
            actions.append(f"remove: {rel}")
            if not dry_run:
                dest.unlink()
        else:
            backup = dest.with_name(f"{dest.name}.edited-{int(time.time())}")
            actions.append(f"preserve edited file: {rel} -> {backup.name}")
            if not dry_run:
                atomic_write_bytes(backup, cur_bytes)
                dest.unlink()

    # 4. Remove empty directories created under target_dir
    if not dry_run:
        for d in sorted(target_dir.rglob("*"), reverse=True):
            if d.is_dir() and not d.is_symlink():
                try:
                    if not any(d.iterdir()):
                        d.rmdir()
                except OSError:
                    pass
        ledger_path = target_dir / LEDGER_NAME
        if ledger_path.is_file():
            ledger_path.unlink()

    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}pawstack uninstall ({ledger.get('host', 'unknown')}) <- {target_dir}")
    for line in actions:
        print(f"  - {line}")
    return 0


def run_status(target_dir: Path) -> int:
    target_dir = target_dir.resolve()
    ledger = load_ledger(target_dir)
    if ledger is None:
        print(f"status: not installed ({target_dir / LEDGER_NAME} missing)")
        return 1
    missing = 0
    modified = 0
    for rel, expected_sha in ledger.get("files", {}).items():
        p = target_dir / rel
        if not p.is_file():
            missing += 1
        elif sha256_bytes(p.read_bytes()) != expected_sha:
            modified += 1
    sources = " ".join(
        f"{name}@{(entry.get('rev') or entry.get('kind', '?'))[:12]}" for name, entry in sorted((ledger.get("sources") or {}).items())
    )
    print(
        f"host={ledger.get('host')} packs={ledger.get('packs')} " + (f"sources={sources} " if sources else "") + 
        f"files={len(ledger.get('files', {}))} missing={missing} modified={modified} target={target_dir}"
    )
    return 0 if missing == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotent pawstack installer for every configured harness.")
    parser.add_argument("--host", choices=paw_build.HARNESS_IDS, help="Target harness ID")
    parser.add_argument("--pack", default="core", help="Packs to install: core (default), all, or comma-separated list")
    parser.add_argument("--target-dir", default=None, help="Install destination directory")
    parser.add_argument("--repo-dir", default=None, help="Optional git repo path for per-repo git hook chaining")
    parser.add_argument("--root", default=None, help="Source repository root (default: parent of scripts/)")
    parser.add_argument("--dry-run", action="store_true", help="Print planned changes without writing")
    parser.add_argument(
        "--allow-removed-skills",
        action="store_true",
        help="Allow a reinstall of the same packs to drop skills an earlier install had; without it a missing skill folder stops the install",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove ledger-owned pawstack files & marked blocks")
    parser.add_argument("--status", action="store_true", help="Inspect installation ledger health")
    parser.add_argument("--sources", default=None, help="Private external pack sources file (see scripts/sources.py)")
    parser.add_argument("--sources-cache", default=None, help="Cache dir for fetched git sources")
    parser.add_argument(
        "--all-profiles",
        action="store_true",
        help="Also apply install/--status/--uninstall to every profile under <target-dir>/<profiles_subdir>/ "
        "(adapters that declare install.profiles_subdir, e.g. hermes)",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    if args.all_profiles:
        if not args.host:
            parser.error("--all-profiles requires --host")
        if not ((_manifest_for(args.host, root) or {}).get("install") or {}).get("profiles_subdir"):
            parser.error(f"--all-profiles is not supported for --host {args.host} (no install.profiles_subdir)")

    def _targets(base: Path) -> list[Path]:
        return [base] + (profile_dirs(base, args.host) if args.all_profiles else [])

    if args.status:
        if not args.target_dir and not args.host:
            parser.error("--status requires --target-dir or --host")
        tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
        return max(run_status(t) for t in _targets(tdir))

    if args.uninstall:
        if not args.target_dir and not args.host:
            parser.error("--uninstall requires --target-dir or --host")
        tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
        # Profiles first, so a failure in the base never strands profile installs.
        targets = _targets(tdir)
        return max(run_uninstall(t, dry_run=args.dry_run) for t in targets[1:] + targets[:1])

    if not args.host:
        parser.error("--host is required for installation")
    tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
    rdir = Path(args.repo_dir) if args.repo_dir else None
    try:
        toolkits = (
            paw_sources.resolve_all(Path(args.sources), Path(args.sources_cache) if args.sources_cache else None)
            if args.sources
            else None
        )
        rc = 0
        for i, target in enumerate(_targets(tdir)):
            rc = max(
                rc,
                run_install(
                    root, args.host, args.pack, target, rdir if i == 0 else None, dry_run=args.dry_run, toolkits=toolkits,
                    allow_removed_skills=args.allow_removed_skills,
                ),
            )
        return rc
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
