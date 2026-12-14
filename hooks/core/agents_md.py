"""E27 repo rules-file lint: dead paths/commands, duplicates, budget, leaks, markers; new-vs-old split."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re

from .guard_privacy import DEFAULT_CODE_LEAK_PATTERNS, find_leak, load_terms, load_wrong_names
from .shell_parse import default_branch, git_run

RULES_BASENAMES = frozenset({"agents.md", "claude.md", "gemini.md"})
TARGET_BYTES = 4_000
CAP_BYTES = 8_000
MARK_START = "<!-- PAWSTACK:START -->"
MARK_END = "<!-- PAWSTACK:END -->"
KEEP = "<!-- keep -->"
_SKIP_DIRS = ("dist/", "node_modules/", ".git/")
_SPAN = re.compile(r"`([^`\n]+)`")
_FENCE = re.compile(r"^\s*(```|~~~)")
_PATH_BAD = re.compile(r"[\s<>{}*$?|()\[\]=,;'\"]")
_PATH_TAIL = re.compile(r"(?::\d+(?:-\d+)?|#.*)$")
_PY = re.compile(r"^(?:python3?|py)\s+(?:-[A-Za-z]+\s+)*([^\s-][^\s]*\.py)\b")
_RUN = re.compile(r"^(?:npm|pnpm|yarn|bun)\s+run\s+([\w:.@/-]+)")
_MAKE = re.compile(r"^make\s+([\w.-]+)")
_LEGAL = re.compile(r"(?:Copyright\s*\(c\)|Adapted (?:in part )?from|SPDX-License-Identifier)", re.IGNORECASE)
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    line: int
    message: str
    fail: bool = False
    target: str = ""

    def format(self) -> str:
        return f"{self.path}:{self.line} [{self.rule}] {self.message}"


def rules_files(top: str) -> list[str]:
    listed = git_run(top, "ls-files", "-co", "--exclude-standard")
    names = listed.splitlines() if listed is not None else [n for n in os.listdir(top)]
    out = []
    for rel in names:
        rel = rel.strip().replace("\\", "/")
        if rel and rel.rsplit("/", 1)[-1].lower() in RULES_BASENAMES and not rel.startswith(_SKIP_DIRS):
            if Path(top, rel).is_file():
                out.append(rel)
    return sorted(set(out))


def _norm(line: str) -> str:
    s = re.sub(r"[`*_>#\-\[\]]", " ", line.lower())
    return " ".join(s.split())


def _outside_lines(text: str) -> tuple[list[tuple[int, str]], list[str]]:
    outside: list[tuple[int, str]] = []
    inside: list[str] = []
    in_block = False
    for i, line in enumerate(text.splitlines(), 1):
        if MARK_START in line:
            in_block = True
            continue
        if MARK_END in line:
            in_block = False
            continue
        (inside.append(line) if in_block else outside.append((i, line)))
    return outside, inside


def outside_bytes(text: str) -> int:
    outside, _ = _outside_lines(text)
    return sum(len(line.encode("utf-8")) + 1 for _, line in outside)


def markers_ok(text: str) -> bool:
    starts, ends = text.count(MARK_START), text.count(MARK_END)
    if (starts, ends) == (0, 0):
        return True
    return (starts, ends) == (1, 1) and text.index(MARK_START) < text.index(MARK_END)


def _path_candidate(tok: str, top: Path, here: Path) -> str | None:
    tok = _PATH_TAIL.sub("", tok.strip())
    if "/" not in tok or _PATH_BAD.search(tok) or tok.startswith(("/", "~", "-", "@", "http:", "https:", "git@")):
        return None
    rel = tok[2:] if tok.startswith("./") else tok
    first = rel.split("/", 1)[0]
    if not tok.startswith("./") and not ((top / first).is_dir() or (here / first).is_dir() or first in _head_dirs(str(top))):
        return None
    rel = rel.rstrip("/")
    if git_run(str(top), "check-ignore", "-q", "--no-index", rel) is not None:
        return None
    return rel


def _head_dirs(top: str) -> frozenset[str]:
    return frozenset((git_run(top, "ls-tree", "-d", "--name-only", "HEAD") or "").split())


def _make_targets(top: Path) -> set[str] | None:
    for name in ("GNUmakefile", "makefile", "Makefile"):
        p = top / name
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="replace")
            return set(re.findall(r"^([\w.-]+)\s*:(?!=)", text, re.MULTILINE))
    return None


def _npm_scripts(top: Path) -> set[str] | None:
    p = top / "package.json"
    if not p.is_file():
        return None
    try:
        scripts = json.loads(p.read_text(encoding="utf-8")).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        return set()
    return set(scripts) if isinstance(scripts, dict) else set()


def _command_finding(cmd: str, top: Path, here: Path) -> tuple[str, str] | None:
    cmd = cmd.strip().lstrip("$ ").strip()
    m = _PY.match(cmd)
    if m:
        script = m.group(1).removeprefix("./")
        if re.search(r"[<>{}$\"']", script):
            return None
        if not ((top / script).is_file() or (here / script).is_file()):
            return f"`{cmd}` runs `{script}`, which does not exist", script
        return None
    m = _RUN.match(cmd)
    if m:
        scripts = _npm_scripts(top)
        if scripts is None or m.group(1) not in scripts:
            return f"`{cmd}`: no script `{m.group(1)}` in package.json", "package.json"
        return None
    m = _MAKE.match(cmd)
    if m:
        targets = _make_targets(top)
        if targets is None or m.group(1) not in targets:
            return f"`{cmd}`: no make target `{m.group(1)}`", "Makefile"
    return None


def lint_file(top: str, rel: str, reference: str = "") -> list[Finding]:
    root = Path(top)
    p = root / rel
    here = p.parent
    text = p.read_text(encoding="utf-8", errors="replace")
    outside, inside = _outside_lines(text)
    found: list[Finding] = []

    starts, ends = text.count(MARK_START), text.count(MARK_END)
    if not markers_ok(text):
        found.append(Finding("E27:agents-md-markers", rel, 1, f"malformed PAWSTACK markers ({starts} start, {ends} end); repair so exactly one pair remains.", True))

    size = outside_bytes(text)
    if size > TARGET_BYTES:
        over = size > CAP_BYTES
        found.append(
            Finding(
                "E27:agents-md-budget", rel, 1,
                f"{size} B outside the pawstack block ({'over the' if over else 'over the target, under the'} {CAP_BYTES} B cap; target {TARGET_BYTES} B). Delete or tighten lines, or move detail into a skill or check.",
                over,
            )
        )

    seen = {_norm(line) for line in inside + reference.splitlines() if len(_norm(line)) >= 20}
    terms = DEFAULT_CODE_LEAK_PATTERNS + load_terms(top) + load_wrong_names(top)
    in_fence = False
    for no, line in outside:
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if KEEP in line:
            continue
        if not _LEGAL.search(line):
            leak = find_leak(line, terms)
            if leak:
                found.append(Finding("E27:agents-md-leak", rel, no, f"{leak['name']} (`{leak['match'][:40]}`); remove it, the file may be public.", True))
        key = _norm(line)
        if len(key) >= 20:
            if key in seen:
                found.append(Finding("E27:agents-md-duplicate", rel, no, "repeats an earlier line or the installed pawstack rules; delete it."))
            seen.add(key)
        spans = [line.strip()] if in_fence else _SPAN.findall(line)
        for span in spans:
            cmd = _command_finding(span, root, here)
            if cmd:
                found.append(Finding("E27:agents-md-dead-command", rel, no, cmd[0] + "; update or delete the line.", target=cmd[1]))
                continue
            if in_fence or " " in span.strip():
                continue
            cand = _path_candidate(span, root, here)
            if cand and not ((root / cand).exists() or (here / cand).exists()):
                found.append(Finding("E27:agents-md-dead-path", rel, no, f"`{cand}` does not exist; update or delete the line.", target=cand))
    return found


def lint_repo(top: str) -> list[Finding]:
    ref_file = os.environ.get("PAWSTACK_RULES_FILE", "")
    reference = ""
    if ref_file and Path(ref_file).is_file():
        reference = Path(ref_file).read_text(encoding="utf-8", errors="replace")
    out: list[Finding] = []
    for rel in rules_files(top):
        out.extend(lint_file(top, rel, reference))
    return out


def resolve_base(top: str, base: str | None = None) -> str:
    if base is None:
        d = default_branch(top)
        base = f"origin/{d}" if d else "HEAD"
        if not d:
            for b in ("main", "master"):
                if git_run(top, "rev-parse", "--verify", "--quiet", f"refs/heads/{b}") is not None:
                    base = b
                    break
    mb = git_run(top, "merge-base", "HEAD", base)
    return (mb or "").strip() or "HEAD"


def _changed_lines(top: str, base: str, rel: str) -> set[int] | None:
    if git_run(top, "cat-file", "-e", f"{base}:{rel}") is None:
        return None
    diff = git_run(top, "diff", "-U0", "--no-color", "--no-ext-diff", base, "--", rel) or ""
    lines: set[int] = set()
    for h in diff.splitlines():
        m = _HUNK.match(h)
        if m:
            start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            lines.update(range(start, start + count))
    return lines


def split_new(top: str, findings: list[Finding], base: str | None = None) -> tuple[list[Finding], list[Finding]]:
    """Split findings into (introduced by the branch or uncommitted work, already there at the merge-base)."""
    if not findings:
        return [], []
    mb = resolve_base(top, base)
    status = git_run(top, "diff", "--name-status", "-M", "--no-color", mb) or ""
    touched: set[str] = set()
    removed: set[str] = set()
    for row in status.splitlines():
        parts = row.split("\t")
        if len(parts) < 2:
            continue
        touched.update(parts[1:])
        if parts[0].startswith(("D", "R")):
            removed.add(parts[1])
    changed: dict[str, set[int] | None] = {}
    new: list[Finding] = []
    old: list[Finding] = []
    for f in findings:
        if f.path not in changed:
            changed[f.path] = _changed_lines(top, mb, f.path)
        lines = changed[f.path]
        if lines is None:
            is_new = True
        elif f.rule == "E27:agents-md-budget":
            base_text = git_run(top, "show", f"{mb}:{f.path}") or ""
            limit = CAP_BYTES if f.fail else TARGET_BYTES
            is_new = outside_bytes(base_text) <= limit
        elif f.rule == "E27:agents-md-markers":
            is_new = markers_ok(git_run(top, "show", f"{mb}:{f.path}") or "")
        else:
            is_new = f.line in lines
            if not is_new and f.target:
                t = f.target.rstrip("/")
                is_new = t in removed or any(r.startswith(t + "/") for r in removed) or (
                    f.rule == "E27:agents-md-dead-command" and t in touched
                )
        (new if is_new else old).append(f)
    return new, old
