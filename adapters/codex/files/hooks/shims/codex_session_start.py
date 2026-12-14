"""Load the compiled Pawstack contract through Codex's SessionStart event."""

import json
from pathlib import Path


MAX_RULE_BYTES = 10_000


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
    context = f"Pawstack plugin root: {root.as_posix()}\n\n{rules}"
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": context,
    }}))


if __name__ == "__main__":
    main()
