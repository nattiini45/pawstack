#!/usr/bin/env python3
"""Idempotent, SHA-256 ledger-tracked installer for pawstack across all 6 harnesses.

Zero external dependencies (Python 3.10+ stdlib only).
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


def _is_pawstack_hook_entry(entry: Any) -> bool:
    raw = json.dumps(entry)
    return PAWSTACK_HOOK_TAG in raw and (
        "antigravity.py" in raw or "claude_code.py" in raw or "qoder.py" in raw or "zcode.py" in raw
    )


def merge_hook_settings(existing_raw: str | None, patch_cfg: dict[str, Any], host: str) -> dict[str, Any]:
    """Idempotently merge pawstack hooks into settings.json or Antigravity hooks.json without clobbering user entries."""
    base: dict[str, Any] = json.loads(existing_raw) if existing_raw and existing_raw.strip() else {}
    if not isinstance(base, dict):
        raise ValueError(f"Existing hook config for {host} is not a JSON object")

    if host == "antigravity":
        # Antigravity hooks.json uses top-level named hook keys (e.g. "pawstack": {...}).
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
    if host == "antigravity":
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


def default_target_dir(host: str) -> Path:
    home = Path.home()
    mapping = {
        "claude-code": home / ".claude",
        "antigravity": home / ".gemini" / "config",
        "hermes": Path(os.environ.get("HERMES_HOME", str(home / ".hermes"))),
        "qoder": home / ".qoder",
        "zcode": home / ".zcode",
        "capy": home / ".capy" / "pawstack",
    }
    return mapping[host]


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


def run_install(
    root: Path,
    host: str,
    pack_arg: str,
    target_dir: Path,
    repo_dir: Path | None,
    dry_run: bool,
) -> int:
    target_dir = target_dir.resolve()
    manifest, _ = paw_build.load_adapter(root, host)
    rules_rel = manifest["paths"]["rules_file"]
    bundle = paw_build.build_host_bundle(root, host, pack_arg, install_root=target_dir)

    prior_ledger = load_ledger(target_dir) or {}
    prior_files: dict[str, str] = dict(prior_ledger.get("files", {}))
    actions: list[str] = []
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
    if host == "antigravity" and "hooks.json" in bundle:
        skip_direct.add("hooks.json")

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

    # 3. Merge live hook config into settings.json (Claude Code / Qoder) or hooks.json (Antigravity)
    live_hook_cfg_rel: str | None = None
    hook_patch_src: str | None = None
    if host in ("claude-code", "qoder") and "settings.hooks.json" in bundle:
        live_hook_cfg_rel = "settings.json"
        hook_patch_src = "settings.hooks.json"
    elif host == "antigravity" and "hooks.json" in bundle:
        live_hook_cfg_rel = "hooks.json"
        hook_patch_src = "hooks.json"

    if live_hook_cfg_rel and hook_patch_src:
        settings_dest = target_dir / live_hook_cfg_rel
        existing_settings = settings_dest.read_text(encoding="utf-8-sig") if settings_dest.is_file() else None
        patch_cfg = json.loads(bundle[hook_patch_src].decode("utf-8"))
        merged_cfg = merge_hook_settings(existing_settings, patch_cfg, host)
        merged_bytes = (json.dumps(merged_cfg, indent=2) + "\n").encode("utf-8")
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
    }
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
    if host == "hermes":
        print(f"{prefix}  next: enable plugin via `hermes plugins enable pawstack-guard` (and `hermes -p <name> plugins enable pawstack-guard` per named profile)")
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
                    atomic_write_bytes(cfg_dest, (json.dumps(cleaned, indent=2) + "\n").encode("utf-8"))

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
    print(
        f"host={ledger.get('host')} packs={ledger.get('packs')} "
        f"files={len(ledger.get('files', {}))} missing={missing} modified={modified} target={target_dir}"
    )
    return 0 if missing == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotent pawstack installer across all 6 harnesses.")
    parser.add_argument("--host", choices=paw_build.HARNESS_IDS, help="Target harness ID")
    parser.add_argument("--pack", default="core", help="Packs to install: core (default), all, or comma-separated list")
    parser.add_argument("--target-dir", default=None, help="Install destination directory")
    parser.add_argument("--repo-dir", default=None, help="Optional git repo path for per-repo git hook chaining")
    parser.add_argument("--root", default=None, help="Source repository root (default: parent of scripts/)")
    parser.add_argument("--dry-run", action="store_true", help="Print planned changes without writing")
    parser.add_argument("--uninstall", action="store_true", help="Remove ledger-owned pawstack files & marked blocks")
    parser.add_argument("--status", action="store_true", help="Inspect installation ledger health")
    parser.add_argument(
        "--all-profiles",
        action="store_true",
        help="For --host hermes, also apply to every existing profile under <target-dir>/profiles/*/",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent

    if args.status:
        if not args.target_dir and not args.host:
            parser.error("--status requires --target-dir or --host")
        tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
        return run_status(tdir)

    if args.uninstall:
        if not args.target_dir and not args.host:
            parser.error("--uninstall requires --target-dir or --host")
        tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
        return run_uninstall(tdir, dry_run=args.dry_run)

    if not args.host:
        parser.error("--host is required for installation")
    tdir = Path(args.target_dir) if args.target_dir else default_target_dir(args.host)
    rdir = Path(args.repo_dir) if args.repo_dir else None
    try:
        rc = run_install(root, args.host, args.pack, tdir, rdir, dry_run=args.dry_run)
        if rc == 0 and args.all_profiles and args.host == "hermes":
            profiles_root = tdir.resolve() / "profiles"
            if profiles_root.is_dir():
                for child in sorted(profiles_root.iterdir()):
                    if child.is_dir() and not child.is_symlink() and not child.name.startswith("."):
                        prof_rc = run_install(root, args.host, args.pack, child, None, dry_run=args.dry_run)
                        if prof_rc != 0:
                            rc = prof_rc
        return rc
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
