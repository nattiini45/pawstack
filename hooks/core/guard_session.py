"""E21/E22 SessionStart and PreCompact hooks: fresh base, rule budget (20/24 KB), ledger & decisions."""

from __future__ import annotations

import datetime as _dt
import json
import os
from pathlib import Path
from typing import Any, Mapping

from .shell_parse import default_branch, git_run, run_cmd
from .state import load_state, sanitize_session_id, state_root, update_state
from .types import Verdict, allow, warn

RULE_BUDGET_WARN_BYTES = 20_000
RULE_BUDGET_CAP_BYTES = 24_000
SESSION_START_LINE = "Don't settle for functional when exceptional is an option."


def session_start_line(session_id: str | None, state_dir: str | Path | None = None) -> str:
    """Return the session-start line once per session id; without an id every call is a new session."""
    if not session_id or session_id == "unknown":
        return SESSION_START_LINE
    if load_state(session_id, namespace="session-start", base_dir=state_dir).get("injected"):
        return ""
    update_state(session_id, lambda d: d.__setitem__("injected", True), namespace="session-start", base_dir=state_dir)
    return SESSION_START_LINE


def scan_rule_budgets(
    cwd: str,
    home_dir: str | Path | None = None,
    warn_bytes: int = RULE_BUDGET_WARN_BYTES,
    cap_bytes: int = RULE_BUDGET_CAP_BYTES,
) -> list[dict[str, Any]]:
    """Measure always-on rule files including `.agents/rules/*.md` and `~/.gemini/antigravity/*.md` (PR #7 bug fix)."""
    root = Path(cwd) if cwd else Path.cwd()
    home = Path(home_dir) if home_dir is not None else Path.home()
    candidates: list[Path] = [
        root / "AGENTS.md",
        root / "CLAUDE.md",
        root / "GEMINI.md",
        root / ".claude" / "CLAUDE.md",
        home / ".gemini" / "config" / "GEMINI.md",
        home / ".claude" / "CLAUDE.md",
    ]
    for glob_dir in (root / ".agents" / "rules", home / ".gemini" / "antigravity"):
        if glob_dir.is_dir():
            try:
                candidates.extend(sorted(glob_dir.glob("*.md")))
            except OSError:
                pass

    seen: set[str] = set()
    findings: list[dict[str, Any]] = []
    for p in candidates:
        try:
            key = os.path.normcase(os.path.realpath(str(p)))
        except OSError:
            continue
        if key in seen or not p.is_file():
            continue
        seen.add(key)
        try:
            size = p.stat().st_size
        except OSError:
            continue
        if size >= warn_bytes:
            findings.append(
                {
                    "path": str(p),
                    "bytes": size,
                    "status": "over_cap" if size > cap_bytes else "warn",
                    "cap": cap_bytes,
                }
            )
    return findings


def collect_repo_info(
    cwd: str,
    fetch: bool | None = None,
    fetch_timeout: float = 8.0,
) -> dict[str, Any]:
    top = git_run(cwd, "rev-parse", "--show-toplevel")
    if not top:
        return {"repo": False}

    no_fetch_file = (Path(top) / ".pawstack" / "no-start-fetch").is_file()
    if fetch is None:
        want_fetch = os.environ.get("PAWSTACK_START_FETCH") in ("1", "true", "TRUE", "yes")
    else:
        want_fetch = bool(fetch)
    fetched = False
    if want_fetch and not no_fetch_file and os.environ.get("PAWSTACK_NO_START_FETCH") not in ("1", "true", "TRUE"):
        fetched = run_cmd(["git", "fetch", "--prune", "--quiet"], cwd=top, timeout=fetch_timeout) is not None

    branch = git_run(top, "branch", "--show-current") or ""

    def _counts(rev_range: str) -> tuple[int, int]:
        out = git_run(top, "rev-list", "--left-right", "--count", rev_range)
        if not out:
            return 0, 0
        parts = out.split()
        if len(parts) != 2:
            return 0, 0
        try:
            return int(parts[0]), int(parts[1])
        except ValueError:
            return 0, 0

    upstream = git_run(top, "rev-parse", "--abbrev-ref", "@{upstream}")
    track = git_run(top, "for-each-ref", "--format=%(upstream:track)", f"refs/heads/{branch}") or ""
    _, behind = _counts("HEAD...@{upstream}") if upstream else (0, 0)
    def_b = default_branch(top)
    def_ahead, def_behind = (
        _counts(f"{def_b}...origin/{def_b}")
        if def_b and git_run(top, "rev-parse", "--verify", "--quiet", f"refs/heads/{def_b}") is not None
        else (0, 0)
    )
    dirty_out = git_run(top, "status", "--porcelain") or ""
    dirty = len([l for l in dirty_out.splitlines() if l.strip()])
    wt_out = git_run(top, "worktree", "list", "--porcelain") or ""
    worktrees = sum(1 for l in wt_out.splitlines() if l.startswith("worktree "))
    autocrlf = (git_run(top, "config", "core.autocrlf") or "unset").strip()
    return {
        "repo": True,
        "top": top,
        "fetched": fetched,
        "branch": branch,
        "behind": behind,
        "upstream_gone": "gone" in track,
        "default_branch": def_b,
        "default_ahead": def_ahead,
        "default_behind": def_behind,
        "dirty": dirty,
        "worktrees": worktrees,
        "autocrlf": autocrlf,
    }


def ledger_path(cwd: str, session_id: str | None = None, state_dir: str | Path | None = None) -> Path:
    repo_tag = sanitize_session_id(Path(cwd).name if cwd else "workspace")
    sid = sanitize_session_id(session_id)
    return state_root(state_dir) / f"ledger-{repo_tag}-{sid}.md"


def write_precompact_ledger(
    cwd: str,
    trigger: str = "unknown",
    session_id: str | None = None,
    state_dir: str | Path | None = None,
) -> tuple[Path, str]:
    """E22: persist git/worktree ledger to temp state before compaction and return summary instructions."""
    status_lines = [l for l in (git_run(cwd, "status", "--porcelain") or "").splitlines() if l.strip()]
    wt_lines = [l for l in (git_run(cwd, "worktree", "list") or "").splitlines() if l.strip()]
    branch = (git_run(cwd, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    head = (git_run(cwd, "rev-parse", "HEAD") or "").strip()
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        f"# Ledger before compaction ({now}, trigger={trigger})",
        f"branch: {branch}",
        f"head: {head}",
        f"uncommitted files: {len(status_lines)}",
        *[f"  {l}" for l in status_lines[:40]],
        "worktrees:",
        *[f"  {l}" for l in wt_lines],
    ]
    lp = ledger_path(cwd, session_id=session_id, state_dir=state_dir)
    lp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    instructions = (
        "Keep verbatim in the summary: every owner ruling and standing instruction with its wording; "
        "open asks to the owner; running background jobs with ids, timeouts, and wake mechanisms; "
        "spend against any cap; and the exact resume point. Mark any unread claims as unverified."
    )
    return lp, instructions


def skill_installed(name: str, install_root: str | Path | None = None) -> bool:
    """True when the bundle these hooks ship in carries skill `name` (build-manifest.json, else skills/<name>/)."""
    root = Path(install_root) if install_root is not None else Path(__file__).resolve().parents[2]
    try:
        skills = json.loads((root / "build-manifest.json").read_text(encoding="utf-8")).get("skills")
    except (OSError, ValueError, AttributeError):
        skills = None
    if isinstance(skills, list):
        return name in skills
    return (root / "skills" / name / "SKILL.md").is_file()


def build_session_context(
    payload: dict[str, Any],
    repo_info: dict[str, Any] | None = None,
    cwd: str = "",
    session_id: str | None = None,
    state_dir: str | Path | None = None,
    home_dir: str | Path | None = None,
    uncommitted_warn_at: int = 50,
    platform: str | None = None,
    env: Mapping[str, str] | None = None,
    install_root: str | Path | None = None,
) -> Verdict:
    """Build SessionStart context (fresh base, dirty count, OWNER/DECISIONS tail, ledger, rule budget)."""
    _ = env
    lines: list[str] = []
    rule_ids: list[str] = []
    info = repo_info if repo_info is not None else collect_repo_info(cwd or os.getcwd())
    plat = platform or ("win32" if os.name == "nt" else "posix")

    first_line = session_start_line(session_id, state_dir=state_dir)
    if first_line:
        rule_ids.append("E29:session-start-line")
        lines.append(first_line)

    if info.get("repo"):
        rule_ids.append("E22:session-base")
        fetch_note = "fetched just now" if info.get("fetched") else "remote not fetched"
        lines.append(
            f"pawstack: branch {info.get('branch') or '(detached)'} ({fetch_note}; "
            f"{info.get('dirty', 0)} uncommitted, {info.get('worktrees', 1)} worktree(s))."
        )
        if info.get("behind", 0) > 0:
            lines.append(f"Branch is {info['behind']} commit(s) behind upstream; fast-forward before building on it.")
        if info.get("upstream_gone"):
            lines.append("Branch upstream is gone (PR likely merged); cut a fresh branch from origin's default.")
        if info.get("default_behind", 0) > 0:
            lines.append(f"Local {info.get('default_branch')} is {info['default_behind']} commit(s) behind origin.")
        if info.get("default_ahead", 0) > 0 and info.get("default_behind", 0) > 0:
            lines.append(
                f"Local {info.get('default_branch')} has diverged ({info['default_ahead']} local-only); park commits before fast-forwarding."
            )
        if info.get("dirty", 0) >= uncommitted_warn_at:
            lines.append(f"WARNING: {info['dirty']} uncommitted files — commit or report outstanding work before starting new work.")
        if info.get("worktrees", 1) > 1:
            lines.append("Multiple worktrees active: never use `git stash`; read shared files before editing.")

    if plat == "win32":
        autocrlf = info.get("autocrlf", "unset")
        lines.append(
            f"Windows host{' (load `windows-host`)' if skill_installed('windows-host', install_root) else ''}: core.autocrlf={autocrlf}; write scripts >1 line to scratch files; JSON/JS UTF-8 without BOM."
        )

    # Owner decisions tail (docs/decisions/OWNER.md or DECISIONS.md).
    root = Path(cwd or os.getcwd())
    for rel in ("docs/decisions/OWNER.md", "DECISIONS.md"):
        dec = root / rel
        if dec.is_file():
            try:
                tail = "\n".join(dec.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-30:])
            except OSError:
                tail = ""
            if tail:
                rule_ids.append("E22:decisions")
                lines.append(f"Owner decisions on file ({rel}, last 30 lines — never re-ask settled rulings):\n{tail}")
            break

    # E21: always-on rule-file byte budget check (20 KB warn / 24 KB cap).
    budget_hits = scan_rule_budgets(cwd or os.getcwd(), home_dir=home_dir)
    for hit in budget_hits:
        rule_ids.append("E21:rule-budget")
        label = "OVER 24 KB CAP (silent truncation risk!)" if hit["status"] == "over_cap" else "approaching 24 KB cap"
        lines.append(f"E21 rule budget: `{hit['path']}` is {hit['bytes']:,} bytes ({label}). Trim or move procedures into skills/.")

    # E22: compaction ledger re-injection.
    if str(payload.get("source") or "") == "compact":
        rule_ids.append("E22:compact-resume")
        lp = ledger_path(cwd or os.getcwd(), session_id=session_id, state_dir=state_dir)
        if lp.is_file():
            try:
                lines.append(lp.read_text(encoding="utf-8", errors="replace").strip())
            except OSError:
                pass
        pickup = "load `pickup`, " if skill_installed("pickup", install_root) else ""
        lines.append(
            f"Context was just compacted: {pickup}re-read running jobs/locks/git state, and check OWNER.md/DECISIONS.md before re-asking."
        )

    if not lines:
        return allow()
    return warn(",".join(dict.fromkeys(rule_ids)) or "E22:session-context", "\n".join(lines))
