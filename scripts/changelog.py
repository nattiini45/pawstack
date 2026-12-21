#!/usr/bin/env python3
"""Changelog entries live one per change in changelog.d/<slug>.md and are folded into CHANGELOG.md at release.

    python -B scripts/changelog.py check            # entry format, and no entries left in CHANGELOG.md's Unreleased
    python -B scripts/changelog.py fold "<heading>" # move every entry under a new "## <heading>" and delete the files

An entry is one Markdown bullet ("- " first line; indented continuation lines allowed), UTF-8 with LF
endings. Fold lists entries by file name. Standard library only.
"""
from __future__ import annotations

import argparse
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
UNRELEASED = "## Unreleased"
POINTER = "Entries for unreleased changes live one per change in `changelog.d/<slug>.md`; `python -B scripts/changelog.py fold` moves them here at release."


def entries(root: Path) -> list[Path]:
    d = root / "changelog.d"
    return sorted(d.glob("*.md")) if d.is_dir() and not d.is_symlink() else []


def _open_nofollow(path: str, flags: int) -> int:
    return os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))


def read_regular(path: Path, same_path: bool = False) -> bytes | None:
    """The bytes of a regular file, read without following a symlink or blocking on a pipe; None for anything else.

    same_path also returns None when the path names another file once the read is done (a save by rename).
    """
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
        with open(path, "rb", opener=_open_nofollow) as handle:
            st = os.fstat(handle.fileno())
            if not stat.S_ISREG(st.st_mode):
                return None
            data = handle.read()
            if same_path and not os.path.samestat(st, os.lstat(path)):
                return None
            return data
    except OSError:
        return None


def snapshot(root: Path) -> tuple[dict[Path, bytes | None], bytes | None]:
    """One read of every entry and of CHANGELOG.md; check validates it and fold publishes exactly it."""
    return {f: read_regular(f) for f in entries(root)}, read_regular(root / "CHANGELOG.md")


def changelog_text(raw: bytes) -> str:
    return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def check_entry_bytes(label: str, raw: bytes) -> list[str]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{label}: not UTF-8"]
    problems = []
    if text.startswith("\ufeff"):
        problems.append(f"{label}: byte order mark")
    if "\r" in text:
        problems.append(f"{label}: CR line endings")
    if not text.endswith("\n") or text.endswith("\n\n"):
        problems.append(f"{label}: end with exactly one newline")
    lines = text.rstrip("\n").split("\n")
    if not lines[0].startswith("- ") or len(lines[0]) < 3:
        problems.append(f"{label}: first line must be a bullet ('- ')")
    for n, line in enumerate(lines[1:], 2):
        if not line.startswith("  ") or not line.strip():
            problems.append(f"{label}:{n}: one bullet per file; continuation lines are indented and not blank")
            break
    if any(line != line.rstrip() for line in lines):
        problems.append(f"{label}: trailing whitespace")
    return problems


def unreleased_body(text: str) -> tuple[int, int]:
    start = text.find(f"\n{UNRELEASED}\n")
    if start < 0:
        raise ValueError(f"CHANGELOG.md: no '{UNRELEASED}' heading")
    body = start + len(UNRELEASED) + 2
    nxt = text.find("\n## ", body)
    return body, (len(text) if nxt < 0 else nxt + 1)


def check_paths(root: Path) -> list[str]:
    """changelog.d/ and CHANGELOG.md must be real paths inside the checkout, since fold deletes and rewrites them."""
    problems = []
    for rel in ("changelog.d", "CHANGELOG.md"):
        path = root / rel
        if path.is_symlink() or (path.exists() and not path.resolve().is_relative_to(root.resolve())):
            problems.append(f"{rel}: is a symlink or leaves the checkout; fold only writes real paths inside it")
    return problems


def check(root: Path, state: tuple[dict[Path, bytes | None], bytes | None] | None = None) -> list[str]:
    problems = check_paths(root)
    if problems:
        return problems
    d = root / "changelog.d"
    if d.exists() and not d.is_dir():
        problems.append("changelog.d: is not a directory; entries go in changelog.d/<slug>.md")
    for other in sorted(d.iterdir()) if d.is_dir() else []:
        if other.name.startswith(".fold-"):
            problems.append(f"changelog.d/{other.name}: left by an interrupted fold; compare its entries with CHANGELOG.md, "
                            "move any missing there back into changelog.d/, then delete it")
        elif not other.name.endswith(".md"):
            problems.append(f"changelog.d/{other.name}: name it <slug>.md with lowercase letters, digits and hyphens")
    frags, raw = snapshot(root) if state is None else state
    for f, data in frags.items():
        label = f"changelog.d/{f.name}"
        if data is None:
            problems.append(f"{label}: not a regular file")
        elif not SLUG_RE.fullmatch(f.stem):
            problems.append(f"{label}: name it <slug>.md with lowercase letters, digits and hyphens")
        else:
            problems += check_entry_bytes(label, data)
    if raw is None:
        return problems + ["CHANGELOG.md: not a regular file"]
    try:
        text = changelog_text(raw)
        start, end = unreleased_body(text)
    except UnicodeDecodeError:
        return problems + ["CHANGELOG.md: not UTF-8"]
    except ValueError as exc:
        return problems + [str(exc)]
    if text[start:end].strip() != POINTER:
        problems.append(f"CHANGELOG.md: '{UNRELEASED}' holds only the pointer line; put the entry in changelog.d/<slug>.md")
    return problems


def fold(root: Path, heading: str, dry_run: bool = False,
         state: tuple[dict[Path, bytes | None], bytes | None] | None = None) -> str:
    state = snapshot(root) if state is None else state
    problems = check(root, state)
    if problems:
        raise ValueError("; ".join(problems))
    if not heading.strip() or "\n" in heading or "\r" in heading or heading.strip() == "Unreleased":
        raise ValueError("give the release heading on one line, e.g. '2026-12-21 — v2.1'")
    frags, original = state
    if not frags:
        raise ValueError("changelog.d/ has no entries to fold")
    path = root / "CHANGELOG.md"
    text = changelog_text(original)
    _, end = unreleased_body(text)
    body = "".join(data.decode("utf-8") for data in frags.values())
    section = f"## {heading.strip()}\n\n{body}"
    new = text[:end].rstrip("\n") + "\n\n" + section + ("\n" + text[end:] if end < len(text) else "")
    if not dry_run:
        _commit_fold(root, path, original, frags, new)
    return new


def _same_entry(staged: Path, dest: Path) -> bool:
    try:
        if staged.is_symlink():
            return dest.is_symlink() and os.readlink(dest) == os.readlink(staged)
        data = read_regular(staged, same_path=True)
        return data is not None and read_regular(dest, same_path=True) == data
    except OSError:
        return False


def _put_back(staged: Path, dest: Path) -> str:
    """Return a staged entry to dest without replacing anything there.

    "restored" when dest holds it and the staged copy is gone, "copy" when dest holds it but the staged
    copy could not be removed, "conflict" when dest exists again, the entry cannot be written back,
    or dest no longer holds it once written.
    """
    try:
        os.link(staged, dest, follow_symlinks=False)
    except FileExistsError:
        return "conflict"
    except (OSError, NotImplementedError):
        try:
            if staged.is_symlink():
                os.symlink(os.readlink(staged), dest)
            else:
                data = read_regular(staged)
                if data is None:
                    return "conflict"
                with open(dest, "xb") as handle:
                    handle.write(data)
        except OSError:
            return "conflict"
    if not _same_entry(staged, dest):
        return "conflict"
    try:
        os.unlink(staged)
    except OSError:
        return "copy"
    return "restored"


def _commit_fold(root: Path, path: Path, original: bytes, snapshot: dict[Path, bytes], new: str) -> None:
    """Move the entries aside, swap in the new CHANGELOG.md atomically, then delete them.

    Before the swap any failure puts the entries back without replacing a file recreated meanwhile,
    and an entry or CHANGELOG.md that differs from the validated snapshot aborts the fold. Once the
    swap happened, or when it cannot be told whether it did, the moved entries stay in
    changelog.d/.fold-* for check() to flag, so a retry never folds them twice; only entries still
    matching the folded bytes are deleted.
    """
    files = list(snapshot)
    staging = root / "changelog.d" / f".fold-{os.getpid()}"
    where = staging.relative_to(root).as_posix()
    staging.mkdir()

    def restore() -> None:
        result = {f.name: _put_back(staging / f.name, f) for f in reversed(files) if os.path.lexists(staging / f.name)}
        conflicts = sorted(n for n, r in result.items() if r == "conflict")
        copies = sorted(n for n, r in result.items() if r == "copy")
        if conflicts:
            print(f"WARNING: fold rolled back, but {', '.join(conflicts)} could not be put back in changelog.d/ "
                  f"(a newer file has taken the name, or writing it failed); the folded copies stay in {where} "
                  "for you to compare", file=sys.stderr)
        if copies:
            print(f"WARNING: fold rolled back and {', '.join(copies)} is back in changelog.d/, but a duplicate copy "
                  f"could not be removed from {where}; delete that copy", file=sys.stderr)
        if not conflicts and not copies:
            try:
                staging.rmdir()
            except OSError as exc:
                print(f"WARNING: fold rolled back, but {where} could not be removed ({exc}); compare anything in it "
                      "with changelog.d/, then delete it", file=sys.stderr)

    tmp = ""
    swapping = False
    try:
        for f in files:
            os.rename(f, staging / f.name)
        for f in files:
            if read_regular(staging / f.name, same_path=True) != snapshot[f]:
                raise ValueError(f"changelog.d/{f.name} changed while folding; nothing was folded, run it again")
        fd, tmp = tempfile.mkstemp(dir=root, prefix=".CHANGELOG.md.")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(new)
        os.chmod(tmp, path.stat().st_mode & 0o777)
        if read_regular(path, same_path=True) != original:
            raise ValueError("CHANGELOG.md changed while folding; nothing was folded, run it again")
        swapping = True
        os.replace(tmp, path)
    except BaseException:
        if swapping and not os.path.lexists(tmp) and read_regular(path) != original:
            raise
        try:
            if tmp:
                Path(tmp).unlink(missing_ok=True)
        except OSError as exc:
            print(f"WARNING: fold rolled back, but the temporary {Path(tmp).name} could not be deleted ({exc}); "
                  "delete it by hand", file=sys.stderr)
        finally:
            restore()
        raise
    changed = []
    try:
        for f in files:
            if read_regular(staging / f.name, same_path=True) == snapshot[f]:
                os.unlink(staging / f.name)
            else:
                changed.append(f.name)
        if not changed:
            staging.rmdir()
    except OSError as exc:
        known = f"; {', '.join(changed)} changed after the release text was built" if changed else ""
        print(f"WARNING: folded into CHANGELOG.md, but {where} could not be cleaned up ({exc}){known}; compare each "
              "file left there with CHANGELOG.md, move any whose text is missing there back into changelog.d/, "
              "then delete it", file=sys.stderr)
        return
    if changed:
        print(f"WARNING: folded into CHANGELOG.md, but {', '.join(changed)} changed after the release text was built; "
              f"the newer copies stay in {where} for you to compare with CHANGELOG.md", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(REPO_ROOT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="Validate changelog.d/ entries and the Unreleased section")
    f = sub.add_parser("fold", help="Move every entry under a new release heading and delete the entry files")
    f.add_argument("heading")
    f.add_argument("--dry-run", action="store_true", help="Print the new CHANGELOG.md, change nothing")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if args.cmd == "check":
        problems = check(root)
        for p in problems:
            print(f"ERROR: {p}", file=sys.stderr)
        if not problems:
            print(f"changelog: {len(entries(root))} entries in changelog.d/ OK")
        return 1 if problems else 0
    state = snapshot(root)
    count = len(state[0])
    try:
        out = fold(root, args.heading, args.dry_run, state)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.dry_run:
        sys.stdout.write(out)
    else:
        print(f"folded {count} entries into CHANGELOG.md under '## {args.heading.strip()}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
