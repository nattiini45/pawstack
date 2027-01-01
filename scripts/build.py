#!/usr/bin/env python3
"""Compile canonical pawstack source into per-harness bundles under dist/<host>/.

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

# Original harnesses keep their historical order; any other adapters/<id>/manifest.json
# is discovered automatically and appended in sorted order. Adding a harness never
# requires editing this file.
BASE_HARNESS_ORDER = ("capy", "antigravity", "hermes", "claude-code", "qoder", "zcode")


def discover_harness_ids(root: Path | None = None) -> tuple[str, ...]:
    """Return harness ids from adapters/*/manifest.json (base order first, then sorted extras)."""
    adapters_dir = Path(root if root is not None else REPO_ROOT) / "adapters"
    found = sorted(p.parent.name for p in adapters_dir.glob("*/manifest.json")) if adapters_dir.is_dir() else []
    ordered = [h for h in BASE_HARNESS_ORDER if h in found]
    ordered.extend(h for h in found if h not in BASE_HARNESS_ORDER)
    return tuple(ordered)


HARNESS_IDS = discover_harness_ids()

# Path tokens that must always match the install layout (install.default_target or
# install.portable_root + manifest paths). build.py derives them at install time and
# load_adapter() rejects manifests whose portable values drift from that layout.
LAYOUT_TOKENS = ("PATH:worker", "PATH:quirks", "PATH:skills", "PATH:rules", "PRE_PR_GATE", "UPSTREAM_REFS")
ADAPTER_PLACEHOLDER_RE = re.compile(r"@[A-Z][A-Z_]*@")

CANONICAL_TOKENS = frozenset({
    "LEAD",
    "TOOL:ask",
    "TOOL:shell",
    "TOOL:read",
    "TOOL:edit",
    "TOOL:write",
    "TOOL:spawn",
    "TOOL:message",
    "TOOL:schedule",
    "PATH:worker",
    "PATH:scratch",
    "PATH:quirks",
    "PATH:skills",
    "PATH:rules",
    "PRE_PR_GATE",
    "UPSTREAM_REFS",
    "CAPABILITY:safety_banner",
    "CAPABILITY:hook_runtime",
})

CONTRACT_ORDER = (
    "evidence-or-label.md",
    "done-means-users-path.md",
    "looks-and-sound.md",
    "ask-ladder.md",
    "the-brief.md",
    "security-and-secrets.md",
)

MARKER_START = "<!-- PAWSTACK:START -->"
MARKER_END = "<!-- PAWSTACK:END -->"
TOKEN_RE = re.compile(r"\{\{([^{}\r\n]+)\}\}")


def normalize_lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_utf8(path: Path) -> str:
    return normalize_lf(path.read_text(encoding="utf-8-sig"))


def to_yaml_inline_scalar(value: str) -> str:
    """Quote a YAML scalar only when plain YAML parsing could reject or misread it."""
    needs_quote = (
        len(value) == 0
        or value != value.strip()
        or bool(re.search(r":(\s|$)", value))
        or bool(re.search(r"\s#", value))
        or "..." in value
        or bool(re.match(r"""^[\s>|&*!%@`"'#,\[\]{}?-]""", value))
    )
    return json.dumps(value, ensure_ascii=False) if needs_quote else value


class NestedMapping(tuple):
    """Raw lines of a nested frontmatter mapping (e.g. a harness's `metadata:` block); parsed, never emitted."""


def parse_frontmatter(text: str, source_label: str) -> tuple[dict[str, Any], list[str], str]:
    """Parse YAML frontmatter without PyYAML. Returns (fields, key_order, body).

    A key with no value whose first non-blank, non-comment line is an indented `child:` is a nested
    mapping; its indented block (comments included) is kept as NestedMapping and dropped by every adapter.
    """
    text = normalize_lf(text)
    if not text.startswith("---\n"):
        raise ValueError(f"{source_label}: missing opening '---' YAML frontmatter")
    end_idx = text.find("\n---", 4)
    if end_idx == -1:
        raise ValueError(f"{source_label}: missing closing '---' YAML frontmatter")
    fm_raw = text[4:end_idx]
    rest = text[end_idx + 4 :]
    if rest.startswith("\n"):
        body = rest[1:]
    else:
        body = rest

    fields: dict[str, Any] = {}
    order: list[str] = []
    lines = fm_raw.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$", line)
        if not m:
            raise ValueError(f"{source_label}: unsupported frontmatter line {i + 2}: {line!r}")
        key, val_str = m.group(1), m.group(2).strip()
        if key not in order:
            order.append(key)
        if val_str in ("|", ">", "|-", ">-"):
            block: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or lines[i].startswith("\t") or lines[i] == ""):
                block.append(re.sub(r"^(?:  |\t)", "", lines[i]))
                i += 1
            joined = " ".join(s.strip() for s in block if s.strip()) if val_str.startswith(">") else "\n".join(block).strip()
            fields[key] = joined
            continue
        if val_str == "":
            items: list[str] = []
            i += 1
            j = i
            while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                j += 1
            if j < len(lines) and re.match(r"^[ \t]+[A-Za-z0-9_-]+:(?:[ \t]|$)", lines[j]):
                nested: list[str] = []
                while i < len(lines) and (lines[i][:1] in (" ", "\t") or not lines[i].strip() or lines[i].startswith("#")):
                    nested.append(lines[i])
                    i += 1
                fields[key] = NestedMapping(nested)
                continue
            while i < len(lines) and re.match(r"^[ \t]+-[ \t]+", lines[i]):
                item = re.sub(r"^[ \t]+-[ \t]+", "", lines[i]).strip()
                items.append(_unquote_scalar(item))
                i += 1
            fields[key] = items
            continue
        if val_str.lower() == "true":
            fields[key] = True
        elif val_str.lower() == "false":
            fields[key] = False
        elif val_str.startswith("[") and val_str.endswith("]"):
            inner = val_str[1:-1].strip()
            fields[key] = [_unquote_scalar(x.strip()) for x in inner.split(",") if x.strip()] if inner else []
        else:
            fields[key] = _unquote_scalar(val_str)
        i += 1
    return fields, order, body


def _unquote_scalar(raw: str) -> str:
    if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw[1:-1]
    if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return raw


def description_lead(desc: str) -> str:
    """Return text before first sentence-ending '.' or em-dash '—'."""
    collapsed = re.sub(r"\s+", " ", desc).strip()
    m = re.search(r"(\.(?:\s|$)|\s—\s|—)", collapsed)
    return collapsed[: m.start()].strip() if m else collapsed


def compress_hermes_lead(desc: str, lead_limit: int) -> str:
    """Ensure the leading clause fits within Hermes's 57-char prompt index budget."""
    collapsed = re.sub(r"\s+", " ", desc).strip()
    lead = description_lead(collapsed)
    if len(lead) <= lead_limit:
        return collapsed
    cut = lead[:lead_limit].rsplit(" ", 1)[0] if " " in lead[:lead_limit] else lead[:lead_limit]
    rest = collapsed[len(lead) :].lstrip(" .—-")
    return f"{cut} — {rest}" if rest else cut


def resolve_tokens(text: str, tokens: dict[str, str], source_label: str) -> str:
    unknown: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        if key not in CANONICAL_TOKENS or key not in tokens:
            unknown.append(match.group(0))
            return match.group(0)
        return tokens[key]

    rendered = TOKEN_RE.sub(_sub, text)
    leftover = TOKEN_RE.findall(rendered)
    if unknown or leftover:
        bad = sorted(set(unknown + [f"{{{{{k}}}}}" for k in leftover]))
        raise ValueError(f"{source_label}: unresolved/disallowed tokens: {', '.join(bad)}")
    return rendered


SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
OS_METADATA_FILES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
RULE_ROW_RE = re.compile(r"^\| `E\d+` \|")
CELL_DELIMITER_RE = re.compile(r"(?<!\\)(?:\\\\)*\|")


def cell_count(row: str) -> int:
    """Cells in a Markdown table row; an escaped pipe (\\|) is cell content, not a delimiter."""
    return len(CELL_DELIMITER_RE.findall(row)) - 1


def _open_nofollow(path: str, flags: int) -> int:
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


def per_change_files(root: Path, rel: str) -> list[tuple[str, bytes]]:
    """(label, bytes) of each <slug>.md in a per-change directory such as third_party/ or core/rules.d/.

    Refuses a directory that is a symlink or resolves outside the checkout, and any entry that is not a
    regular <slug>.md file; reads never follow a symlink or block on a pipe.
    """
    d = root / rel
    if d.is_symlink() or (d.exists() and not d.resolve().is_relative_to(root.resolve())):
        raise ValueError(f"{rel}: is a symlink or leaves the checkout; only real directories inside it are read")
    if d.exists() and not d.is_dir():
        raise ValueError(f"{rel}: is not a directory; add each entry as {rel}/<slug>.md")
    out = []
    entries = [p for p in sorted(d.iterdir()) if not (p.name in OS_METADATA_FILES and not p.is_symlink() and p.is_file())] if d.is_dir() else []
    for p in entries:
        label = f"{rel}/{p.name}"
        if not p.name.endswith(".md") or not SLUG_RE.fullmatch(p.name[:-3]):
            raise ValueError(f"{label}: name it <slug>.md with lowercase letters, digits and hyphens")
        try:
            if not stat.S_ISREG(os.lstat(p).st_mode):
                raise ValueError(f"{label}: not a regular file")
            with open(p, "rb", opener=_open_nofollow) as handle:
                if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                    raise ValueError(f"{label}: not a regular file")
                out.append((label, handle.read()))
        except OSError as exc:
            raise ValueError(f"{label}: cannot be read ({exc})") from exc
    return out


def load_packs(root: Path) -> dict[str, Any]:
    data = json.loads(read_utf8(root / "packs.json"))
    packs_map = data.get("packs") or {}
    profiles = data.get("profiles", {})
    if not isinstance(profiles, dict):
        raise ValueError("packs.json: 'profiles' must be a JSON object")
    for pname, info in profiles.items():
        if not pname or any(ch.isspace() for ch in pname) or "," in pname or ":" in pname:
            raise ValueError(f"packs.json: invalid profile name {pname!r}")
        if pname == "all" or pname in packs_map:
            raise ValueError(f"packs.json: profile {pname!r} collides with a pack name")
        members = info.get("packs") if isinstance(info, dict) else None
        if not isinstance(members, list) or not members:
            raise ValueError(f"packs.json: profile {pname!r} must list one or more packs")
        for member in members:
            if not isinstance(member, str) or member not in packs_map:
                raise ValueError(f"packs.json: profile {pname!r} references unknown pack {member!r}")
    return data


def render_rules_table(root: Path) -> str | None:
    """core/rules-table.md with each core/rules.d/<slug>.md row (ID `E-<slug>`) added after the last numbered row."""
    fragments = per_change_files(root, "core/rules.d")
    path = root / "core" / "rules-table.md"
    if not path.is_file():
        if fragments:
            raise ValueError("core/rules-table.md: missing base table for core/rules.d fragments")
        return None
    lines = read_utf8(path).strip().split("\n")
    numbered = [i for i, line in enumerate(lines) if RULE_ROW_RE.match(line)]
    rows: list[str] = []
    for label, raw in fragments:
        slug = label.rsplit("/", 1)[1][:-3]
        try:
            row = normalize_lf(raw.decode("utf-8-sig")).strip()
        except UnicodeDecodeError as exc:
            raise ValueError(f"{label}: not UTF-8") from exc
        ends = [m.end() for m in CELL_DELIMITER_RE.finditer(row)]
        if "\n" in row or not row.startswith(f"| `E-{slug}` |") or not ends or ends[-1] != len(row):
            raise ValueError(f"{label}: one table row whose ID cell is `E-{slug}`")
        if numbered and cell_count(row) != cell_count(lines[numbered[-1]]):
            raise ValueError(f"{label}: row has {cell_count(row)} cells; the table has {cell_count(lines[numbered[-1]])}")
        rows.append(row)
    if rows:
        if not numbered:
            raise ValueError("core/rules-table.md: no numbered rule row to add core/rules.d rows after")
        lines[numbered[-1] + 1:numbered[-1] + 1] = rows
    return "\n".join(lines)


def render_pack_list(root: Path) -> str:
    """Markdown overview of every pack and skill, generated from packs.json and each skill's description."""
    data = load_packs(root)
    hosts = discover_harness_ids(root)
    manual = set(data["manual_only"])
    by_count: dict[int, list[str]] = {}
    for host in hosts:
        by_count.setdefault(len(resolve_pack_skills(data, "all", host)), []).append(host)
    out = ["# pawstack packs", "",
           "Generated by `python -B scripts/build.py --list-packs` from `packs.json` and each skill's `SKILL.md` description.", "",
           f"- **Skills:** {sum(len(i['skills']) for i in data['packs'].values())} in {len(data['packs'])} packs.",
           "- **`--pack all` per host:** " + "; ".join(f"{n} on {', '.join(h)}" for n, h in sorted(by_count.items())) + "."]
    profiles = data.get("profiles") or {}
    if profiles:
        out += ["", "## Profiles", "", "| Profile | Packs | Skills | Purpose |", "|---|---|---:|---|"]
        for pname, pinfo in profiles.items():
            p_skills = resolve_pack_skills(data, pname)
            out.append(
                f"| `{pname}` | {', '.join(f'`{m}`' for m in pinfo['packs'])} | {len(p_skills)} | {pinfo.get('description', '')} |"
            )
    out += ["", "| Pack | Default | Hosts | Skills | Recommends |", "|---|---|---|---:|---|"]
    for name, info in data["packs"].items():
        out.append(f"| `{name}` | {'yes' if info.get('default') else 'no'} | {', '.join(info['hosts']) if info.get('hosts') else 'all'} "
                   f"| {len(info['skills'])} | {', '.join(f'`{r}`' for r in info.get('recommends', [])) or '-'} |")
    for name, info in data["packs"].items():
        out += ["", f"## `{name}`", "", info.get("description", ""), ""]
        for skill in info["skills"]:
            fields, _, _ = parse_frontmatter(read_utf8(root / "skills" / skill / "SKILL.md"), f"skills/{skill}/SKILL.md")
            if isinstance(fields.get("manual_only"), NestedMapping):
                raise ValueError(f"skills/{skill}/SKILL.md: frontmatter 'manual_only' must be a plain value, not a nested mapping")
            desc = re.sub(r"\s+", " ", str(fields.get("description", "")).strip())
            is_manual = bool(fields.get("manual_only", False)) or (skill in manual)
            out.append(f"- `{skill}`{' (manual-only)' if is_manual else ''}: {desc}")
    return "\n".join(out) + "\n"


def merge_toolkits(
    root: Path, packs_data: dict[str, Any], toolkits: list[Any], selected_packs: list[str] | None = None
) -> tuple[dict[str, Any], dict[str, Path]]:
    """Add external toolkit packs as `<source>:<pack>`; return merged packs and each selected skill's source dir.

    Collisions are checked only for toolkit packs in `selected_packs` (all packs when None).
    """
    merged = {**packs_data, "packs": dict(packs_data["packs"]), "manual_only": list(packs_data.get("manual_only", []))}
    skill_dirs: dict[str, Path] = {}
    owner: dict[str, str | None] = {p.parent.name: None for p in (root / "skills").glob("*/SKILL.md")}
    for kit in toolkits:
        for pack, info in kit.packs.items():
            key = f"{kit.name}:{pack}"
            merged["packs"][key] = {**info, "default": False}
            if selected_packs is not None and key not in selected_packs:
                continue
            for skill in info["skills"]:
                if skill in owner and owner[skill] != kit.name:
                    raise ValueError(f"source {kit.name}: skill {skill!r} collides with {owner[skill] or 'pawstack'}")
                owner[skill] = kit.name
                skill_dirs[skill] = kit.skill_file(skill).parent
                if skill in kit.manual_only and skill not in merged["manual_only"]:
                    merged["manual_only"].append(skill)
    return merged, skill_dirs


def contributing_toolkits(toolkits: list[Any], selected_packs: list[str]) -> list[Any]:
    return [kit for kit in toolkits if any(f"{kit.name}:{pack}" in selected_packs for pack in kit.packs)]


def resolve_pack_skills(packs_data: dict[str, Any], pack_arg: str, host: str | None = None) -> list[str]:
    skills: list[str] = []
    for p in select_packs(packs_data, pack_arg, host):
        for s in packs_data["packs"][p]["skills"]:
            if s not in skills:
                skills.append(s)
    return skills


def select_packs(packs_data: dict[str, Any], pack_arg: str, host: str | None = None) -> list[str]:
    packs_map = packs_data["packs"]
    profiles = packs_data.get("profiles") or {}
    if pack_arg == "all":
        selected_packs = [
            name
            for name, info in packs_map.items()
            if host is None or info.get("hosts") is None or host in info["hosts"]
        ]
    else:
        raw_items = [p.strip() for p in pack_arg.split(",") if p.strip()]
        selected_packs = []
        for item in raw_items:
            if item in profiles:
                expanded = list(profiles[item]["packs"])
            elif item in packs_map:
                expanded = [item]
            else:
                prof_hint = f", profiles: {', '.join(profiles.keys())}" if profiles else ""
                raise ValueError(f"Unknown pack {item!r}; valid packs: {', '.join(packs_map.keys())}{prof_hint}, all")
            for p in expanded:
                allowed_hosts = packs_map[p].get("hosts")
                if host is not None and allowed_hosts is not None and host not in allowed_hosts:
                    raise ValueError(
                        f"Pack {p!r} is restricted to hosts {allowed_hosts}; cannot build for host {host!r}"
                    )
                if p not in selected_packs:
                    selected_packs.append(p)
    return selected_packs


def pack_recommend_warnings(packs_data: dict[str, Any], pack_arg: str, host: str | None = None) -> list[str]:
    """One line per selected pack whose `recommends` packs are not selected, naming the skills they would add."""
    packs_map = packs_data["packs"]
    profiles = packs_data.get("profiles") or {}
    if pack_arg == "all":
        selected = [
            name
            for name, info in packs_map.items()
            if host is None or info.get("hosts") is None or host in info["hosts"]
        ]
    else:
        selected = []
        for item in (p.strip() for p in pack_arg.split(",") if p.strip()):
            for name in (profiles[item]["packs"] if item in profiles else [item]):
                if name not in selected:
                    selected.append(name)
    out: list[str] = []
    for name in selected:
        missing = [rec for rec in (packs_map.get(name) or {}).get("recommends", []) if rec not in selected]
        if not missing:
            continue
        detail = "; ".join(f"{rec}: {', '.join(packs_map[rec]['skills'])}" for rec in missing)
        full = ",".join([*selected, *[m for m in missing if m not in selected]])
        out.append(f"WARNING: pack {name} recommends packs that are not selected ({detail}). Install with --pack {full}")
    return out


def layout_tokens(manifest: dict[str, Any], root_str: str, python_cmd: str) -> dict[str, str]:
    """Path tokens implied by an install root; adapters may mark some as descriptive (not paths)."""
    paths = manifest["paths"]
    out = {
        "PATH:worker": f"{root_str}/{paths['worker_file']}",
        "PATH:quirks": f"{root_str}/{paths['quirks_file']}",
        "PATH:skills": f"{root_str}/{paths['skills_subdir']}",
        "PATH:rules": f"{root_str}/{paths['rules_file']}",
        "PRE_PR_GATE": f'{python_cmd} -B "{root_str}/hooks/shims/cli_gate.py" pre-pr',
        "UPSTREAM_REFS": f'{python_cmd} -B "{root_str}/scripts/upstream_refs.py"',
    }
    for key in manifest.get("install", {}).get("descriptive_tokens", []):
        out.pop(key, None)
    return out


def load_adapter(root: Path, host: str) -> tuple[dict[str, Any], str]:
    adapter_dir = root / "adapters" / host
    label = f"adapters/{host}/manifest.json"
    manifest = json.loads(read_utf8(adapter_dir / "manifest.json"))
    quirks = read_utf8(adapter_dir / "quirks.md").strip() + "\n"
    if manifest.get("id") != host:
        raise ValueError(f"{label}: id {manifest.get('id')!r} must equal its directory name {host!r}")
    missing = CANONICAL_TOKENS - set(manifest.get("tokens", {}).keys())
    extra = set(manifest.get("tokens", {}).keys()) - CANONICAL_TOKENS
    if missing:
        raise ValueError(f"{label} missing tokens: {sorted(missing)}")
    if extra:
        raise ValueError(f"{label} has non-canonical tokens: {sorted(extra)}")
    inst = manifest.get("install")
    if not isinstance(inst, dict) or not inst.get("default_target") or inst.get("python") not in ("python", "python3"):
        raise ValueError(f"{label}: 'install' needs 'default_target' and 'python' ('python' or 'python3')")
    if manifest.get("session_start") not in ("hook", "rules"):
        raise ValueError(f"{label}: 'session_start' must be 'hook' (a session-start hook injects core/session-start.md) or 'rules'")
    portable_root = str(inst.get("portable_root") or inst["default_target"])
    for key, expected in layout_tokens(manifest, portable_root, inst["python"]).items():
        if manifest["tokens"].get(key) != expected:
            raise ValueError(
                f"{label}: token {key} = {manifest['tokens'].get(key)!r} drifts from the install layout; expected {expected!r}"
            )
    return manifest, quirks


def _is_windows_store_stub(path: str) -> bool:
    """Microsoft Store App Execution Aliases (WindowsApps/python*.exe) are 0-byte launch stubs."""
    return "/windowsapps/" in path.replace("\\", "/").lower()


def resolve_install_python(manifest: dict[str, Any], install_root: Path | None) -> str:
    """Interpreter for hook commands and the pre-PR gate (unquoted).

    Portable builds (install_root is None) always return the bare manifest interpreter so
    dist/ never contains a builder-machine path. At install time an absolute interpreter
    is pinned only for adapters with install.pin_python_on_install (hosts whose hooks run
    under Git Bash on Windows) or when PAWSTACK_PYTHON is set explicitly.
    """
    inst = manifest.get("install", {})
    bare = str(inst.get("python") or "python")
    if install_root is None:
        return bare
    override = os.environ.get("PAWSTACK_PYTHON", "").strip().strip('"')
    if override:
        return Path(override).as_posix() if ("/" in override or "\\" in override) else override
    if not inst.get("pin_python_on_install"):
        return bare
    for candidate in (sys.executable, shutil.which("python3"), shutil.which("python")):
        if candidate and not _is_windows_store_stub(candidate) and Path(candidate).is_file():
            return Path(candidate).as_posix()
    return bare


def format_python_cmd(python_cmd: str) -> str:
    """Quote interpreter paths; leave bare command names (python, python3) unquoted."""
    if any(ch in python_cmd for ch in ("/", "\\", " ")):
        return f'"{python_cmd}"'
    return python_cmd


def effective_tokens(manifest: dict[str, Any], install_root: Path | None) -> dict[str, str]:
    tokens = dict(manifest["tokens"])
    if install_root is None:
        return tokens
    python_cmd = format_python_cmd(resolve_install_python(manifest, install_root))
    tokens.update(layout_tokens(manifest, install_root.resolve().as_posix(), python_cmd))
    return tokens


MANUAL_ONLY_LABEL = "Manual-only."


def transform_skill_frontmatter(
    fields: dict[str, Any],
    order: list[str],
    skill_dir_name: str,
    manifest: dict[str, Any],
    manual_only_set: set[str],
    source_label: str,
) -> str:
    fm_cfg = manifest["frontmatter"]
    for key in ("name", "description", "manual_only"):
        if isinstance(fields.get(key), NestedMapping):
            raise ValueError(f"{source_label}: frontmatter '{key}' must be a plain value, not a nested mapping")
    name = str(fields.get("name", "")).strip()
    if not name:
        raise ValueError(f"{source_label}: missing frontmatter 'name'")
    if fm_cfg.get("name_matches_directory", True) and name != skill_dir_name:
        raise ValueError(f"{source_label}: frontmatter name {name!r} != directory {skill_dir_name!r}")

    desc = re.sub(r"\s+", " ", str(fields.get("description", "")).strip())
    if not desc:
        raise ValueError(f"{source_label}: missing frontmatter 'description'")

    is_manual = bool(fields.get("manual_only", False)) or (skill_dir_name in manual_only_set)
    if is_manual and fm_cfg.get("manual_only_policy") == "description":
        desc = f"{MANUAL_ONLY_LABEL} {desc}"

    lead_limit = fm_cfg.get("description_lead_limit")
    if lead_limit:
        desc = compress_hermes_lead(desc, int(lead_limit))

    desc_limit = fm_cfg.get("description_limit")
    if desc_limit and len(desc) > int(desc_limit):
        raise ValueError(f"{source_label}: description is {len(desc)} chars (max {desc_limit})")

    out_lines = ["---", f"name: {name}", f"description: {to_yaml_inline_scalar(desc)}"]
    mode = fm_cfg["mode"]
    if mode == "denylist":
        strip = set(fm_cfg.get("strip_fields", [])) | {"name", "description"}
        for key in order:
            if key in strip or isinstance(fields[key], NestedMapping):
                continue
            val = fields[key]
            out_lines.extend(_format_yaml_field(key, val))
    elif mode == "allowlist":
        keep = [k for k in fm_cfg.get("keep_fields", ["name", "description"]) if k not in ("name", "description")]
        for key in keep:
            if key in fields and not isinstance(fields[key], NestedMapping):
                out_lines.extend(_format_yaml_field(key, fields[key]))
    else:
        raise ValueError(f"Unsupported frontmatter mode {mode!r} in adapter {manifest['id']}")
    for cond in fm_cfg.get("conditional_fields", []):
        if cond["if_key"] == "manual_only" and is_manual == bool(cond["if_value"]):
            if mode == "allowlist" or cond["add_key"] not in fields:
                out_lines.extend(_format_yaml_field(cond["add_key"], cond["add_value"]))

    out_lines.append("---")
    return "\n".join(out_lines) + "\n"


def _format_yaml_field(key: str, val: Any) -> list[str]:
    if isinstance(val, bool):
        return [f"{key}: {'true' if val else 'false'}"]
    if isinstance(val, list):
        if not val:
            return [f"{key}: []"]
        return [f"{key}:"] + [f"  - {to_yaml_inline_scalar(str(v))}" for v in val]
    return [f"{key}: {to_yaml_inline_scalar(str(val))}"]


def _hook_command(python_cmd: str, shim: str, event: str) -> dict[str, Any]:
    return {"type": "command", "command": f'{python_cmd} -B "{shim}" {event}'}


def _settings_groups(wiring: list[dict[str, Any]], python_cmd: str, shim: str) -> dict[str, list[dict[str, Any]]]:
    """Claude-Code-style hook groups: {event: [{matcher?, hooks: [{type, command, timeout}]}]}."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for w in wiring:
        cmd = _hook_command(python_cmd, shim, w["event"])
        cmd["timeout"] = w["timeout"]
        entry: dict[str, Any] = {}
        if "matcher" in w:
            entry["matcher"] = w["matcher"]
        entry["hooks"] = [cmd]
        groups.setdefault(w["event"], []).append(entry)
    return groups


def render_adapter_files(root: Path, host: str, hooks_root_ref: str, python_cmd: str) -> dict[str, bytes]:
    """Copy adapters/<host>/files/** into the bundle root, filling @HOOKS_ROOT@ and @PYTHON@."""
    out: dict[str, bytes] = {}
    files_dir = root / "adapters" / host / "files"
    if not files_dir.is_dir():
        return out
    for p in sorted(files_dir.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        rel = p.relative_to(files_dir).as_posix()
        text = read_utf8(p).replace("@HOOKS_ROOT@", hooks_root_ref).replace("@PYTHON@", python_cmd)
        leftover = sorted(set(ADAPTER_PLACEHOLDER_RE.findall(text)))
        if leftover:
            raise ValueError(f"adapters/{host}/files/{rel}: unknown placeholders {leftover}")
        out[rel] = text.encode("utf-8")
    return out


def render_hook_configs(
    host: str,
    hooks_root_ref: str,
    root: Path,
    python_cmd: str | None = None,
    *,
    portable: bool | None = None,
) -> dict[str, bytes]:
    """Generate harness hook configs/plugins from adapters/<host>/manifest.json, plus adapter files.

    The manifest's hooks.mode picks the wire format; hooks.wiring supplies the events,
    matchers and timeouts. No host ids are special-cased here.
    """
    manifest, _ = load_adapter(root, host)
    hooks = manifest.get("hooks") or {}
    mode = hooks.get("mode")
    py = python_cmd if python_cmd is not None else manifest["install"]["python"]
    if portable is None:
        portable = hooks_root_ref == "./hooks"
    shim = f"{hooks_root_ref}/shims/{hooks.get('shim', '')}"
    out: dict[str, bytes] = {}

    if mode == "claude_settings":
        cfg: dict[str, Any] = {}
        if hooks.get("env"):
            cfg["env"] = dict(hooks["env"])
        cfg["hooks"] = _settings_groups(hooks.get("wiring", []), py, shim)
        if hooks.get("optional_wiring"):
            cfg["optional_hooks"] = _settings_groups(hooks["optional_wiring"], py, shim)
        out[hooks["config_file"]] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")

    elif mode == "hooks_json":
        # Antigravity: top-level named hook key; matcher events are grouped, others flat.
        events: dict[str, list[dict[str, Any]]] = {}
        for w in hooks.get("wiring", []):
            cmd = _hook_command(py, shim, w["event"])
            cmd["timeout"] = w["timeout"]
            if "matcher" in w:
                events.setdefault(w["event"], []).append({"matcher": w["matcher"], "hooks": [cmd]})
            else:
                events.setdefault(w["event"], []).append(cmd)
        cfg = {hooks.get("hook_name", "pawstack"): events}
        out[hooks["config_file"]] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")

    elif mode == "minimax_plugin":
        # MiniMax Code Plugin V1 hooks. Portable bundles keep ${PLUGIN_ROOT} (substituted by the
        # MCode plugin loader); installed bundles carry concrete quoted paths so PowerShell never
        # has to expand a POSIX-style variable.
        hook_groups: dict[str, list[dict[str, Any]]] = {}
        for w in hooks.get("wiring", []):
            ev = w["event"]
            if portable:
                posix_cmd = f'{py} -B "${{PLUGIN_ROOT}}/hooks/shims/{hooks["shim"]}" {ev}'
                win_cmd = f'{py} -B "${{PLUGIN_ROOT}}\\hooks\\shims\\{hooks["shim"]}" {ev}'
            else:
                posix_cmd = win_cmd = f'{py} -B "{shim}" {ev}'
            hook_groups.setdefault(ev, []).append(
                {"hooks": [{"type": "command", "command": posix_cmd, "commandWindows": win_cmd, "timeout": w["timeout"]}]}
            )
        out[hooks["config_file"]] = (json.dumps({"hooks": hook_groups}, indent=2) + "\n").encode("utf-8")

    elif mode == "hermes_plugin":
        plugin_src = root / "hooks" / "shims" / "hermes_plugin"
        if plugin_src.is_dir():
            for p in sorted(plugin_src.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                    rel = p.relative_to(plugin_src).as_posix()
                    out[f"plugins/pawstack-guard/{rel}"] = normalize_lf(p.read_text(encoding="utf-8-sig")).encode("utf-8")
        out["plugins/pawstack-guard/pawstack_hooks_root.txt"] = f"{hooks_root_ref}\n".encode("utf-8")

    elif mode not in ("advisory", None):
        raise ValueError(f"adapters/{host}/manifest.json: unsupported hooks.mode {mode!r}")

    out.update(render_adapter_files(root, host, hooks_root_ref, py))
    return out


def render_plugin_manifest(root: Path, manifest: dict[str, Any], selected_skills: list[str]) -> dict[str, bytes]:
    """Emit a plugin manifest (e.g. MiniMax .minimax-plugin/plugin.json) plus declared binary assets."""
    out: dict[str, bytes] = {}
    spec = manifest.get("plugin_manifest")
    if spec:
        body = {k: v for k, v in spec.items() if k != "file"}
        if isinstance(body.get("description"), str):
            body["description"] = body["description"].replace("{skill_count}", str(len(selected_skills)))
        skills_subdir = manifest["paths"]["skills_subdir"].strip("/")
        body["apps"] = []
        body["mcpServers"] = []
        body["skills"] = [f"{skills_subdir}/{skill}/SKILL.md" for skill in selected_skills]
        hooks_cfg = (manifest.get("hooks") or {}).get("config_file")
        if hooks_cfg:
            body["hooks"] = [hooks_cfg]
        out[spec["file"]] = (json.dumps(body, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    stepcode_spec = manifest.get("stepcode_plugin")
    if stepcode_spec:
        body = {k: v for k, v in stepcode_spec.items() if k not in ("file", "core_command")}
        out[stepcode_spec["file"]] = (json.dumps(body, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if manifest.get("bundle_notices"):
        for notice in ("LICENSE", "THIRD_PARTY.md"):
            out[notice] = (root / notice).read_bytes()
        credits = per_change_files(root, "third_party")
        if not credits:
            raise ValueError("third_party: missing or empty; expected credit files beside THIRD_PARTY.md")
        for label, raw in credits:
            out[label] = raw
    adapter_dir = root / "adapters" / manifest["id"]
    for src_rel, dest_rel in sorted((manifest.get("bundle_assets") or {}).items()):
        out[dest_rel] = (adapter_dir / src_rel).read_bytes()
    return out


SUPPORT_FILE_KINDS = {("references", ".md"), ("scripts", ".py"), ("templates", ".json"), ("templates", ".md")}
SUPPORT_DIRS = ("references/", "scripts/", "templates/")


def is_shipped_support_file(path: Path) -> bool:
    """True for skill-relative paths that render_skill_support_files ships into bundles."""
    if not path.parts or any(part.startswith(".") or part == "__pycache__" for part in path.parts):
        return False
    rel = path.as_posix()
    return rel == "NOTICE.md" or (len(path.parts) >= 2 and (path.parts[0], path.suffix) in SUPPORT_FILE_KINDS)


def render_skill_support_files(
    skill_dir: Path,
    dest_prefix: str,
    tokens: dict[str, str],
    source_label: str,
    shared_root: Path | None = None,
) -> dict[str, bytes]:
    """Ship NOTICE.md, Markdown references, Python helpers and JSON/Markdown templates under the compiled skill.

    Markdown resolves layout tokens like SKILL.md; other files are copied with LF endings.
    When a skill's `references/*.md` contain `<!-- embedded-file: ` blocks and the skill does not
    provide its own `scripts/embedded_files.py`, the canonical `scripts/embedded_files.py` from
    `shared_root` is bundled automatically so helper code has a single source of truth.
    Symlinks, files resolving outside the skill folder, and non-UTF-8 files are refused.
    """
    out: dict[str, bytes] = {}
    if skill_dir.is_symlink():
        raise ValueError(f"{source_label}: symlinks are not shipped")
    base = skill_dir.resolve()
    needs_embedded = False
    for p in sorted(skill_dir.rglob("*")):
        path = p.relative_to(skill_dir)
        rel = path.as_posix()
        if p.is_symlink():
            raise ValueError(f"{source_label}/{rel}: symlinks are not shipped")
        if not p.is_file() or not is_shipped_support_file(path):
            continue
        if not p.resolve().is_relative_to(base):
            raise ValueError(f"{source_label}/{rel}: resolves outside the skill folder")
        try:
            text = read_utf8(p)
        except UnicodeDecodeError as exc:
            raise ValueError(f"{source_label}/{rel}: support files must be UTF-8 text ({exc.reason})") from None
        if p.suffix == ".md":
            text = resolve_tokens(text, tokens, f"{source_label}/{rel}")
            if path.parts[0] == "references" and "<!-- embedded-file: " in text:
                needs_embedded = True
        out[f"{dest_prefix}/{rel}"] = text.encode("utf-8")
    embedded_rel = f"{dest_prefix}/scripts/embedded_files.py"
    if needs_embedded and embedded_rel not in out and shared_root is not None:
        canonical = shared_root / "scripts" / "embedded_files.py"
        if canonical.is_symlink() or not canonical.is_file() or not canonical.resolve().is_relative_to(shared_root.resolve()):
            raise ValueError(f"{source_label}: missing canonical scripts/embedded_files.py for embedded-file references")
        out[embedded_rel] = read_utf8(canonical).encode("utf-8")
    return out


def render_skill_export(
    files: dict[str, bytes], manifest: dict[str, Any], skills: list[str], install_root: Path | None = None
) -> bytes:
    """Package the compiled bundle as skill-tool payloads (Hark `skill create`).

    The always-on block becomes the single project skill; each playbook becomes a custom
    skill (name + description <= limit + markdown content without the build banner). A skill's
    NOTICE.md is appended verbatim, since a text-only export carries no support files. A skill
    with `references/`, `scripts/` or `templates/` lists them under `files` and its content names the
    installed folder that holds them, so relative paths in the playbook resolve.
    """
    spec = manifest.get("skill_export") or {}
    paths = manifest["paths"]
    skills_subdir = paths["skills_subdir"].strip("/")
    limit = int(manifest["frontmatter"].get("description_limit") or 160)
    base = install_root.resolve().as_posix() if install_root else str(manifest["install"]["default_target"]).rstrip("/")
    custom: list[dict[str, Any]] = []
    for skill in skills:
        raw = files[f"{skills_subdir}/{skill}/SKILL.md"].decode("utf-8")
        fields, _, body = parse_frontmatter(raw, f"{manifest['id']}:{skill}")
        if body.startswith("<!-- AUTO-GENERATED"):
            body = body.split("\n", 1)[1] if "\n" in body else ""
        desc = str(fields["description"])
        if len(desc) > limit:
            raise ValueError(f"{manifest['id']}:{skill}: description is {len(desc)} chars (max {limit})")
        notice = files.get(f"{skills_subdir}/{skill}/NOTICE.md")
        if notice is not None:
            body = body.rstrip("\n") + "\n\n" + notice.decode("utf-8")
        prefix = f"{skills_subdir}/{skill}/"
        support = sorted(rel[len(prefix):] for rel in files if rel.startswith(prefix) and rel[len(prefix):].startswith(SUPPORT_DIRS))
        entry: dict[str, Any] = {"name": str(fields["name"]), "description": desc, "content": body}
        if support:
            folder = f"{base}/{prefix}"
            entry["content"] = body.rstrip("\n") + f"\n\nHelper files: paths like `scripts/`, `references/` and `templates/` above are relative to `{folder}` (installed with this pack).\n"
            entry["files"] = support
        custom.append(entry)
    project = spec.get("project_skill") or {}
    payload = {
        "schema_version": 1,
        "project_skill": {
            "name": project.get("name", "pawstack"),
            "description": project.get("description", "Always-on pawstack contracts and worker rules for this project."),
            "content": files[paths["rules_file"]].decode("utf-8"),
        },
        "custom_skills": custom,
    }
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# Backwards-compatible name used by the Hark adapter tests.
render_hark_skill_payload = render_skill_export


def build_host_bundle(
    root: Path,
    host: str,
    pack_arg: str,
    install_root: Path | None = None,
    toolkits: list[Any] | None = None,
) -> dict[str, bytes]:
    """Compile a single harness bundle in memory as {relative_posix_path: utf8_lf_bytes}."""
    packs_data, _ = merge_toolkits(root, load_packs(root), toolkits or [], selected_packs=[])
    selected_packs = select_packs(packs_data, pack_arg, host=host)
    selected_data, skill_dirs = merge_toolkits(root, load_packs(root), toolkits or [], selected_packs=selected_packs)
    toolkits = contributing_toolkits(toolkits or [], selected_packs)
    selected_skills = resolve_pack_skills(packs_data, pack_arg, host=host)
    manual_only_set = set(selected_data.get("manual_only", []))
    manifest, quirks_raw = load_adapter(root, host)
    tokens = effective_tokens(manifest, install_root)
    paths = manifest["paths"]

    files: dict[str, bytes] = {}

    # 1. Always-on contracts + worker.md + quirks.md
    contracts_dir = root / "core" / "contracts"
    contract_names: list[str] = [n for n in CONTRACT_ORDER if (contracts_dir / n).is_file()]
    for p in sorted(contracts_dir.glob("*.md")):
        if p.name not in contract_names:
            contract_names.append(p.name)

    sections: list[str] = []
    if manifest["session_start"] == "rules":
        sections.append(read_utf8(root / "core" / "session-start.md").strip())
    for name in contract_names:
        raw = read_utf8(contracts_dir / name).strip()
        sections.append(resolve_tokens(raw, tokens, f"{host}:core/contracts/{name}"))

    worker_raw = read_utf8(root / "core" / "worker.md").strip()
    worker_compiled = resolve_tokens(worker_raw, tokens, f"{host}:core/worker.md")
    sections.append(worker_compiled)

    quirks_compiled = resolve_tokens(quirks_raw.strip(), tokens, f"{host}:adapters/{host}/quirks.md")
    sections.append(quirks_compiled)

    always_on = f"{MARKER_START}\n" + "\n\n".join(sections) + f"\n{MARKER_END}\n"
    files[paths["rules_file"]] = always_on.encode("utf-8")
    files[paths["worker_file"]] = (worker_compiled + "\n").encode("utf-8")
    files[paths["quirks_file"]] = (quirks_compiled + "\n").encode("utf-8")

    # Optional core reference files
    rules_table = render_rules_table(root)
    if rules_table is not None:
        rt = resolve_tokens(rules_table, tokens, f"{host}:core/rules-table.md")
        files["rules-table.md"] = (rt + "\n").encode("utf-8")

    models_ex = root / "core" / "models.example.md"
    if models_ex.is_file():
        files["models.example.md"] = (read_utf8(models_ex).strip() + "\n").encode("utf-8")

    # 2. Templates
    templates_dir = root / "templates"
    if templates_dir.is_dir():
        for p in sorted(templates_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(templates_dir).as_posix()
                files[f"templates/{rel}"] = read_utf8(p).encode("utf-8")

    # 3. Skills
    skills_subdir = paths["skills_subdir"].strip("/")
    for skill in selected_skills:
        src = skill_dirs.get(skill, root / "skills" / skill) / "SKILL.md"
        if not src.is_file():
            raise FileNotFoundError(f"Missing canonical skill file: {src}")
        raw = read_utf8(src)
        fields, order, body = parse_frontmatter(raw, f"skills/{skill}/SKILL.md")
        if skill not in skill_dirs and "pack" in fields:
            raise ValueError(f"skills/{skill}/SKILL.md: remove frontmatter 'pack'; pack membership lives in packs.json only")
        fm_out = transform_skill_frontmatter(
            fields, order, skill, manifest, manual_only_set, f"{host}:skills/{skill}/SKILL.md"
        )
        body_resolved = resolve_tokens(body.lstrip("\n"), tokens, f"{host}:skills/{skill}/SKILL.md")
        banner = f"<!-- AUTO-GENERATED from skills/{skill}/SKILL.md — do not edit directly -->\n"
        compiled_skill = fm_out + banner + body_resolved.rstrip("\n") + "\n"
        files[f"{skills_subdir}/{skill}/SKILL.md"] = compiled_skill.encode("utf-8")
        files.update(
            render_skill_support_files(
                src.parent, f"{skills_subdir}/{skill}", tokens, f"{host}:skills/{skill}", shared_root=root
            )
        )
        if (skill in manual_only_set or bool(fields.get("manual_only", False))) and manifest["frontmatter"].get("manual_only_policy") == "codex":
            files[f"{skills_subdir}/{skill}/agents/openai.yaml"] = b"policy:\n  allow_implicit_invocation: false\n"

    # 4. Hooks runtime bundle (excluding tests and bytecode)
    hooks_dir = root / "hooks"
    if hooks_dir.is_dir():
        for p in sorted(hooks_dir.rglob("*")):
            if not p.is_file():
                continue
            rel_parts = p.relative_to(hooks_dir).parts
            if "__pycache__" in rel_parts or p.suffix == ".pyc" or (rel_parts and rel_parts[0] == "tests"):
                continue
            rel = p.relative_to(hooks_dir).as_posix()
            data = normalize_lf(p.read_text(encoding="utf-8-sig")).encode("utf-8")
            files[f"hooks/{rel}"] = data

    # 4b. Runtime helper scripts (keeps installed bundles self-contained for cli_gate/skills)
    for helper_name in ("gate_diff.py", "worktree_audit.py", "decision_log.py", "upstream_refs.py"):
        helper_src = root / "scripts" / helper_name
        if helper_src.is_file():
            files[f"scripts/{helper_name}"] = normalize_lf(helper_src.read_text(encoding="utf-8-sig")).encode("utf-8")

    # 5. Harness hook config / plugin / bootstrapper / adapter files
    hooks_root_ref = f"{install_root.resolve().as_posix()}/hooks" if install_root else "./hooks"
    python_cmd = format_python_cmd(resolve_install_python(manifest, install_root))
    files.update(render_hook_configs(host, hooks_root_ref, root, python_cmd, portable=install_root is None))
    files.update(render_plugin_manifest(root, manifest, selected_skills))
    stepcode_plugin = manifest.get("stepcode_plugin")
    if stepcode_plugin and stepcode_plugin.get("core_command"):
        files[stepcode_plugin["core_command"]] = files[paths["rules_file"]]
    if manifest.get("skill_export"):
        files[manifest["skill_export"]["file"]] = render_skill_export(files, manifest, selected_skills, install_root)

    # 6. Deterministic build manifest (no volatile timestamps)
    manifest_summary = {
        "schema_version": 1,
        "host": host,
        "packs": pack_arg,
        "skills": selected_skills,
        "files": {
            rel: hashlib.sha256(content).hexdigest()
            for rel, content in sorted(files.items())
        },
    }
    if toolkits:
        manifest_summary["sources"] = {kit.name: kit.ledger_entry() for kit in toolkits}
    files["build-manifest.json"] = (json.dumps(manifest_summary, indent=2) + "\n").encode("utf-8")
    return files


def write_bundle(dest: Path, files: dict[str, bytes]) -> None:
    # Remove stale files inside dest that are no longer emitted
    if dest.exists():
        expected = {dest / rel for rel in files}
        for existing in sorted(dest.rglob("*"), reverse=True):
            if existing.is_file() and existing not in expected:
                existing.unlink()
            elif existing.is_dir() and not any(existing.iterdir()):
                existing.rmdir()
    for rel, data in sorted(files.items()):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def check_bundle(dest: Path, files: dict[str, bytes], host: str) -> list[str]:
    issues: list[str] = []
    if not dest.is_dir():
        return [f"[{host}] missing build directory: {dest}"]
    actual_rels = {
        p.relative_to(dest).as_posix()
        for p in dest.rglob("*")
        if p.is_file()
    }
    expected_rels = set(files.keys())
    for missing in sorted(expected_rels - actual_rels):
        issues.append(f"[{host}] MISSING: {missing}")
    for extra in sorted(actual_rels - expected_rels):
        issues.append(f"[{host}] EXTRA: {extra}")
    for rel in sorted(expected_rels & actual_rels):
        on_disk = (dest / rel).read_bytes()
        if on_disk != files[rel]:
            issues.append(f"[{host}] STALE: {rel}")
    return issues


def _repo_file_specs(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    raw = manifest.get("repo_files")
    if not raw:
        return []
    if isinstance(raw, dict):
        specs = [raw]
    elif isinstance(raw, list) and all(isinstance(item, dict) for item in raw):
        specs = raw
    else:
        raise ValueError(f"adapters/{manifest.get('id')}/manifest.json: 'repo_files' must be an object or list of objects")
    for spec in specs:
        if not isinstance(spec.get("map"), dict):
            raise ValueError(f"adapters/{manifest.get('id')}/manifest.json: each repo_files entry needs a 'map' object")
        if "json_patch" in spec and not isinstance(spec["json_patch"], dict):
            raise ValueError(f"adapters/{manifest.get('id')}/manifest.json: 'json_patch' must be an object")
    return specs


def render_repo_files(root: Path, host: str) -> dict[str, bytes] | None:
    """Files a host installs straight from this repository (manifest `repo_files`), keyed by repo-relative path."""
    manifest, _ = load_adapter(root, host)
    specs = _repo_file_specs(manifest)
    if not specs:
        return None
    out: dict[str, bytes] = {}
    for spec in specs:
        bundle = build_host_bundle(root, host, spec.get("pack", "core"))
        preamble = spec.get("preamble", {})
        json_patch = spec.get("json_patch", {})
        unknown_patches = sorted(set(json_patch) - set(spec["map"]))
        if unknown_patches:
            raise ValueError(f"{host}: json_patch keys not present in map: {unknown_patches}")
        for src, dest in spec["map"].items():
            if src.endswith("/"):
                if not dest.endswith("/"):
                    raise ValueError(f"{host}: directory repo_files destination {dest!r} must end with '/'")
                if src in json_patch:
                    raise ValueError(f"{host}: json_patch target {src!r} must be a file, not a directory")
                for rel in sorted(r for r in bundle if r.startswith(src)):
                    target = dest + rel[len(src):]
                    if target in out:
                        raise ValueError(f"{host}: duplicate repo_files target {target!r}")
                    out[target] = bundle[rel]
            else:
                if dest in out:
                    raise ValueError(f"{host}: duplicate repo_files target {dest!r}")
                if src in json_patch:
                    if src in preamble:
                        raise ValueError(f"{host}: {src!r} cannot set both preamble and json_patch")
                    base_obj = json.loads(bundle[src].decode("utf-8"))
                    if not isinstance(base_obj, dict) or not isinstance(json_patch[src], dict):
                        raise ValueError(f"{host}: json_patch for {src!r} requires JSON objects")
                    merged = dict(base_obj)
                    merged.update(json_patch[src])
                    out[dest] = (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
                else:
                    out[dest] = preamble.get(src, "").encode("utf-8") + bundle[src]
    return out


def repo_file_dirs(root: Path, host: str) -> list[str]:
    manifest, _ = load_adapter(root, host)
    dirs: list[str] = []
    for spec in _repo_file_specs(manifest):
        for src, dest in spec["map"].items():
            if src.endswith("/") and dest not in dirs:
                dirs.append(dest)
    return dirs


def check_repo_files(root: Path, host: str, files: dict[str, bytes]) -> list[str]:
    issues: list[str] = []
    for rel, data in sorted(files.items()):
        path = root / rel
        if not path.is_file():
            issues.append(f"[{host}] MISSING: {rel}")
        elif path.read_bytes() != data:
            issues.append(f"[{host}] STALE: {rel}")
    for d in repo_file_dirs(root, host):
        base = root / d
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                rel = p.relative_to(root).as_posix()
                if p.is_file() and rel not in files:
                    issues.append(f"[{host}] EXTRA: {rel}")
    return issues


def _refuse_symlinks(root: Path, rel: str) -> None:
    path = root
    for part in Path(rel).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"refusing to write through symlink: {path.relative_to(root).as_posix()}")
    if not (root / rel).resolve().is_relative_to(root.resolve()):
        raise ValueError(f"refusing to write through symlink or junction outside the checkout: {rel}")


def write_repo_files(root: Path, host: str, files: dict[str, bytes]) -> None:
    dirs = repo_file_dirs(root, host)
    for rel in [*files, *dirs]:
        _refuse_symlinks(root, rel)
    for d in dirs:
        base = root / d
        if base.is_dir():
            for p in base.rglob("*"):
                if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
                    raise ValueError(f"refusing to write through symlink: {p.relative_to(root).as_posix()}")
    for d in dirs:
        base = root / d
        if base.is_dir():
            for existing in sorted(base.rglob("*"), reverse=True):
                if existing.is_file() and existing.relative_to(root).as_posix() not in files:
                    existing.unlink()
                elif existing.is_dir() and not any(existing.iterdir()):
                    existing.rmdir()
    for rel, data in sorted(files.items()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.chmod(tmp, 0o644)
            os.replace(tmp, target)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile pawstack canonical source into per-harness bundles.")
    parser.add_argument("--host", default="all", help=f"Target host ({', '.join(HARNESS_IDS)}, or all)")
    parser.add_argument("--pack", default=None, help="Skill packs: core (default), all (host-compatible), or csv")
    parser.add_argument("--out", default="dist", help="Output base directory (default: dist)")
    parser.add_argument("--root", default=None, help="Source repository root (default: parent of scripts/)")
    parser.add_argument("--install-root", default=None, help="Optional absolute install path for concrete hook/file bindings")
    parser.add_argument("--check", action="store_true", help="Verify existing output matches compiled bytes without writing")
    parser.add_argument("--write-repo-files", action="store_true", help="Also write the committed install-from-repo files a manifest declares in repo_files")
    parser.add_argument("--sources", default=None, help="Private external pack sources file (see scripts/sources.py)")
    parser.add_argument("--sources-cache", default=None, help="Cache dir for fetched git sources")
    parser.add_argument("--list-packs", action="store_true", help="Print every pack and skill as Markdown (generated from packs.json and each skill's description) and exit")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    if args.list_packs:
        try:
            sys.stdout.write(render_pack_list(root))
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        return 0
    out_base = Path(args.out)
    if not out_base.is_absolute():
        out_base = root / out_base
    install_root = Path(args.install_root).resolve() if args.install_root else None

    harness_ids = discover_harness_ids(root)
    if args.host == "all":
        hosts = list(harness_ids)
    elif args.host in harness_ids:
        hosts = [args.host]
    else:
        print(f"ERROR: unknown --host {args.host!r}. Valid: {', '.join(harness_ids)}, all", file=sys.stderr)
        return 2

    toolkits = None
    if args.sources:
        import sources as paw_sources

        try:
            toolkits = paw_sources.resolve_all(Path(args.sources), Path(args.sources_cache) if args.sources_cache else None)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    if args.pack:
        try:
            for line in pack_recommend_warnings(load_packs(root), args.pack):
                print(line, file=sys.stderr)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    all_issues: list[str] = []
    for host in hosts:
        dest = out_base / host
        pack_for_host = args.pack
        if pack_for_host is None:
            if args.check and (dest / "build-manifest.json").is_file():
                try:
                    pack_for_host = str(json.loads(read_utf8(dest / "build-manifest.json")).get("packs") or "core")
                except Exception:
                    pack_for_host = "core"
            else:
                pack_for_host = "core"
        try:
            bundle = build_host_bundle(root, host, pack_for_host, install_root=install_root, toolkits=toolkits)
        except Exception as exc:
            print(f"ERROR [{host}]: {exc}", file=sys.stderr)
            return 1

        try:
            repo_files = render_repo_files(root, host)
        except Exception as exc:
            print(f"ERROR [{host}]: {exc}", file=sys.stderr)
            return 1
        if repo_files is not None:
            if args.check:
                all_issues.extend(check_repo_files(root, host, repo_files))
            elif args.write_repo_files:
                try:
                    write_repo_files(root, host, repo_files)
                except ValueError as exc:
                    print(f"ERROR [{host}]: {exc}", file=sys.stderr)
                    return 1
                print(f"wrote {host:12s}: {len(repo_files)} committed repo files")

        if args.check:
            issues = check_bundle(dest, bundle, host)
            all_issues.extend(issues)
            status = "OK" if not issues else f"DRIFT ({len(issues)})"
            print(f"check {host:12s}: {status} ({len(bundle)} files, pack={pack_for_host})")
        else:
            write_bundle(dest, bundle)
            print(f"built {host:12s}: {dest} ({len(bundle)} files, pack={pack_for_host})")

    if args.check and all_issues:
        for line in all_issues:
            print(line, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
