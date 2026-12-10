"""E9/E18 Stop hook: timed-wait promises, running background tasks, uncommitted/unpushed work."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any, Callable

from .types import Verdict, allow, block_once

# Matches present/future wait promises — deliberately excludes past-tense retrospectives
# ("were still running", "stopped waiting", "was waiting").
_TIMED_WAIT_PROMISE = re.compile(
    r"(?<!stopped\s)(?<!was\s)(?<!were\s)"
    r"\b(?:"
    r"(?:I(?:'ll| will)|we(?:'ll| will))\s+(?:wait|check\s+back|report(?:\s+back)?|update(?:\s+you)?|let\s+you\s+know)"
    r"(?:\s+(?:in|after)\s+(?:\d+|a\s+(?:few|couple(?:\s+of)?)|several|one|two|three|five|ten)\s*(?:s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?))?"
    r"|(?:check\s+back|re-?check|poll\s+again)\s+in\s+(?:\d+|a\s+(?:few|couple(?:\s+of)?)|several)\s*(?:s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?)"
    r"|(?:I(?:'m| am)\s+)?waiting\s+(?:on|for)\b"
    r"|once\s+it\s+(?:finishes|returns|completes)\b"
    r"|when\s+it\s+(?:finishes|completes)\b"
    r")",
    re.IGNORECASE,
)

_PAST_TENSE_STILL_RUNNING = re.compile(r"\b(?:was|were|had\s+been)\s+still\s+running\b", re.IGNORECASE)
_PRESENT_STILL_RUNNING = re.compile(r"\b(?:is|are|'s|'re)\s+still\s+running\b", re.IGNORECASE)


def _extract_running_tasks(raw_tasks: Any) -> list[str]:
    """Safely normalize `background_tasks` whether list, dict, int, None, or malformed (PR #6 bug fix)."""
    items: list[Any] = []
    if isinstance(raw_tasks, list):
        items = raw_tasks
    elif isinstance(raw_tasks, dict):
        # Could be {id: {...}} or a single task dict.
        if any(k in raw_tasks for k in ("status", "id", "description", "command", "name")):
            items = [raw_tasks]
        else:
            items = list(raw_tasks.values())
    else:
        return []

    running: list[str] = []
    for item in items:
        if isinstance(item, dict):
            status = str(item.get("status") or "")
            if not status or re.search(r"run|pending|start|active|queued", status, re.IGNORECASE):
                label = str(item.get("description") or item.get("name") or item.get("command") or item.get("id") or "task")
                running.append(label)
        elif isinstance(item, str) and item.strip():
            running.append(item.strip())
    return running


def _count_collection(val: Any) -> int:
    if isinstance(val, (list, tuple, set)):
        return len(val)
    if isinstance(val, dict):
        return len(val)
    if isinstance(val, int) and not isinstance(val, bool):
        return max(0, val)
    return 0


def _read_last_turn_from_transcript(transcript_path: str, max_tail_bytes: int = 131072) -> tuple[str, bool]:
    """Tail last 128 KiB of an Antigravity JSONL transcript: (last_assistant_text, has_schedule_or_bg)."""
    p = Path(transcript_path)
    if not p.is_file():
        return "", False
    try:
        size = p.stat().st_size
        with p.open("rb") as fh:
            if size > max_tail_bytes:
                fh.seek(size - max_tail_bytes)
            raw = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return "", False

    last_text = ""
    has_timer = False
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        kind = str(obj.get("type") or obj.get("role") or "").upper()
        if kind in ("USER_INPUT", "USER"):
            last_text = ""
            has_timer = False
            continue
        # Detect schedule / timer tool call in the current turn.
        tool_calls = obj.get("tool_calls") or obj.get("toolCalls") or []
        if isinstance(tool_calls, list):
            for tc in tool_calls:
                name = str((tc.get("name") if isinstance(tc, dict) else tc) or "")
                if re.search(r"\b(?:schedule|cron|timer|swarm_wait)\b", name, re.IGNORECASE):
                    has_timer = True
        text = obj.get("text") or obj.get("content") or obj.get("message") or ""
        if isinstance(text, str) and text.strip():
            last_text = text
    return last_text, has_timer


def _claims_waiting(text: str) -> bool:
    if not text:
        return False
    if _TIMED_WAIT_PROMISE.search(text):
        return True
    if _PRESENT_STILL_RUNNING.search(text) and not _PAST_TENSE_STILL_RUNNING.search(text):
        return True
    return False


def check_stop(
    payload: dict[str, Any],
    touched_uncommitted: Callable[[], list[str]] | None = None,
    unpushed_commits: Callable[[], int] | None = None,
) -> Verdict:
    """Evaluate Stop hook across Claude Code, Antigravity, Qoder, and ZCode payloads.

    Always returns ALLOW when `stop_hook_active` or `continuationActive` is true
    so the hook blocks at most once per turn.
    """
    if not isinstance(payload, dict):
        return allow()
    if payload.get("stop_hook_active") or payload.get("continuationActive"):
        return allow()

    reasons: list[str] = []
    fixes: list[str] = []
    rule_ids: list[str] = []

    # 1. Running background tasks (PR #6 Stop check, resilient to non-array payloads).
    running = _extract_running_tasks(payload.get("background_tasks"))
    if running:
        rule_ids.append("E18:running-bg-tasks")
        reasons.append(f"{len(running)} background task(s) still running ({'; '.join(running[:5])})")
        fixes.append("Stop each job or confirm it has a hard stop and name it explicitly in your report.")

    # 2. Unarmed waiting promise (PR #2 E12 + PR #7 check-wait-promise.py).
    last_msg = str(payload.get("last_assistant_message") or "")
    has_armed_wake = bool(running) or _count_collection(payload.get("session_crons")) > 0
    transcript = payload.get("transcriptPath")
    if isinstance(transcript, str) and transcript.strip():
        t_text, t_timer = _read_last_turn_from_transcript(transcript)
        if not last_msg:
            last_msg = t_text
        if t_timer:
            has_armed_wake = True

    if _claims_waiting(last_msg) and not has_armed_wake:
        rule_ids.append("E18:unarmed-wait-promise")
        reasons.append("Reply promises to wait or check back later, but no background task or schedule timer is armed to wake you")
        fixes.append("Invoke a real timer/schedule or background watcher with a timeout, or state plainly that nothing will wake automatically.")

    # 3. Touched uncommitted files & unpushed commits (PR #6 H/E9).
    dirty = touched_uncommitted() if touched_uncommitted else []
    if dirty:
        rule_ids.append("E9:uncommitted-edits")
        suffix = ", ..." if len(dirty) > 6 else ""
        reasons.append(f"{len(dirty)} file(s) you edited are uncommitted ({', '.join(dirty[:6])}{suffix})")
        fixes.append("Commit the completed files by name or list them explicitly as intentional WIP in your report.")

    unpushed = unpushed_commits() if unpushed_commits else 0
    if unpushed > 0:
        rule_ids.append("E9:unpushed-commits")
        reasons.append(f"{unpushed} commit(s) on this branch are not pushed")
        fixes.append("Push the branch if ready, or note the unpushed commits explicitly.")

    if not reasons:
        return allow()
    return block_once(
        ",".join(dict.fromkeys(rule_ids)),
        "; ".join(reasons) + ".",
        " ".join(dict.fromkeys(fixes)),
    )
