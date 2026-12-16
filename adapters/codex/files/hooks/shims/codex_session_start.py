"""Load the compiled Pawstack contract through Codex's SessionStart event."""

import json
from pathlib import Path
import sys


MAX_RULE_BYTES = 10_000
_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))


def _session_id() -> str | None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except (OSError, ValueError):
        return None
    sid = payload.get("session_id") if isinstance(payload, dict) else None
    return sid if isinstance(sid, str) and sid else None


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    try:
        with (root / "rules.md").open("rb") as source:
            data = source.read(MAX_RULE_BYTES + 1)
        if len(data) > MAX_RULE_BYTES:
            return
        rules = data.decode("utf-8").strip()
    except (OSError, UnicodeError):
        return
    if not rules.startswith("<!-- PAWSTACK:START -->") or not rules.endswith("<!-- PAWSTACK:END -->"):
        return
    try:
        from core.guard_session import session_start_line
        first = session_start_line(_session_id())
    except Exception:
        first = ""
    head = f"{first}\n\n" if first else ""
    context = f"{head}Pawstack plugin root: {root.as_posix()}\n\n{rules}"
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": context,
    }}))


if __name__ == "__main__":
    main()
