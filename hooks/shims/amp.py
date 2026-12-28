#!/usr/bin/env python3
"""Amp hook shim: called by the native directory plugin (`adapters/amp/files/index.ts`).

The plugin sends normalized JSON (`tool`, `input`, `command`, `files`, `cwd`, `root`,
`session_id`) and maps the reply onto Amp's event results:

- `SessionStart` / `UserPromptSubmit` (`agent.start`) -> `{"context": ...}`
- `PreToolUse` (`tool.call`)                          -> `{"decision": allow|warn|ask|deny, "message": ...}`
- `PostToolUse` (`tool.result`)                       -> `{"note": ...}`
- `Stop` (`agent.end`)                                -> `{"continue": ...}`

Internal failures are reported as `{"error": ...}` instead of an empty success, so the plugin
can tell the user that a guard did not run.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import sys
from typing import Any

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))

from core.guard_freeze import check_freeze
from core.guard_harness import check_prompt_context
from core.guard_session import build_session_context
from core.shell_parse import host_path
from core.state import load_state, update_state
from core.types import HookInput
from shims import claude_code as cc_shim
from shims.common_io import emit_json, extract_marked_block, parse_json_safe, read_stdin_bounded, record_touched_file

STOP_MARKER = "[pawstack:stop]"
_PLUGIN_ROOT = _HOOKS_ROOT.parent
_ROOT_PLACEHOLDER = "<PAWSTACK_PLUGIN_ROOT>"
# create_file and apply_patch carry whole files; the shared 256 KiB cap would drop the payload and skip the guards.
_MAX_STDIN = 16 * 1024 * 1024
_WRITE_TOOLS = {"create_file": "Write", "edit_file": "Edit", "apply_patch": "Edit"}
_PATCH_PATH = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", re.MULTILINE)
_RANK = {"allow": 0, "warn": 1, "ask": 2, "deny": 3}


def _files(payload: dict[str, Any]) -> list[str]:
    return [f for f in payload.get("files") or [] if isinstance(f, str) and f]


def _tool_payloads(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Translate one Amp tool call into Claude-style payloads, one per edited file."""
    tool = str(payload.get("tool") or "")
    ti = payload.get("input") if isinstance(payload.get("input"), dict) else {}
    root = str(payload.get("root") or payload.get("cwd") or "")
    base = {"session_id": payload.get("session_id"), "cwd": root, "tool_response": payload.get("response")}

    if payload.get("command"):
        shell_input = {"command": payload["command"]}
        return [{**base, "cwd": payload.get("cwd") or root, "tool_name": "Bash", "tool_input": shell_input}]

    if tool in _WRITE_TOOLS or _files(payload):
        text = str(ti.get("content") or ti.get("new_str") or "")
        paths = [str(ti.get("path") or "")]
        if tool == "apply_patch":
            patch = "\n".join(v for v in ti.values() if isinstance(v, str))
            paths = _PATCH_PATH.findall(patch)
            text = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
        absolute = [os.path.abspath(os.path.join(root, os.path.expanduser(host_path(p)))) for p in [*paths, *_files(payload)] if p]
        # No path at all stays as one empty target, which an active /freeze denies.
        return [
            {**base, "tool_name": _WRITE_TOOLS.get(tool, "Edit"), "tool_input": {"file_path": p, "new_string": text}}
            for p in dict.fromkeys(absolute) or [""]
        ]

    if tool == "Read":
        return [{**base, "tool_name": "Read", "tool_input": {"file_path": str(ti.get("path") or "")}}]
    return [{**base, "tool_name": tool, "tool_input": ti}]


def _pre_tool(payload: dict[str, Any], state_dir: str | Path | None) -> dict[str, Any]:
    found: list[tuple[str, str]] = []
    for item in _tool_payloads(payload):
        _, out = cc_shim.handle_payload(item, event_arg="PreToolUse", host="amp", state_dir=state_dir)
        spec = out["hookSpecificOutput"] if isinstance(out, dict) else {}
        if "permissionDecision" in spec:
            found.append((spec["permissionDecision"], spec["permissionDecisionReason"]))
        elif spec:
            found.append(("warn", spec["additionalContext"]))
    if payload.get("command"):
        # Amp reports the targets of in-place `sed`, so /freeze covers those shell writes too.
        for path in _files(payload):
            v = check_freeze(path, cwd=str(payload.get("root") or ""), session_id=payload.get("session_id"), state_dir=state_dir)
            if not v.is_allow:
                found.append((v.decision.value, v.format_message()))
    decision = max((d for d, _ in found), key=_RANK.__getitem__, default="allow")
    return {"decision": decision, "message": "\n".join(dict.fromkeys(m for d, m in found if d == decision))}


def _post_tool(payload: dict[str, Any], state_dir: str | Path | None) -> dict[str, Any]:
    notes: list[str] = []
    for item in _tool_payloads(payload):
        _, out = cc_shim.handle_payload(item, event_arg="PostToolUse", host="amp", state_dir=state_dir)
        if isinstance(out, dict):
            notes.append(out["hookSpecificOutput"]["additionalContext"])
    if payload.get("command"):
        for path in _files(payload):
            record_touched_file(str(payload.get("session_id")), path, str(payload.get("root") or ""), host_path, state_dir=state_dir)
    return {"note": "\n".join(dict.fromkeys(notes))}


def _session_context(payload: dict[str, Any], hi: HookInput, state_dir: str | Path | None) -> str:
    rules = extract_marked_block(_PLUGIN_ROOT / "rules.md")
    if not rules:
        raise RuntimeError("rules.md is missing or has no valid PAWSTACK block")
    v = build_session_context(
        payload, cwd=hi.cwd, session_id=hi.session_id, state_dir=state_dir, platform=hi.platform, install_root=_PLUGIN_ROOT
    )
    parts = ["" if v.is_allow else v.reason]
    if _ROOT_PLACEHOLDER in rules:
        parts.append(f"PAWSTACK_PLUGIN_ROOT={_PLUGIN_ROOT.as_posix()} (resolve {_ROOT_PLACEHOLDER} in pawstack rules and skills to this path).")
    return "\n\n".join(p for p in [*parts, rules] if p)


def _prompt(payload: dict[str, Any], hi: HookInput, state_dir: str | Path | None) -> dict[str, Any]:
    """Inject the rules on a thread's first turn and again after compaction (the first visible message changed)."""
    parts: list[str] = []
    context_id = str(payload.get("context_id") or "")
    st = load_state(hi.session_id, namespace="amp", base_dir=state_dir)
    seen = str(st.get("context_id") or "")
    compacted = bool(context_id and seen and context_id != seen)
    if not st.get("injected") or compacted:
        parts.append(_session_context({**payload, "source": "compact" if compacted else "startup"}, hi, state_dir))
    if not st.get("injected") or (context_id and context_id != seen):
        update_state(hi.session_id, lambda s: s.update(injected=True, context_id=context_id or seen), namespace="amp", base_dir=state_dir)
    if STOP_MARKER not in str(payload.get("prompt") or ""):
        v = check_prompt_context(payload, session_id=hi.session_id, state_dir=state_dir)
        if not v.is_allow:
            parts.append(v.format_message())
    return {"context": "\n\n".join(parts)}


def handle_payload(payload: dict[str, Any], event_arg: str = "", *, state_dir: str | Path | None = None) -> dict[str, Any]:
    if event_arg == "PreToolUse":
        return _pre_tool(payload, state_dir)
    if event_arg == "PostToolUse":
        return _post_tool(payload, state_dir)
    hi = HookInput.from_payload(payload, event=event_arg, host="amp")
    if event_arg == "SessionStart":
        return {"context": _session_context(payload, hi, state_dir)}
    if event_arg == "UserPromptSubmit":
        return _prompt(payload, hi, state_dir)
    if event_arg == "Stop":
        stop = {**payload, "stop_hook_active": STOP_MARKER in str(payload.get("prompt") or "")}
        _, out = cc_shim.handle_payload(stop, event_arg="Stop", host="amp", state_dir=state_dir)
        return {"continue": f"{STOP_MARKER} {out['reason']}"} if isinstance(out, dict) else {}
    raise ValueError(f"unknown event {event_arg!r}")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        payload = parse_json_safe(read_stdin_bounded(_MAX_STDIN))
        if not payload:
            raise ValueError("empty, oversized or invalid JSON payload")
        out = handle_payload(payload, args[0] if args else "")
    except Exception as exc:
        out = {"error": f"{type(exc).__name__}: {exc}"}
    emit_json(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
