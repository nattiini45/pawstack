#!/usr/bin/env python3
"""External pack sources: toolkits outside this repo that ship pawstack-format skills.

Zero external dependencies (Python 3.10+ stdlib only).

A private sources file (never committed) names each source:

    {"schema_version": 1, "sources": {
      "<name>": {"git": "<url>", "rev": "<40-hex commit>"},
      "<name>": {"path": "<local checkout>"}}}

A source's root holds `pawstack-pack.json` and `skills/<skill>/SKILL.md`. Only those files and the
support files build.py ships beside each listed SKILL.md are read. Git sources are fetched at the pinned commit into a per-rev cache with hooks, submodules
and LFS filters disabled; nothing from a source runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TOOLKIT_MANIFEST = "pawstack-pack.json"
DEFAULT_CACHE_DIR = Path("~/.cache/pawstack/sources")
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
REV_RE = re.compile(r"[0-9a-f]{40}\Z")


@dataclass(frozen=True)
class Toolkit:
    name: str
    kind: str
    root: Path
    rev: str | None
    manifest_sha256: str
    packs: dict[str, dict[str, Any]]
    entry_skill: str | None
    manual_only: list[str] = field(default_factory=list)

    def skill_file(self, skill: str) -> Path:
        return self.root / "skills" / skill / "SKILL.md"

    def ledger_entry(self) -> dict[str, Any]:
        entry: dict[str, Any] = {"kind": self.kind, "manifest_sha256": self.manifest_sha256}
        if self.rev:
            entry["rev"] = self.rev
        return entry


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return {str: "string", list: "array"}.get(type(value), type(value).__name__)


def load_sources(path: Path) -> dict[str, dict[str, str]]:
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: not valid JSON ({exc}); expected a JSON object with schema_version 1 and 'sources'") from None
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level is a JSON {_json_type(data)}; expected a JSON object with schema_version 1 and 'sources'")
    if data.get("schema_version") != 1 or not isinstance(data.get("sources"), dict):
        raise ValueError(f"{path}: expected schema_version 1 and a 'sources' object")
    out: dict[str, dict[str, str]] = {}
    for name, spec in data["sources"].items():
        if not NAME_RE.match(name):
            raise ValueError(f"{path}: source name {name!r} must match {NAME_RE.pattern}")
        if not isinstance(spec, dict) or ("git" in spec) == ("path" in spec):
            raise ValueError(f"{path}: source {name!r} needs exactly one of 'git' or 'path'")
        if "git" in spec and not REV_RE.match(str(spec.get("rev", ""))):
            raise ValueError(f"{path}: source {name!r} 'rev' must be a full 40-hex commit sha, not a branch or tag")
        out[name] = {k: str(v) for k, v in spec.items()}
    return out


_GIT_SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "protocol.file.allow=always", "-c", "submodule.recurse=false"]
_GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *_GIT_SAFE, *args], cwd=cwd, capture_output=True, text=True, env={**os.environ, **_GIT_ENV}
    )


def _git_error_text(stderr: str, url: str | None = None) -> str:
    if url and "@" in url.split("://", 1)[-1] and ":" in url.split("://", 1)[-1].split("@", 1)[0]:
        return "git output withheld because the source URL contains credentials; use the machine's git credential helper instead"
    text = " ".join(line.strip() for line in stderr.splitlines() if line.strip())
    return re.sub(r"://[^\s'\"]*@", "://***@", text) or "no error output"


def _verify_checkout(dest: Path, rev: str) -> bool:
    head = _git(["rev-parse", "HEAD"], dest)
    dirty = _git(["status", "--porcelain", "--ignored", "--untracked-files=all"], dest)
    return head.returncode == 0 and head.stdout.strip() == rev and dirty.returncode == 0 and not dirty.stdout.strip()


def _run_git(name: str, url: str, args: list[str], cwd: Path) -> None:
    res = _git(args, cwd)
    if res.returncode != 0:
        raise RuntimeError(f"source {name}: git {args[0]} failed: {_git_error_text(res.stderr, url)}")


def fetch_git(name: str, url: str, rev: str, cache_dir: Path) -> Path:
    dest = cache_dir / name / rev
    if dest.is_dir():
        if _verify_checkout(dest, rev):
            return dest
        raise RuntimeError(f"source {name}: cached checkout {dest} is modified or not at {rev}; delete it to refetch")
    tmp = cache_dir / name / f".tmp-{rev}-{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        _run_git(name, url, ["init", "-q"], tmp)
        if _git(["fetch", "-q", "--depth", "1", "--no-tags", url, rev], tmp).returncode != 0:
            _run_git(name, url, ["fetch", "-q", "--no-tags", url, "+refs/heads/*:refs/pawstack/heads/*", "+refs/tags/*:refs/pawstack/tags/*"], tmp)
            if _git(["rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"], tmp).returncode != 0:
                raise RuntimeError(f"source {name}: rev {rev} not found in the source's branches or tags")
        _run_git(name, url, ["checkout", "-q", "--detach", rev], tmp)
        if not _verify_checkout(tmp, rev):
            raise RuntimeError(f"source {name}: checkout does not match pinned rev {rev}")
        os.replace(tmp, dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return dest


def _regular_file_inside(root: Path, rel: str, label: str) -> Path:
    p = root / rel
    if p.is_symlink():
        raise ValueError(f"{label}: {rel} is a symlink; refused")
    if not p.is_file():
        raise ValueError(f"{label}: {rel} is missing")
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"{label}: {rel} resolves outside the source; refused")
    return p


def load_toolkit(name: str, kind: str, root: Path, rev: str | None) -> Toolkit:
    label = f"source {name}"
    raw = _regular_file_inside(root, TOOLKIT_MANIFEST, label).read_bytes()
    manifest = json.loads(raw.decode("utf-8"))
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("packs"), dict) or not manifest["packs"]:
        raise ValueError(f"{label}: {TOOLKIT_MANIFEST} needs schema_version 1 and a non-empty 'packs' object")
    skills: set[str] = set()
    for pack, info in manifest["packs"].items():
        if not NAME_RE.match(pack) or not isinstance(info, dict) or not isinstance(info.get("skills"), list):
            raise ValueError(f"{label}: pack {pack!r} needs a valid name and a 'skills' list")
        for skill in info["skills"]:
            if not isinstance(skill, str) or not NAME_RE.match(skill):
                raise ValueError(f"{label}: invalid skill name {skill!r}")
            skills.add(skill)
    for skill in sorted(skills):
        _regular_file_inside(root, f"skills/{skill}/SKILL.md", label)
        if (root / "skills" / skill).is_symlink():
            raise ValueError(f"{label}: skills/{skill} is a symlink; refused")
    entry = manifest.get("entry_skill")
    if entry is not None and entry not in skills:
        raise ValueError(f"{label}: entry_skill {entry!r} is not in any pack")
    return Toolkit(
        name=name,
        kind=kind,
        root=root,
        rev=rev,
        manifest_sha256=hashlib.sha256(raw).hexdigest(),
        packs=manifest["packs"],
        entry_skill=entry,
        manual_only=[s for s in manifest.get("manual_only", []) if s in skills],
    )


def resolve_all(sources_file: Path, cache_dir: Path | None = None) -> list[Toolkit]:
    cache = Path(cache_dir or DEFAULT_CACHE_DIR).expanduser()
    toolkits: list[Toolkit] = []
    for name, spec in load_sources(sources_file).items():
        if "path" in spec:
            root = Path(spec["path"]).expanduser().resolve()
            if not root.is_dir():
                raise RuntimeError(f"source {name}: path {root} is not a directory")
            toolkits.append(load_toolkit(name, "path", root, None))
        else:
            root = fetch_git(name, spec["git"], spec["rev"], cache)
            toolkits.append(load_toolkit(name, "git", root, spec["rev"]))
    return toolkits
