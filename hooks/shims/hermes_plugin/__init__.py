"""Native Hermes plugin (`pawstack-guard`): in-process pre_llm_call + PreToolUse guards.

Never touches `SOUL.md` (and blocks unapproved edits to `SOUL.md`/`CLAUDE.md`/`AGENTS.md`
via `guard_rules`). Runs Hermes-specific `guard_patch` & sliding-window `guard_loop` plus
universal `/careful`, `/freeze`, git, shell, privacy, and agent checks.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

def _resolve_hooks_root() -> Path:
    here = Path(__file__).resolve()
    # (a) Explicit pointer file written by scripts/build.py for installed Hermes plugins.
    ptr = here.parent / "pawstack_hooks_root.txt"
    if ptr.is_file():
        try:
            raw = ptr.read_text(encoding="utf-8", errors="replace").strip()
            if raw:
                first = raw.splitlines()[0].strip()
                cand = Path(os.path.expanduser(first))
                if not cand.is_absolute():
                    cand = (here.parent / cand).resolve()
                if (cand / "core").is_dir():
                    return cand
        except OSError:
            pass
    # (b) Installed bundle layout: <target>/plugins/pawstack-guard/__init__.py alongside <target>/hooks/.
    if len(here.parents) >= 3:
        sibling_hooks = here.parents[2] / "hooks"
        if (sibling_hooks / "core").is_dir():
            return sibling_hooks
        # (c) In-repo layout: hooks/shims/hermes_plugin/__init__.py -> hooks/.
        return here.parents[2]
    return here.parent


_HOOKS_ROOT = _resolve_hooks_root()
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))

from core.guard_agent import AgentContext, check_agent_spawn, check_db_cli, check_mcp_and_media
from core.guard_destructive import check_destructive
from core.guard_freeze import check_freeze
from core.guard_git import check_git_command, make_live_git_context
from core.guard_harness import guard_loop, guard_patch
from core.guard_privacy import PrivacyContext, check_forge_privacy
from core.guard_rules import check_rule_write
from core.guard_shell import check_file_path_windows, check_shell
from core.types import Decision, HookInput, Verdict, allow, strongest

_SHELL_TOOLS = frozenset({"terminal", "Bash", "PowerShell", "execute_code"})
_EDIT_TOOLS = frozenset({"patch", "edit", "Edit", "edit_file"})
_WRITE_TOOLS = frozenset({"patch", "write_file", "edit", "Edit", "Write", "edit_file", "write"})
_FILE_TOOLS = frozenset({"read_file", "Read", "patch", "write_file", "edit", "Edit", "Write"})
_AGENT_TOOLS = frozenset({"delegate_task", "Agent", "Task", "Workflow"})


def pre_llm_call(context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Hermes pre_llm_call hook: lightweight standing-rule reminder without mutating SOUL.md."""
    ctx = context if isinstance(context, dict) else {}
    reminder = (
        "[pawstack-guard] Verify live effects before claiming done; locate/read slice before patching; "
        "respect /careful, /freeze, and protected owner rule files; stop on repeated tool loops."
    )
    out = dict(ctx)
    existing = out.get("system_reminders")
    if isinstance(existing, list):
        out["system_reminders"] = [*existing, reminder]
    else:
        out["system_reminders"] = [reminder]
    return out


def evaluate_tool_call(
    payload: dict[str, Any],
    state_dir: str | Path | None = None,
) -> Verdict:
    """Evaluate a Hermes PreToolUse payload through core + Hermes-specific guards."""
    hi = HookInput.from_payload(payload, event="PreToolUse", host="hermes")
    verdicts: list[Verdict] = [
        guard_loop(payload, session_id=hi.session_id, state_dir=state_dir, platform=hi.platform)
    ]

    if hi.tool_name in _EDIT_TOOLS:
        verdicts.append(guard_patch(payload, platform=hi.platform))
    if hi.tool_name in _WRITE_TOOLS:
        verdicts.append(
            check_freeze(hi.file_path, cwd=hi.cwd, session_id=hi.session_id, state_dir=state_dir, platform=hi.platform)
        )
        verdicts.append(check_rule_write(payload, platform=hi.platform))
    if hi.tool_name in _FILE_TOOLS:
        verdicts.append(check_file_path_windows(hi.file_path, platform=hi.platform))

    if hi.tool_name in _SHELL_TOOLS and hi.command:
        git_ctx = make_live_git_context(hi.cwd, platform=hi.platform)
        priv_ctx = PrivacyContext(cwd=hi.cwd, platform=hi.platform)
        verdicts.append(
            check_destructive(
                hi.command, tool_name=hi.tool_name, host="hermes", platform=hi.platform, cwd=hi.cwd, headless=hi.headless
            )
        )
        verdicts.append(check_git_command(hi.command, git_ctx, tool_name=hi.tool_name, host="hermes"))
        verdicts.append(
            check_shell(
                hi.command, tool_name=hi.tool_name, host="hermes", platform=hi.platform, run_in_background=hi.run_in_background
            )
        )
        verdicts.append(check_forge_privacy(hi.command, priv_ctx, tool_name=hi.tool_name, host="hermes"))
        verdicts.append(check_db_cli(hi.command, tool_name=hi.tool_name, host="hermes", platform=hi.platform))

    agent_ctx = AgentContext(
        cwd=hi.cwd,
        session_id=hi.session_id,
        fanout_limit=int(os.environ.get("PAWSTACK_FANOUT_LIMIT") or 10),
        state_dir=state_dir,
        platform=hi.platform,
    )
    if hi.tool_name in _AGENT_TOOLS:
        verdicts.append(check_agent_spawn(hi.tool_name, hi.tool_input, agent_ctx))
    if hi.tool_name.startswith("mcp__") or hi.tool_name == "SendUserFile":
        verdicts.append(check_mcp_and_media(hi.tool_name, hi.tool_input, agent_ctx))

    return strongest(verdicts)


def pre_tool_use(payload: dict[str, Any], state_dir: str | Path | None = None) -> dict[str, Any]:
    """In-process Hermes PreToolUse callback returning `{allowed, decision, rule_id, message}`."""
    v = evaluate_tool_call(payload, state_dir=state_dir)
    if v.decision in (Decision.DENY, Decision.ASK):
        return {
            "allowed": False,
            "decision": v.decision.value,
            "rule_id": v.rule_id,
            "message": v.format_message(),
        }
    if v.decision == Decision.WARN:
        return {
            "allowed": True,
            "decision": "warn",
            "rule_id": v.rule_id,
            "message": v.format_message(),
        }
    return {"allowed": True, "decision": "allow", "rule_id": "", "message": ""}


def register(ctx: Any) -> None:
    """Register `pre_llm_call` and `pre_tool_use` hooks with a Hermes plugin registry."""
    reg = getattr(ctx, "register_hook", None)
    if callable(reg):
        reg("pre_llm_call", pre_llm_call)
        reg("pre_tool_use", pre_tool_use)


if __name__ == "__main__":
    # Optional CLI invocation: `python -B hooks/shims/hermes_plugin/__init__.py PreToolUse`
    from shims.common_io import emit_json, parse_json_safe, read_stdin_bounded, run_shim_safely

    def _cli() -> int:
        payload = parse_json_safe(read_stdin_bounded())
        res = pre_tool_use(payload)
        emit_json(res)
        if not res["allowed"]:
            sys.stderr.write(res["message"] + "\n")
            return 2
        return 0

    raise SystemExit(run_shim_safely(_cli))
