#!/usr/bin/env python3
"""Stop hook (E12): block stopping after promising a timed wait with no active wakeup.

Prevents:
- Ending a turn with "I'll wait N minutes and check back" or "scheduled a timer" while
  `fullyIdle` is true and no `schedule` tool was invoked (worker.md #5).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, read_payload

TAIL_BYTES = 131_072  # Read at most the last 128 KiB of transcript.jsonl

WAIT_PROMISE_RE = re.compile(
    r"(?:"
    r"\b(?:i(?:'ll| will)|we(?:'ll| will))\s+wait\s+(?:~?\d+|a\s+(?:few|couple))\s*(?:s|sec|second|m|min|minute|h|hr|hour)s?\b"
    r"|\bcheck\s+(?:back|again)\s+in\s+~?\d+\s*(?:s|sec|second|m|min|minute|h|hr|hour)s?\b"
    r"|\bscheduled\s+(?:a|the)?\s*(?:~?\d+[- ]?(?:s|sec|second|m|min|minute|h|hr|hour)s?\s+)?(?:timer|automatic\s+check)\b"
    r")",
    re.IGNORECASE,
)


def _last_turn_info(transcript_path: str) -> tuple[str, set[str]]:
    """Return (last_assistant_text, tool_names_since_last_user_input)."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return "", set()
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            if size > TAIL_BYTES:
                f.seek(size - TAIL_BYTES)
                f.readline()  # discard partial line
            lines = f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return "", set()

    last_text = ""
    tools_in_turn: set[str] = set()
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        stype = obj.get("type") or obj.get("role")
        if stype in ("USER_INPUT", "user"):
            last_text = ""
            tools_in_turn.clear()
            continue
        if stype in ("PLANNER_RESPONSE", "assistant", "model"):
            content = obj.get("content")
            if isinstance(content, str) and content.strip():
                last_text = content
            for tc in obj.get("tool_calls") or obj.get("toolCalls") or []:
                if isinstance(tc, dict) and isinstance(tc.get("name"), str):
                    tools_in_turn.add(tc["name"])
    return last_text, tools_in_turn


def evaluate(payload: dict) -> dict:
    # Never loop when already continuing from a Stop hook.
    if payload.get("continuationActive"):
        return {}

    reason = payload.get("terminationReason")
    if reason and reason != "NO_TOOL_CALL":
        return {}

    # If background tasks or timers are still running, stopping to wait is valid.
    if payload.get("fullyIdle") is False:
        return {}

    transcript_path = payload.get("transcriptPath", "")
    last_text, tools_in_turn = _last_turn_info(transcript_path)
    if not last_text or "schedule" in tools_in_turn:
        return {}

    if WAIT_PROMISE_RE.search(last_text):
        return {
            "decision": "continue",
            "reason": (
                "You promised a timed follow-up while fullyIdle=true and did not "
                "call `schedule` in this turn (worker.md #5, E12). Call `schedule` "
                "now, or tell the owner no automatic check is running."
            ),
        }

    return {}


def main() -> None:
    emit(evaluate(read_payload()))


if __name__ == "__main__":
    main()
