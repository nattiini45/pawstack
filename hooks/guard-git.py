#!/usr/bin/env python3
"""PreToolUse hook (E11): enforce explicit git staging, safe pushes, and clean commit text.

Prevents:
- Bulk staging (`git add -A`, `git add --all`, `git add .`) slipping scratch files or
  editor/engine side-effects into commits (worker.md #6).
- Unapproved force-push to shared default branches (`main` / `master`, worker.md #4).
- Local machine paths or configured forbidden terms in commit messages (worker.md #6, E2).
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, extract_command, read_payload

# Match `git add` followed by `-A`, `--all`, or bare `.` as a standalone argument
# (allows `.gitignore`, `./specific-file`, etc.).
BULK_ADD_RE = re.compile(
    r"(?:^|[;&|\n])\s*git(?:\s+-C\s+\S+)?\s+add\b[^;&|\n]*?(?:\s(?:-A|--all)\b|\s\.(?=\s|$|[;&|]))"
)

# Match `git push` with `--force` or `-f` (not `--force-with-lease`) on main/master
# or with no explicit branch ref.
FORCE_PUSH_RE = re.compile(
    r"(?:^|[;&|\n])\s*git(?:\s+-C\s+\S+)?\s+push\b([^;&|\n]*)"
)

LOCAL_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\|/Users/[^/\s]+/|/home/[^/\s]+/)"
)


def _check_force_push(cmd: str) -> str | None:
    for m in FORCE_PUSH_RE.finditer(cmd):
        tail = m.group(1)
        has_force = bool(re.search(r"(?:^|\s)(?:-f|--force)(?=\s|$)", tail))
        has_lease = "--force-with-lease" in tail
        if not has_force or has_lease:
            continue
        # Require explicit owner approval when targeting main/master or implicit push
        if re.search(r"\b(?:main|master)\b", tail) or len(tail.split()) <= 2:
            return (
                "Force-push to a shared/default branch requires explicit owner "
                "approval (worker.md #4, E11)."
            )
    return None


def _check_commit_privacy(cmd: str) -> str | None:
    if not re.search(r"(?:^|[;&|\n])\s*git(?:\s+-C\s+\S+)?\s+commit\b", cmd):
        return None
    if LOCAL_PATH_RE.search(cmd):
        return (
            "Commit command contains a local user path; remove paths, names "
            "and device identifiers (worker.md #6, E2)."
        )
    raw_terms = os.environ.get("PAWSTACK_FORBIDDEN_TERMS", "")
    terms = [t.strip() for t in raw_terms.split(",") if t.strip()]
    low = cmd.lower()
    for term in terms:
        if term.lower() in low:
            return (
                "Commit command matches a configured forbidden privacy term "
                "(worker.md #6, E2)."
            )
    return None


def evaluate(payload: dict) -> dict:
    cmd = extract_command(payload)
    if not cmd:
        return {"decision": "allow"}

    if BULK_ADD_RE.search(cmd):
        return {
            "decision": "deny",
            "reason": (
                "Stage files by name (worker.md #6, E11) instead of `git add -A` "
                "or `git add .`; inspect `git status` for editor side-effects first."
            ),
        }

    force_reason = _check_force_push(cmd)
    if force_reason:
        return {"decision": "force_ask", "reason": force_reason}

    privacy_reason = _check_commit_privacy(cmd)
    if privacy_reason:
        return {"decision": "deny", "reason": privacy_reason}

    return {"decision": "allow"}


def main() -> None:
    emit(evaluate(read_payload()))


if __name__ == "__main__":
    main()
