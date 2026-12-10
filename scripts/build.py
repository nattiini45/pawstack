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
import sys
from pathlib import Path
from typing import Any

HARNESS_IDS = ("capy", "antigravity", "hermes", "claude-code", "qoder", "zcode", "workbuddy")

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


def parse_frontmatter(text: str, source_label: str) -> tuple[dict[str, Any], list[str], str]:
    """Parse YAML frontmatter without PyYAML. Returns (fields, key_order, body)."""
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


def load_packs(root: Path) -> dict[str, Any]:
    return json.loads(read_utf8(root / "packs.json"))


def resolve_pack_skills(packs_data: dict[str, Any], pack_arg: str, host: str | None = None) -> list[str]:
    packs_map = packs_data["packs"]
    if pack_arg == "all":
        selected_packs = [
            name
            for name, info in packs_map.items()
            if host is None or info.get("hosts") is None or host in info["hosts"]
        ]
    else:
        selected_packs = [p.strip() for p in pack_arg.split(",") if p.strip()]
        for p in selected_packs:
            if p not in packs_map:
                raise ValueError(f"Unknown pack {p!r}; valid packs: {', '.join(packs_map.keys())}, all")
            allowed_hosts = packs_map[p].get("hosts")
            if host is not None and allowed_hosts is not None and host not in allowed_hosts:
                raise ValueError(
                    f"Pack {p!r} is restricted to hosts {allowed_hosts}; cannot build for host {host!r}"
                )
    skills: list[str] = []
    for p in selected_packs:
        for s in packs_map[p]["skills"]:
            if s not in skills:
                skills.append(s)
    return skills


def load_adapter(root: Path, host: str) -> tuple[dict[str, Any], str]:
    adapter_dir = root / "adapters" / host
    manifest = json.loads(read_utf8(adapter_dir / "manifest.json"))
    quirks = read_utf8(adapter_dir / "quirks.md").strip() + "\n"
    missing = CANONICAL_TOKENS - set(manifest.get("tokens", {}).keys())
    extra = set(manifest.get("tokens", {}).keys()) - CANONICAL_TOKENS
    if missing:
        raise ValueError(f"adapters/{host}/manifest.json missing tokens: {sorted(missing)}")
    if extra:
        raise ValueError(f"adapters/{host}/manifest.json has non-canonical tokens: {sorted(extra)}")
    return manifest, quirks


def resolve_python_cmd(manifest: dict[str, Any]) -> str:
    """Pick the interpreter used to wire hooks and the pre-PR gate.

    Harnesses that execute hooks under a POSIX shell on Windows (WorkBuddy forces
    Git Bash) may not resolve a bare `python`/`python3`, so those adapters can pin
    an absolute interpreter via `PAWSTACK_PYTHON` or a `shutil.which` lookup.
    """
    host = manifest["id"]
    if host not in ("capy", "hermes", "workbuddy"):
        return "python"
    override = os.environ.get("PAWSTACK_PYTHON", "").strip()
    if override:
        return override
    import shutil

    for candidate in ("python3", "python"):
        found = shutil.which(candidate)
        if found:
            return Path(found).as_posix()
    return "python3" if host in ("capy", "hermes") else "python"


def effective_tokens(manifest: dict[str, Any], install_root: Path | None) -> dict[str, str]:
    tokens = dict(manifest["tokens"])
    if install_root is None:
        return tokens
    root_posix = install_root.resolve().as_posix()
    paths = manifest["paths"]
    tokens["PATH:worker"] = f"{root_posix}/{paths['worker_file']}"
    tokens["PATH:quirks"] = f"{root_posix}/{paths['quirks_file']}"
    tokens["PATH:skills"] = f"{root_posix}/{paths['skills_subdir']}"
    tokens["PATH:rules"] = f"{root_posix}/{paths['rules_file']}"
    py = resolve_python_cmd(manifest)
    tokens["PRE_PR_GATE"] = f'{py} -B "{root_posix}/hooks/shims/cli_gate.py" pre-pr'
    return tokens


def transform_skill_frontmatter(
    fields: dict[str, Any],
    order: list[str],
    skill_dir_name: str,
    manifest: dict[str, Any],
    manual_only_set: set[str],
    source_label: str,
) -> str:
    fm_cfg = manifest["frontmatter"]
    name = str(fields.get("name", "")).strip()
    if not name:
        raise ValueError(f"{source_label}: missing frontmatter 'name'")
    if fm_cfg.get("name_matches_directory", True) and name != skill_dir_name:
        raise ValueError(f"{source_label}: frontmatter name {name!r} != directory {skill_dir_name!r}")

    desc = re.sub(r"\s+", " ", str(fields.get("description", "")).strip())
    if not desc:
        raise ValueError(f"{source_label}: missing frontmatter 'description'")

    lead_limit = fm_cfg.get("description_lead_limit")
    if lead_limit:
        desc = compress_hermes_lead(desc, int(lead_limit))

    desc_limit = fm_cfg.get("description_limit")
    if desc_limit and len(desc) > int(desc_limit):
        raise ValueError(f"{source_label}: description is {len(desc)} chars (max {desc_limit})")

    is_manual = bool(fields.get("manual_only", False)) or (skill_dir_name in manual_only_set)

    out_lines = ["---", f"name: {name}", f"description: {to_yaml_inline_scalar(desc)}"]
    mode = fm_cfg["mode"]
    if mode == "denylist":
        strip = set(fm_cfg.get("strip_fields", [])) | {"name", "description"}
        for key in order:
            if key in strip:
                continue
            val = fields[key]
            out_lines.extend(_format_yaml_field(key, val))
        for cond in fm_cfg.get("conditional_fields", []):
            if cond["if_key"] == "manual_only" and is_manual == bool(cond["if_value"]):
                if cond["add_key"] not in fields:
                    out_lines.extend(_format_yaml_field(cond["add_key"], cond["add_value"]))
    elif mode == "allowlist":
        keep = [k for k in fm_cfg.get("keep_fields", ["name", "description"]) if k not in ("name", "description")]
        for key in keep:
            if key in fields:
                out_lines.extend(_format_yaml_field(key, fields[key]))
    else:
        raise ValueError(f"Unsupported frontmatter mode {mode!r} in adapter {manifest['id']}")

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


def render_hook_configs(
    host: str,
    hooks_root_ref: str,
    root: Path,
    python_cmd: str = "python",
) -> dict[str, bytes]:
    """Generate harness-specific hook configs, plugins, or bootstrapper scripts."""
    out: dict[str, bytes] = {}
    if host == "antigravity":
        shim = f"{hooks_root_ref}/shims/antigravity.py"
        cfg = {
            "pawstack": {
                "SessionStart": [
                    {"type": "command", "command": f'python -B "{shim}" SessionStart', "timeout": 5}
                ],
                "PreToolUse": [
                    {
                        "matcher": "run_command|write_file|edit_file",
                        "hooks": [
                            {"type": "command", "command": f'python -B "{shim}" PreToolUse', "timeout": 5}
                        ],
                    }
                ],
                "Stop": [
                    {"type": "command", "command": f'python -B "{shim}" Stop', "timeout": 10}
                ],
            }
        }
        out["hooks.json"] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")

    elif host == "claude-code":
        shim = f"{hooks_root_ref}/shims/claude_code.py"
        pre_matcher = "Bash|PowerShell|Agent|Task|Workflow|Read|Write|Edit|MultiEdit|NotebookEdit|SendUserFile|mcp__.*"
        post_matcher = "Bash|PowerShell|Write|Edit|MultiEdit"
        cfg = {
            "env": {
                "PYTHONUTF8": "1",
                "PYTHONIOENCODING": "utf-8",
            },
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": f'python -B "{shim}" SessionStart', "timeout": 5}]}
                ],
                "PreToolUse": [
                    {
                        "matcher": pre_matcher,
                        "hooks": [{"type": "command", "command": f'python -B "{shim}" PreToolUse', "timeout": 5}],
                    }
                ],
                "PostToolUse": [
                    {
                        "matcher": post_matcher,
                        "hooks": [{"type": "command", "command": f'python -B "{shim}" PostToolUse', "timeout": 5}],
                    }
                ],
                "Stop": [
                    {"hooks": [{"type": "command", "command": f'python -B "{shim}" Stop', "timeout": 10}]}
                ],
                "PreCompact": [
                    {"hooks": [{"type": "command", "command": f'python -B "{shim}" PreCompact', "timeout": 5}]}
                ],
            },
        }
        out["settings.hooks.json"] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")

    elif host == "qoder":
        shim = f"{hooks_root_ref}/shims/qoder.py"
        cfg = {
            "hooks": {
                "PreToolUse": [
                    {
                        "matcher": "Bash|Write|Edit",
                        "hooks": [{"type": "command", "command": f'python -B "{shim}" PreToolUse', "timeout": 5}],
                    }
                ],
                "PostToolUse": [
                    {
                        "matcher": "Read|Edit|Write",
                        "hooks": [{"type": "command", "command": f'python -B "{shim}" PostToolUse', "timeout": 5}],
                    }
                ],
                "PostToolUseFailure": [
                    {
                        "matcher": "Edit",
                        "hooks": [{"type": "command", "command": f'python -B "{shim}" PostToolUseFailure', "timeout": 5}],
                    }
                ],
                "UserPromptSubmit": [
                    {"hooks": [{"type": "command", "command": f'python -B "{shim}" UserPromptSubmit', "timeout": 5}]}
                ],
            },
            "optional_hooks": {
                "Stop": [
                    {"hooks": [{"type": "command", "command": f'python -B "{shim}" Stop', "timeout": 10}]}
                ]
            },
        }
        out["settings.hooks.json"] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")

    elif host == "hermes":
        plugin_src = root / "hooks" / "shims" / "hermes_plugin"
        if plugin_src.is_dir():
            for p in sorted(plugin_src.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                    rel = p.relative_to(plugin_src).as_posix()
                    out[f"plugins/pawstack-guard/{rel}"] = normalize_lf(p.read_text(encoding="utf-8-sig")).encode("utf-8")
        out["plugins/pawstack-guard/pawstack_hooks_root.txt"] = f"{hooks_root_ref}\n".encode("utf-8")

    elif host == "capy":
        bootstrap = """#!/usr/bin/env bash
# Idempotent Capy.ai Drive bootstrapper for pawstack.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SCOPE="user"
DRIVE="${PAWSTACK_CAPY_DRIVE:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --scope) SCOPE="$2"; shift 2 ;;
    --drive) DRIVE="$2"; shift 2 ;;
    -h|--help) echo "Usage: bash bootstrap.sh [--scope user|org] [--drive <path>]"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
if [ -z "$DRIVE" ]; then
  matches=("$HOME/.capy/drive/${SCOPE}-"*)
  [ "${#matches[@]}" -eq 1 ] && [ -d "${matches[0]}" ] || { echo "Pass --drive <path> explicitly" >&2; exit 1; }
  DRIVE="${matches[0]}"
fi
python3 -B "$SCRIPT_DIR/../../scripts/install.py" --host capy --target-dir "$DRIVE"
"""
        out["bootstrap.sh"] = bootstrap.encode("utf-8")
        guide = (
            "# Capy.ai Install & Pre-PR Gate\n\n"
            "Capy has no native PreToolUse hook API and its PR tool may bypass local git hooks.\n\n"
            "1. Install into your Drive: `python3 -B scripts/install.py --host capy --target-dir <drive>`.\n"
            "2. Before opening or updating any PR, run:\n"
            f'   `python3 -B "{hooks_root_ref}/shims/cli_gate.py" pre-pr`\n'
            "3. Preserve `preferences.yaml` and any text outside `<!-- PAWSTACK:START -->` / `<!-- PAWSTACK:END -->`.\n"
        )
        out["README-install.md"] = guide.encode("utf-8")

    elif host == "zcode":
        guide = (
            "# ZCode Advisory-First Install\n\n"
            "ZCode enforces read-before-edit, stale-write, and safety scans natively. Do not duplicate those hooks.\n\n"
            "1. Install rules & skills: `python -B scripts/install.py --host zcode --target-dir <dir> --repo-dir <repo>`.\n"
            "2. Run pre-PR / pre-push checks via per-repo git hooks or directly:\n"
            f'   `python -B "{hooks_root_ref}/shims/cli_gate.py" pre-pr`\n'
            f'3. Ready shim slot for future native ZCode hooks: `python -B "{hooks_root_ref}/shims/zcode.py" <Event>`.\n'
        )
        out["README-install.md"] = guide.encode("utf-8")

    elif host == "workbuddy":
        # WorkBuddy's hook engine is Claude-Code-compatible: same event names, same
        # `hooks` top-level key, same matcher/regex semantics. Two differences matter:
        #   - Hooks run under Git Bash on Windows, so the interpreter must be absolute.
        #   - Externally edited hooks are snapshotted at startup and require review in
        #     the `/hooks` panel, so the installer notes that in README-install.md.
        shim = f"{hooks_root_ref}/shims/workbuddy.py"
        pre_matcher = "Bash|PowerShell|Agent|Task|Workflow|Read|Write|Edit|MultiEdit|NotebookEdit|SendUserFile|mcp__.*"
        post_matcher = "Bash|PowerShell|Write|Edit|MultiEdit"
        cfg = {
            "env": {
                "PYTHONUTF8": "1",
                "PYTHONIOENCODING": "utf-8",
            },
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": f'"{python_cmd}" -B "{shim}" SessionStart', "timeout": 10}]}
                ],
                "PreToolUse": [
                    {
                        "matcher": pre_matcher,
                        "hooks": [{"type": "command", "command": f'"{python_cmd}" -B "{shim}" PreToolUse', "timeout": 10}],
                    }
                ],
                "PostToolUse": [
                    {
                        "matcher": post_matcher,
                        "hooks": [{"type": "command", "command": f'"{python_cmd}" -B "{shim}" PostToolUse', "timeout": 10}],
                    }
                ],
                "Stop": [
                    {"hooks": [{"type": "command", "command": f'"{python_cmd}" -B "{shim}" Stop', "timeout": 15}]}
                ],
                "PreCompact": [
                    {"hooks": [{"type": "command", "command": f'"{python_cmd}" -B "{shim}" PreCompact', "timeout": 10}]}
                ],
            },
        }
        out["settings.hooks.json"] = (json.dumps(cfg, indent=2) + "\n").encode("utf-8")
        guide = (
            "# WorkBuddy AI Install\n\n"
            "1. Install: `python -B scripts/install.py --host workbuddy --pack all`.\n"
            "2. WorkBuddy snapshots hooks at startup and ignores external edits until they are reviewed.\n"
            "   Open the `/hooks` panel and approve the five pawstack entries (`SessionStart`, `PreToolUse`,\n"
            "   `PostToolUse`, `Stop`, `PreCompact`) before expecting enforcement.\n"
            "3. WorkBuddy only auto-loads `AGENTS.md` from the **project root**. The installed\n"
            "   `<config>/AGENTS.md` holds the always-on pawstack block; the `SessionStart` hook re-injects it\n"
            "   into every session so the rules apply globally.\n"
            "4. Run pre-PR / pre-push checks directly when needed:\n"
            f'   `{python_cmd} -B "{hooks_root_ref}/shims/cli_gate.py" pre-pr`\n'
            "5. Preserve any text outside `<!-- PAWSTACK:START -->` / `<!-- PAWSTACK:END -->`.\n"
        )
        out["README-install.md"] = guide.encode("utf-8")

    return out


def build_host_bundle(
    root: Path,
    host: str,
    pack_arg: str,
    install_root: Path | None = None,
) -> dict[str, bytes]:
    """Compile a single harness bundle in memory as {relative_posix_path: utf8_lf_bytes}."""
    packs_data = load_packs(root)
    selected_skills = resolve_pack_skills(packs_data, pack_arg, host=host)
    manual_only_set = set(packs_data.get("manual_only", []))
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
    rules_table_path = root / "core" / "rules-table.md"
    if rules_table_path.is_file():
        rt = resolve_tokens(read_utf8(rules_table_path).strip(), tokens, f"{host}:core/rules-table.md")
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
        src = root / "skills" / skill / "SKILL.md"
        if not src.is_file():
            raise FileNotFoundError(f"Missing canonical skill file: {src}")
        raw = read_utf8(src)
        fields, order, body = parse_frontmatter(raw, f"skills/{skill}/SKILL.md")
        fm_out = transform_skill_frontmatter(
            fields, order, skill, manifest, manual_only_set, f"{host}:skills/{skill}/SKILL.md"
        )
        body_resolved = resolve_tokens(body.lstrip("\n"), tokens, f"{host}:skills/{skill}/SKILL.md")
        banner = f"<!-- AUTO-GENERATED from skills/{skill}/SKILL.md — do not edit directly -->\n"
        compiled_skill = fm_out + banner + body_resolved.rstrip("\n") + "\n"
        files[f"{skills_subdir}/{skill}/SKILL.md"] = compiled_skill.encode("utf-8")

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
    for helper_name in ("gate_diff.py", "worktree_audit.py", "decision_log.py"):
        helper_src = root / "scripts" / helper_name
        if helper_src.is_file():
            files[f"scripts/{helper_name}"] = normalize_lf(helper_src.read_text(encoding="utf-8-sig")).encode("utf-8")

    # 5. Harness hook config / plugin / bootstrapper
    hooks_root_ref = f"{install_root.resolve().as_posix()}/hooks" if install_root else "./hooks"
    files.update(render_hook_configs(host, hooks_root_ref, root, python_cmd=resolve_python_cmd(manifest)))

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile pawstack canonical source into per-harness bundles.")
    parser.add_argument("--host", default="all", help=f"Target host ({', '.join(HARNESS_IDS)}, or all)")
    parser.add_argument("--pack", default=None, help="Skill packs: core (default), all (host-compatible), or csv")
    parser.add_argument("--out", default="dist", help="Output base directory (default: dist)")
    parser.add_argument("--root", default=None, help="Source repository root (default: parent of scripts/)")
    parser.add_argument("--install-root", default=None, help="Optional absolute install path for concrete hook/file bindings")
    parser.add_argument("--check", action="store_true", help="Verify existing output matches compiled bytes without writing")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    out_base = Path(args.out)
    if not out_base.is_absolute():
        out_base = root / out_base
    install_root = Path(args.install_root).resolve() if args.install_root else None

    if args.host == "all":
        hosts = list(HARNESS_IDS)
    elif args.host in HARNESS_IDS:
        hosts = [args.host]
    else:
        print(f"ERROR: unknown --host {args.host!r}. Valid: {', '.join(HARNESS_IDS)}, all", file=sys.stderr)
        return 2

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
            bundle = build_host_bundle(root, host, pack_for_host, install_root=install_root)
        except Exception as exc:
            print(f"ERROR [{host}]: {exc}", file=sys.stderr)
            return 1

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
