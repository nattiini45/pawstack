#!/usr/bin/env python3
"""MiniMax Code Plugin V1 hook shim.

MCode uses lowercase native tool names and PowerShell for its bash tool on
Windows. Normalize those names into the existing canonical guard engine while
keeping MCode's native output contract and one-shot Stop semantics.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
from typing import Any

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))

from core.guard_harness import check_prompt_context
from core.guard_session import build_session_context, collect_repo_info, write_precompact_ledger
from core.types import HookInput
from shims import claude_code as cc_shim
from shims.common_io import emit_json, parse_json_safe, read_stdin_bounded, run_shim_safely

_PLUGIN_ROOT = Path(os.environ.get("MINIMAX_PLUGIN_ROOT") or os.environ.get("PLUGIN_ROOT") or Path(__file__).resolve().parents[2])
_PLUGIN_DATA = os.environ.get("PLUGIN_DATA") or ""
if _PLUGIN_DATA:
    tempfile.tempdir = str(Path(_PLUGIN_DATA) / "tmp")
    Path(tempfile.tempdir).mkdir(parents=True, exist_ok=True)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

_TOOL_ALIASES = {
    "bash": "Bash",
    "read": "Read",
    "write": "Write",
    "edit": "Edit",
    "task": "Task",
}


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload)
    native_name = str(payload.get("tool_name") or "")
    canonical_name = _TOOL_ALIASES.get(native_name, native_name)
    if native_name == "bash" and os.name == "nt":
        canonical_name = "PowerShell"
    normalized["tool_name"] = canonical_name
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        tool_input = dict(tool_input)
        if native_name == "task" and not tool_input.get("subagent_type"):
            tool_input["subagent_type"] = str(tool_input.get("agent_name") or "general-purpose")
        normalized["tool_input"] = tool_input
    return normalized


def handle_payload(payload: dict[str, Any], event_arg: str = "") -> tuple[int, dict[str, Any] | str | None]:
    hi = HookInput.from_payload(payload, event=event_arg, host="mcode")
    event = hi.event

    if event == "SessionStart":
        info = collect_repo_info(hi.cwd, fetch=False)
        verdict = build_session_context(
            payload,
            repo_info=info,
            cwd=hi.cwd,
            session_id=hi.session_id,
            platform=hi.platform,
        )
        rules_path = _PLUGIN_ROOT / "rules.md"
        rules = rules_path.read_text(encoding="utf-8-sig").strip() if rules_path.is_file() else ""
        context = "\n\n".join(part for part in (rules, verdict.reason if not verdict.is_allow else "") if part)
        if not context:
            return 0, None
        return 0, {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": context,
            }
        }

    if event == "UserPromptSubmit":
        verdict = check_prompt_context(payload, session_id=hi.session_id)
        if verdict.is_allow:
            return 0, None
        return 0, {"additionalContext": verdict.format_message()}

    if event == "PreCompact":
        write_precompact_ledger(hi.cwd, trigger=str(payload.get("trigger") or "unknown"), session_id=hi.session_id)
        return 0, None

    if event == "Stop":
        if payload.get("stop_hook_active"):
            return 0, None
        return cc_shim.handle_payload(_normalize_payload(payload), event_arg="Stop")

    if event in ("PreToolUse", "PostToolUse"):
        return cc_shim.handle_payload(_normalize_payload(payload), event_arg=event)

    return 0, None


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    event_arg = args[0] if args else ""

    def _run() -> int:
        payload = parse_json_safe(read_stdin_bounded())
        code, out = handle_payload(payload, event_arg=event_arg)
        if isinstance(out, dict):
            emit_json(out)
        elif isinstance(out, str) and out:
            sys.stdout.write(out)
            sys.stdout.flush()
        return code

    return run_shim_safely(_run)


if __name__ == "__main__":
    raise SystemExit(main())
