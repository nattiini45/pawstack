"""Housekeeper: delete only provably owned, finished scratch; report everything else.

A scratch dir is owned when it holds a regular-file marker .pawstack-scratch.json written by
new_scratch() for a session. On that session's end, its own dirs are removed unless a guard holds.
Unmarked dirs, other sessions' dirs, symlinks, escapes and dirs holding git work are never deleted.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import time
from typing import Any

MARKER = ".pawstack-scratch.json"
ACTIVE = ".pawstack-active"


def _sid(session: str) -> str:
    return hashlib.sha256(("s:" + session).encode("utf-8")).hexdigest()[:12]


def scratch_root(explicit: str | None = None) -> Path | None:
    raw = explicit or os.environ.get("PAWSTACK_SCRATCH_ROOT")
    return Path(raw).expanduser() if raw else None


def _optin_file() -> Path:
    return Path.home() / ".pawstack" / "housekeep.json"


def _root_problem(root: Path) -> str | None:
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        return "scratch root must be an existing real directory given as an absolute path"
    real = root.resolve()
    home = Path.home().resolve()
    if real in (Path(real.anchor), home) or home.is_relative_to(real) or (real / ".git").exists():
        return "refusing a root that is /, home, an ancestor of home or a git checkout"
    return None


def machine_optin(root: Path) -> Path:
    """Explicit machine-level opt-in for session-end deletion under one dedicated scratch root."""
    problem = _root_problem(root if root.is_absolute() else Path.cwd() / root)
    if problem:
        raise ValueError(problem)
    real = root.resolve()
    f = _optin_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"scratch_root": str(real)}) + "\n", encoding="utf-8")
    return f


def machine_optout() -> bool:
    f = _optin_file()
    if f.is_file():
        f.unlink()
        return True
    return False


def machine_optin_root() -> Path | None:
    """Session-end sweeps run only with the machine opt-in file; env vars and repo config never enable them."""
    f = _optin_file()
    if f.is_symlink() or not f.is_file():
        return None
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    raw = data.get("scratch_root") if isinstance(data, dict) else None
    if not isinstance(raw, str) or not raw:
        return None
    root = Path(raw)
    return None if _root_problem(root) else root


def new_scratch(root: Path, session: str, purpose: str = "run") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    d = root / f"{''.join(c if c.isalnum() or c in '-_' else '-' for c in purpose)[:32]}-{_sid(session)[:6]}-{int(time.time())}-{os.urandom(3).hex()}"
    d.mkdir()
    (d / MARKER).write_text(json.dumps({"session": _sid(session), "created": int(time.time()), "purpose": purpose[:64]}) + "\n", encoding="utf-8")
    return d


def _git_dirty(path: Path) -> str | None:
    for head in path.rglob("HEAD"):
        g = head.parent
        if (g / "objects").is_dir() and (g / "refs").is_dir() and g.name != ".git":
            return "holds a bare git repository: review"
    for p in [path, *[x for x in path.rglob(".git")]]:
        g = p if p.name == ".git" else p / ".git"
        if not g.exists():
            continue
        top = g.parent
        try:
            st = subprocess.run(["git", "-C", str(top), "status", "--porcelain", "--ignored"], capture_output=True, text=True, timeout=5)
            un = subprocess.run(["git", "-C", str(top), "rev-list", "-n", "1", "HEAD", "--branches", "--tags", "--not", "--remotes"],
                                capture_output=True, text=True, timeout=5)
            sh = subprocess.run(["git", "-C", str(top), "stash", "list"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return "git state unreadable"
        if st.returncode != 0 or st.stdout.strip():
            return "holds a git tree with uncommitted, untracked or ignored files"
        if un.returncode != 0 or un.stdout.strip() or sh.stdout.strip():
            return "holds unpushed commits"
    return None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except (PermissionError, OSError):
        return True


def classify(root: Path, session: str) -> list[dict[str, Any]]:
    """Return one entry per child of root: action delete|keep with a reason."""
    out: list[dict[str, Any]] = []
    if not root.is_dir() or root.is_symlink():
        return out
    real_root = root.resolve()
    me = _sid(session)
    for child in sorted(root.iterdir()):
        e: dict[str, Any] = {"path": str(child), "action": "keep"}
        out.append(e)
        if child.is_symlink():
            e["reason"] = "symlink (never followed)"
            continue
        if not child.is_dir():
            e["reason"] = "loose file of unclear ownership: review"
            continue
        try:
            if child.resolve().parent != real_root:
                e["reason"] = "resolves outside scratch root"
                continue
        except OSError:
            e["reason"] = "unresolvable"
            continue
        m = child / MARKER
        if not m.is_file() or m.is_symlink():
            e["reason"] = "no ownership marker: unclear ownership, review"
            continue
        try:
            meta = json.loads(m.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = None
        if not isinstance(meta, dict):
            e["reason"] = "unreadable marker: review"
            continue
        if meta.get("session") != me:
            e["reason"] = "owned by another session (may be active)"
            continue
        act = child / ACTIVE
        if act.exists():
            try:
                pid = int(act.read_text(encoding="utf-8").strip() or "0")
            except (OSError, ValueError):
                pid = 0
            if pid and _pid_alive(pid):
                e["reason"] = "active lock held by a live process"
                continue
        escapes = []
        foreign = None
        for dp, dns, fns in os.walk(child, followlinks=False):
            if os.path.ismount(dp):
                foreign = "contains a mount point: review"
                break
            if dp != str(child) and MARKER in dns:
                foreign = "holds nested scratch of another or unknown owner: review"
                break
            if dp != str(child) and MARKER in fns:
                try:
                    inner = json.loads((Path(dp) / MARKER).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    inner = None
                if (Path(dp) / MARKER).is_symlink() or not isinstance(inner, dict) or inner.get("session") != me:
                    foreign = "holds nested scratch of another or unknown owner: review"
                    break
            for n in dns + fns:
                p = Path(dp) / n
                if p.is_symlink():
                    try:
                        tgt = p.resolve()
                    except OSError:
                        tgt = None
                    if tgt is None or not str(tgt).startswith(str(child.resolve()) + os.sep):
                        escapes.append(n)
        if foreign:
            e["reason"] = foreign
            continue
        dirty = _git_dirty(child)
        if dirty:
            e["reason"] = dirty
            continue
        e["action"] = "delete"
        e["ino"] = child.stat().st_ino
        e["reason"] = "owned by this session, finished" + (f"; {len(escapes)} escaping symlink(s) unlinked, targets untouched" if escapes else "")
    return out


def _marker_session(d: Path) -> str | None:
    m = d / MARKER
    if m.is_symlink() or not m.is_file():
        return None
    try:
        meta = json.loads(m.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return meta.get("session") if isinstance(meta, dict) else None


def sweep(root: Path, session: str, apply: bool) -> dict[str, Any]:
    plan = classify(root, session)
    deleted, kept = [], []
    for e in plan:
        if e["action"] == "delete" and apply:
            p = Path(e["path"])
            now = next((x for x in classify(root, session) if x["path"] == e["path"]), None)
            if p.is_symlink() or not p.is_dir() or not now or now["action"] != "delete" or now.get("ino") != e.get("ino"):
                e["action"], e["reason"] = "keep", "changed during sweep: re-check failed, review"
                kept.append(e)
                continue
            q = root / f".pawstack-sweep-{os.urandom(6).hex()}"
            os.rename(p, q)
            st = os.lstat(q)
            same = not stat.S_ISLNK(st.st_mode) and st.st_ino == e.get("ino") and _marker_session(q) == _sid(session)
            if not same:
                if not os.path.lexists(p):
                    os.rename(q, p)
                e["action"] = "keep"
                e["reason"] = "changed during sweep: identity check after isolation failed, review" + (
                    "" if os.path.lexists(p) and not os.path.lexists(q) else f" (left at {q.name})")
                kept.append(e)
                continue
            shutil.rmtree(q)
            deleted.append(e)
        elif e["action"] == "delete":
            deleted.append(e)
        else:
            kept.append(e)
    return {"applied": apply, "deleted": deleted, "review": kept}
