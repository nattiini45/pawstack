#!/usr/bin/env python3
"""PreToolUse hook (E13): catch recurring Windows PowerShell 5.1 & inline-script traps.

Prevents:
- Unquoted `&&` / `||` command chaining in Windows PowerShell 5.1.
- Multi-line or heavily quoted inline `python -c` commands that break under shell escaping.
- Calling `rg` when ripgrep is not installed on PATH.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, extract_command, read_payload

INLINE_PY_RE = re.compile(
    r"(?:^|[;&|\n])\s*(?:python3?|py)(?:\.exe)?\s+(?:-[A-Za-z]+\s+)*-c\s+(.+)",
    re.DOTALL,
)
RG_CMD_RE = re.compile(r"(?:^|[;&|\n])\s*rg(?:\.exe)?\s")


def _is_powershell5() -> bool:
    override = os.environ.get("PAWSTACK_SHELL", "").strip().lower()
    if override:
        return override in ("powershell", "powershell5", "winps")
    return os.name == "nt"


def _has_unquoted_and_or(cmd: str) -> bool:
    """Detect `&&` or `||` outside single or double quotes."""
    in_single = False
    in_double = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if ch == "\\" and in_double and i + 1 < n:
            i += 2
            continue
        if ch == "`" and (in_double or not in_single) and i + 1 < n:
            i += 2
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double and i + 1 < n:
            pair = cmd[i : i + 2]
            if pair in ("&&", "||"):
                return True
        i += 1
    return False


def _is_fragile_inline_python(cmd: str) -> bool:
    m = INLINE_PY_RE.search(cmd)
    if not m:
        return False
    body = m.group(1)
    if "\n" in body or "\\n" in body:
        return True
    # Long one-liners with nested quotes routinely mangle under PowerShell/cmd
    if len(body) > 200 and ("'" in body and '"' in body):
        return True
    return False


def evaluate(payload: dict) -> dict:
    cmd = extract_command(payload)
    if not cmd:
        return {"decision": "allow"}

    if _is_powershell5() and _has_unquoted_and_or(cmd):
        return {
            "decision": "deny",
            "reason": (
                "PowerShell 5.1 rejects `&&` and `||`; chain commands with `;` "
                "and check `$LASTEXITCODE` (E13)."
            ),
        }

    if _is_fragile_inline_python(cmd):
        return {
            "decision": "deny",
            "reason": (
                "Multi-line or heavily quoted inline `python -c` breaks under shell "
                "quoting; write a `.py` file to scratch and run `python <file>` (E13)."
            ),
        }

    if (
        RG_CMD_RE.search(cmd)
        and os.environ.get("PAWSTACK_SKIP_RG_CHECK", "") != "1"
        and shutil.which("rg") is None
    ):
        return {
            "decision": "deny",
            "reason": (
                "`rg` is not on PATH on this machine; use `git grep` or "
                "`Select-String` instead (E13)."
            ),
        }

    return {"decision": "allow"}


def main() -> None:
    emit(evaluate(read_payload()))


if __name__ == "__main__":
    main()
