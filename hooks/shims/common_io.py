"""Bounded stdin reader and safe fail-open execution wrapper for all hook shims (E11)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any, Callable

MAX_STDIN_BYTES = 262_144  # 256 KiB hard cap (E11)


def read_stdin_bounded(max_bytes: int = MAX_STDIN_BYTES) -> str:
    """Read up to `max_bytes` from stdin without blocking on an interactive TTY."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return ""
        raw = sys.stdin.read(max_bytes + 1)
        if len(raw) > max_bytes:
            return raw[:max_bytes]
        return raw
    except OSError:
        return ""


def parse_json_safe(raw: str) -> dict[str, Any]:
    if not raw or not raw.strip():
        return {}
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except ValueError:
        return {}


def emit_json(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=True))
    sys.stdout.flush()


def record_touched_file(session_id: str, file_path: str, cwd: str, host_path_fn: Callable[[str], str], state_dir: str | Path | None = None) -> None:
    if not file_path:
        return
    from core.state import update_state

    translated = host_path_fn(file_path)
    abs_p = os.path.abspath(os.path.join(cwd or os.getcwd(), translated))
    def _mut(s: dict[str, Any]) -> None:
        touched = list(s.get("touched") or [])
        if abs_p not in touched:
            touched.append(abs_p)
        s["touched"] = touched
    update_state(session_id, _mut, namespace="session", base_dir=state_dir)


def touched_uncommitted_files(session_id: str, cwd: str, state_dir: str | Path | None = None) -> list[str]:
    from core.shell_parse import git_run
    from core.state import load_state

    st = load_state(session_id, namespace="session", base_dir=state_dir)
    touched = st.get("touched") or []
    if not touched:
        return []
    top = git_run(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return []
    porcelain = git_run(top, "status", "--porcelain", "-z", "--untracked-files=all") or ""
    dirty: set[str] = set()
    for entry in porcelain.split("\0"):
        if len(entry) > 3 and entry[2] == " ":
            dirty.add(os.path.normcase(os.path.abspath(os.path.join(top, entry[3:]))))
    out: list[str] = []
    for p in touched:
        if os.path.normcase(os.path.abspath(p)) in dirty:
            try:
                out.append(os.path.relpath(p, top).replace("\\", "/"))
            except ValueError:
                out.append(os.path.basename(p))
    return out


def unpushed_commit_count(cwd: str) -> int:
    from core.shell_parse import default_branch, git_run

    top = git_run(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return 0
    n = git_run(top, "rev-list", "--count", "@{upstream}..HEAD")
    if n is not None:
        try:
            return int(n.strip())
        except ValueError:
            return 0
    b = git_run(top, "branch", "--show-current")
    d = default_branch(top)
    if not b or not d or b == d:
        return 0
    n2 = git_run(top, "rev-list", "--count", f"origin/{d}..HEAD")
    try:
        return int((n2 or "0").strip())
    except ValueError:
        return 0


def run_shim_safely(fn: Callable[[], int]) -> int:
    """Outer fail-open boundary so unexpected internal errors never wedge tool execution."""
    try:
        return fn()
    except Exception:
        return 0
