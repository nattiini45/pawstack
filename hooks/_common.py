"""Shared bounded stdin/stdout helpers for pawstack lifecycle hooks.

All hooks use Python 3 stdlib only, fail open on malformed or missing input,
and never block indefinitely on an open stdin pipe.
"""

from __future__ import annotations

import json
import sys
from typing import Any

MAX_STDIN_BYTES = 1_048_576  # 1 MiB safety cap


def read_payload() -> dict[str, Any]:
    """Read a bounded JSON object from stdin; return {} on empty or invalid input."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        raw = sys.stdin.buffer.read(MAX_STDIN_BYTES)
        if not raw:
            return {}
        data = json.loads(raw.decode("utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def extract_command(payload: dict[str, Any]) -> str:
    """Extract the shell command string from Antigravity or Claude Code PreToolUse payloads."""
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict):
            for key in ("CommandLine", "command", "cmd"):
                val = args.get(key)
                if isinstance(val, str):
                    return val
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        for key in ("command", "CommandLine", "cmd"):
            val = tool_input.get(key)
            if isinstance(val, str):
                return val
    return ""


def emit(obj: dict[str, Any]) -> None:
    """Write a single strict JSON object to stdout and exit 0."""
    sys.stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
    sys.stdout.flush()
