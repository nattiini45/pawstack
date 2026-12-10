#!/usr/bin/env python3
"""WorkBuddy AI hook shim: PreToolUse, PostToolUse, Stop, SessionStart, PreCompact.

WorkBuddy's hook engine is Claude-Code-compatible (same event names, same
`hooks` top-level key, same regex matchers, same stdin payload shape), so this
shim mirrors `claude_code.py` with three deliberate differences:

1. `SessionStart` additionally re-injects the installed always-on rules block.
   WorkBuddy only auto-loads `AGENTS.md` from the *project root*, never from the
   config dir, so a globally installed pawstack block would otherwise stay inert.
2. `Stop` blocks with `{"continue": false, "reason": ...}`. WorkBuddy deprecated
   the legacy `decision: "block"` field and warns when it is used.
3. `PreToolUse` warn verdicts use `additionalContext`, which WorkBuddy wraps in a
   `system-reminder` for the agent rather than blocking the call.

Stdout JSON, exit code 0 on every path (fail-open outer wrapper).
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))

from core.guard_agent import AgentContext, check_agent_spawn, check_db_cli, check_mcp_and_media
from core.guard_destructive import check_destructive
from core.guard_freeze import check_freeze
from core.guard_git import check_git_command, make_live_git_context
from core.guard_post_edit import check_post_tool
from core.guard_privacy import PrivacyContext, check_forge_privacy
from core.guard_rules import check_rule_write
from core.guard_session import build_session_context, write_precompact_ledger
from core.guard_shell import check_file_path_windows, check_shell
from core.guard_stop import check_stop
from core.shell_parse import host_path
from core.types import Decision, HookInput, strongest
from shims.common_io import (
    emit_json,
    parse_json_safe,
    read_stdin_bounded,
    record_touched_file,
    run_shim_safely,
    touched_uncommitted_files,
    unpushed_commit_count,
)

_SHELL_TOOLS = frozenset({"Bash", "PowerShell", "Shell", "shell"})
_FILE_WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
_FILE_ALL_TOOLS = frozenset({"Read", "Write", "Edit", "MultiEdit", "NotebookEdit"})
_AGENT_TOOLS = frozenset({"Agent", "Task", "Workflow"})

# Cap on re-injected rules bytes. WorkBuddy truncates rule files around 24 KB and
# the pawstack always-on block targets <= 10 KB; anything larger means the file is
# not a pawstack rules file and should not be injected wholesale.
_MAX_RULES_INJECT_BYTES = 24_000
_RULES_FILENAMES = ("AGENTS.md",)
_MARKER_START = "<!-- PAWSTACK:START -->"
_MARKER_END = "<!-- PAWSTACK:END -->"


def _installed_rules_dir() -> Path:
    """Config dir that holds this hooks tree (i.e. `<config>/hooks` -> `<config>`)."""
    return _HOOKS_ROOT.parent


def _read_marked_block(path: Path) -> str:
    """Return the pawstack-marked block from an installed rules file, or ""."""
    try:
        if not path.is_file():
            return ""
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""
    if _MARKER_START not in raw or _MARKER_END not in raw:
        return ""
    start = raw.index(_MARKER_START)
    end = raw.index(_MARKER_END, start) + len(_MARKER_END)
    block = raw[start:end].strip()
    if len(block.encode("utf-8")) > _MAX_RULES_INJECT_BYTES:
        return ""
    return block


def _session_rules_context() -> str:
    """Re-inject the globally installed always-on block (WorkBuddy only auto-loads project AGENTS.md)."""
    base = _installed_rules_dir()
    for name in _RULES_FILENAMES:
        block = _read_marked_block(base / name)
        if block:
            return f"pawstack always-on rules (installed at {base / name}):\n{block}"
    return ""


def handle_payload(payload: dict[str, Any], event_arg: str = "") -> tuple[int, dict[str, Any] | str | None]:
    hi = HookInput.from_payload(payload, event=event_arg, host="workbuddy")
    event = hi.event

    if event == "PreToolUse":
        verdicts = []
        if hi.tool_name in _FILE_WRITE_TOOLS:
            verdicts.append(check_freeze(hi.file_path, cwd=hi.cwd, session_id=hi.session_id, platform=hi.platform))
            if os.environ.get("PAWSTACK_PROTECT_RULES") == "1" or (Path(hi.cwd) / ".pawstack" / "protect-rules").is_file():
                verdicts.append(check_rule_write(payload, platform=hi.platform))
        if hi.tool_name in _FILE_ALL_TOOLS:
            verdicts.append(check_file_path_windows(hi.file_path, platform=hi.platform))
        if hi.tool_name in _SHELL_TOOLS or (not hi.tool_name and hi.command):
            git_ctx = make_live_git_context(hi.cwd, is_subagent=bool(payload.get("agent_id")), platform=hi.platform)
            priv_ctx = PrivacyContext(cwd=hi.cwd, platform=hi.platform)
            shell_tool = hi.tool_name or "Bash"
            verdicts.append(
                check_destructive(
                    hi.command, tool_name=shell_tool, host="workbuddy", platform=hi.platform, cwd=hi.cwd, headless=hi.headless
                )
            )
            verdicts.append(check_git_command(hi.command, git_ctx, tool_name=shell_tool, host="workbuddy"))
            verdicts.append(
                check_shell(
                    hi.command, tool_name=shell_tool, host="workbuddy", platform=hi.platform, run_in_background=hi.run_in_background
                )
            )
            verdicts.append(check_forge_privacy(hi.command, priv_ctx, tool_name=shell_tool, host="workbuddy"))
            verdicts.append(check_db_cli(hi.command, tool_name=shell_tool, host="workbuddy", platform=hi.platform))
        agent_ctx = AgentContext(
            cwd=hi.cwd,
            session_id=hi.session_id,
            fanout_limit=int(os.environ.get("PAWSTACK_FANOUT_LIMIT") or 10),
            platform=hi.platform,
        )
        if hi.tool_name in _AGENT_TOOLS:
            verdicts.append(check_agent_spawn(hi.tool_name, hi.tool_input, agent_ctx))
        if hi.tool_name == "SendUserFile" or hi.tool_name.startswith("mcp__"):
            verdicts.append(check_mcp_and_media(hi.tool_name, hi.tool_input, agent_ctx))

        v = strongest(verdicts)
        if v.decision in (Decision.DENY, Decision.ASK):
            return 0, {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": v.decision.value,
                    "permissionDecisionReason": v.format_message(),
                }
            }
        if v.decision == Decision.WARN:
            return 0, {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": v.format_message(),
                }
            }
        return 0, None

    if event == "PostToolUse":
        if hi.tool_name in _FILE_WRITE_TOOLS and hi.file_path:
            record_touched_file(hi.session_id, hi.file_path, hi.cwd, lambda p: host_path(p, platform=hi.platform))
        v = check_post_tool(hi.tool_name, hi.tool_input, hi.tool_response, cwd=hi.cwd, platform=hi.platform)
        if not v.is_allow:
            return 0, {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": v.format_message(),
                }
            }
        return 0, None

    if event == "Stop":
        v = check_stop(
            payload,
            touched_uncommitted=lambda: touched_uncommitted_files(hi.session_id, hi.cwd),
            unpushed_commits=lambda: unpushed_commit_count(hi.cwd),
        )
        if v.decision == Decision.BLOCK_ONCE:
            # WorkBuddy deprecated `decision: "block"`; block the stop with continue=false.
            return 0, {"continue": False, "reason": v.format_message()}
        return 0, None

    if event == "SessionStart":
        v = build_session_context(payload, cwd=hi.cwd, session_id=hi.session_id, platform=hi.platform)
        parts = [p for p in (v.reason if not v.is_allow else "", _session_rules_context()) if p]
        if parts:
            return 0, {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": "\n\n".join(parts),
                }
            }
        return 0, None

    if event == "PreCompact":
        _, instructions = write_precompact_ledger(
            hi.cwd, trigger=str(payload.get("trigger") or "unknown"), session_id=hi.session_id
        )
        return 0, instructions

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
