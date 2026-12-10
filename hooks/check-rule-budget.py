#!/usr/bin/env python3
"""SessionStart hook (E15): warn when always-on rule files approach harness byte caps.

Prevents:
- Always-on rule files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) silently truncating past
  a harness's per-file cap (e.g. 24,000 bytes in Antigravity), dropping bottom sections.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import emit, read_payload

RULE_FILENAMES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
DEFAULT_WARN_BYTES = 20_000
DEFAULT_CAP_BYTES = 24_000


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


def _candidate_rule_files(payload: dict) -> list[tuple[str, Path]]:
    roots: list[Path] = []
    for key in ("workspacePaths",):
        vals = payload.get(key)
        if isinstance(vals, list):
            for v in vals:
                if isinstance(v, str) and v.strip():
                    roots.append(Path(v))
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        p = Path(cwd)
        if p not in roots:
            roots.append(p)

    seen: set[Path] = set()
    candidates: list[tuple[str, Path]] = []
    for root in roots:
        for fname in RULE_FILENAMES:
            fp = root / fname
            try:
                res = fp.resolve()
            except OSError:
                continue
            if res not in seen and fp.is_file():
                seen.add(res)
                candidates.append((fname, fp))

    # Optional global rule check (skipped if PAWSTACK_SKIP_GLOBAL_RULES=1)
    if os.environ.get("PAWSTACK_SKIP_GLOBAL_RULES", "") != "1":
        for rel in ((".gemini", "config", "GEMINI.md"), (".claude", "CLAUDE.md")):
            fp = Path.home().joinpath(*rel)
            try:
                res = fp.resolve()
            except OSError:
                continue
            if res not in seen and fp.is_file():
                seen.add(res)
                candidates.append(("/".join(rel), fp))

    return candidates


def evaluate(payload: dict) -> dict:
    warn_bytes = _int_env("PAWSTACK_RULE_WARN_BYTES", DEFAULT_WARN_BYTES)
    cap_bytes = _int_env("PAWSTACK_RULE_CAP_BYTES", DEFAULT_CAP_BYTES)

    flagged: list[str] = []
    for label, fp in _candidate_rule_files(payload):
        try:
            size = fp.stat().st_size
        except OSError:
            continue
        if size >= warn_bytes:
            status = "OVER CAP (truncated)" if size > cap_bytes else "near cap"
            flagged.append(f"`{label}` ({size:,} B — {status} vs {cap_bytes:,} B)")

    if not flagged:
        return {}

    msg = (
        "Rule budget warning (E15): "
        + ", ".join(flagged)
        + ". Move verbose runbooks into on-demand `skills/` instead of appending to always-on rules."
    )
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": msg,
                }
            }
        ]
    }


def main() -> None:
    emit(evaluate(read_payload()))


if __name__ == "__main__":
    main()
