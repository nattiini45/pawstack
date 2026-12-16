#!/usr/bin/env python3
"""Read-only access to pinned upstream skill guidance that pawstack routes to but never bundles.

Zero external dependencies (Python 3.10+ stdlib only).

  upstream_refs.py status                    which families are present and verified
  upstream_refs.py fetch <family>|all        explicit opt-in: fetch the pinned commit as data
  upstream_refs.py path <family> <file>      verified absolute path of one guidance file
  upstream_refs.py list <family> [subdir]    guidance files under the family root

Checkouts live under --dir, `PAWSTACK_UPSTREAM_DIR`, or ~/.cache/pawstack/upstream, one per
<family>/<rev>. Every read re-verifies the commit, the pinned tree id of the family root, and a
clean family root and licence files (no edits, untracked files, hiding index flags or symlinks),
and fails closed otherwise. `fetch` repairs only a slot it created: the new checkout is fetched
first and the old one is kept beside it as <rev>.replaced-*; nothing is deleted, and any other
directory in a slot is refused. Only Markdown is served: launchers, scripts and
binaries in a checkout are never returned or run. Fetching disables git hooks, submodules and
LFS filters, and checks out only the family root. Nothing here updates itself: changing a pin is
a reviewed edit to PINS.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path, PurePosixPath, PureWindowsPath

PINS: dict[str, dict[str, str]] = {
    "engineering": {
        "url": "https://github.com/mattpocock/skills",
        "rev": "5863806dd4e15c63174bee4e7515a4256792ecfa",
        "root": "skills",
        "tree": "76953a7e724d1df247c12f465319563bb022f2fe",
        "licence": "MIT",
    },
    "modern-web-guidance": {
        "url": "https://github.com/GoogleChrome/modern-web-guidance",
        "rev": "4dd968349e54ca45a05dd5c818fb035c9054b022",
        "root": "skills/modern-web-guidance",
        "tree": "2bafd62db079eae1a4b6c34d0af4f9c3490266a2",
        "licence": "Apache-2.0",
    },
    "ui-sdk": {
        "url": "https://github.com/vercel-labs/ui",
        "rev": "c53df2f45c7502bebf0f52619dfe75007a309eb6",
        "root": "packages/core/skills/ui-sdk",
        "tree": "63bf0a21953be8a2a6f73f2cce4e0867ed9516c2",
        "licence": "Apache-2.0",
    },
    "impeccable": {
        "url": "https://github.com/pbakaus/impeccable",
        "rev": "924bbd194d02e5e15a227e75b5901fb0d7a4ecad",
        "root": ".agents/skills/impeccable",
        "tree": "8eee1de185fd67ec6611ba5a04ac99a869e0a5d7",
        "licence": "Apache-2.0",
    },
}
READABLE_SUFFIXES = (".md",)
DEFAULT_DIR = "~/.cache/pawstack/upstream"
OWNER_MARK = "pawstack-upstream-refs"
_GIT_SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "protocol.file.allow=always", "-c", "submodule.recurse=false"]
_GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1"}


class Unavailable(Exception):
    """The family cannot be served; callers fall back and label it."""


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "XDG_CONFIG_HOME"}
    env["HOME"] = os.devnull
    try:
        return subprocess.run(["git", *_GIT_SAFE, *args], cwd=cwd, capture_output=True, text=True,
                              env={**env, **_GIT_ENV})
    except OSError as exc:
        raise Unavailable(f"git is not available ({exc})") from exc


def _check_rel(rel: str, what: str) -> None:
    for flavour in (PurePosixPath(rel), PureWindowsPath(rel)):
        if flavour.anchor or flavour.drive or ".." in flavour.parts:
            raise Unavailable(f"{what}: {rel!r} is not a relative path inside the family root; refused")


def _inside(root: Path, target: Path, rel: str, what: str) -> Path:
    if not target.resolve().is_relative_to(root.resolve()):
        raise Unavailable(f"{what}: {rel!r} is not a relative path inside the family root; refused")
    return target


def _no_symlinks(start: Path, rel: str, what: str) -> Path:
    cur = start
    for part in Path(rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise Unavailable(f"{what}: {rel} passes through a symlink; refused")
    return cur


def base_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("PAWSTACK_UPSTREAM_DIR") or DEFAULT_DIR).expanduser()


def _pin(family: str) -> dict[str, str]:
    if family not in PINS:
        raise Unavailable(f"unknown family {family!r}; known: {', '.join(sorted(PINS))}")
    return PINS[family]


def verified_root(family: str, base: Path) -> Path:
    pin = _pin(family)
    checkout = base / family / pin["rev"]
    hint = f"run: upstream_refs.py fetch {family}"
    repair = f"rerun: upstream_refs.py fetch {family}"
    if checkout.is_symlink() or not (checkout / ".git").is_dir():
        raise Unavailable(f"{family}: no checkout at {checkout} ({hint})")
    head = _git(["rev-parse", "HEAD"], checkout)
    if head.returncode != 0 or head.stdout.strip() != pin["rev"]:
        raise Unavailable(f"{family}: checkout is not at pinned commit {pin['rev']}; refused ({repair})")
    tree = _git(["rev-parse", f"HEAD:{pin['root']}"], checkout)
    kind = _git(["cat-file", "-t", f"HEAD:{pin['root']}"], checkout)
    if tree.returncode != 0 or tree.stdout.strip() != pin["tree"] or kind.stdout.strip() != "tree":
        raise Unavailable(f"{family}: {pin['root']} does not match pinned tree {pin['tree']}; refused")
    root = _no_symlinks(checkout, pin["root"], family)
    scope = ["--", pin["root"], "LICENSE*", "NOTICE*"]
    flags = _git(["ls-files", "-v", *scope], checkout)
    if flags.returncode != 0 or any(line[:1].islower() or line[:1] == "S" for line in flags.stdout.splitlines()):
        raise Unavailable(f"{family}: checkout hides changes with index flags; refused ({repair})")
    dirty = _git(["status", "--porcelain", "--ignored", "--untracked-files=all", *scope], checkout)
    if dirty.returncode != 0 or dirty.stdout.strip():
        raise Unavailable(f"{family}: checkout has local changes under {pin['root']} or its licence files; refused ({repair})")
    if not root.is_dir():
        raise Unavailable(f"{family}: {pin['root']} is not checked out; refused")
    return root


def guidance_path(family: str, rel: str, base: Path) -> Path:
    if not rel:
        raise Unavailable(f"{family}: {rel!r} is not a relative path inside the family root; refused")
    _check_rel(rel, family)
    root = verified_root(family, base)
    target = root / rel
    if not target.name.endswith(READABLE_SUFFIXES):
        raise Unavailable(f"{family}: {rel} is not Markdown guidance; launchers, scripts and binaries are never served")
    _no_symlinks(root, rel, family)
    if not target.is_file():
        raise Unavailable(f"{family}: {rel} is not in the pinned tree")
    return _inside(root, target, rel, family).resolve()


def list_guidance(family: str, sub: str, base: Path) -> list[str]:
    if sub:
        _check_rel(sub, family)
    root = verified_root(family, base)
    start = _inside(root, _no_symlinks(root, sub, family), sub, family) if sub else root
    if not start.is_dir():
        raise Unavailable(f"{family}: {sub!r} is not a directory in the pinned tree")
    return sorted(p.relative_to(root).as_posix() for p in start.rglob("*")
                  if p.is_file() and not p.is_symlink() and p.name.endswith(READABLE_SUFFIXES))


def fetch(family: str, base: Path) -> Path:
    pin = _pin(family)
    dest = base / family / pin["rev"]
    stale = None
    if dest.exists() or dest.is_symlink():
        try:
            return verified_root(family, base)
        except Unavailable as exc:
            if dest.is_symlink() or not (dest / ".git" / OWNER_MARK).is_file():
                raise Unavailable(f"{family}: {dest} was not created by upstream_refs.py fetch; "
                                  f"it is left untouched, move it aside to refetch") from exc
            stale = exc
    try:
        (base / family).mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=f".tmp-{pin['rev']}-", dir=base / family))
    except OSError as exc:
        raise Unavailable(f"{family}: cannot create cache directory under {base} ({exc})") from exc
    try:
        for step in (["init", "-q"],
                     ["sparse-checkout", "set", "--no-cone", f"/{pin['root']}/", "/LICENSE*", "/NOTICE*"],
                     ["fetch", "-q", "--depth", "1", "--no-tags", "--filter=blob:none", pin["url"], pin["rev"]],
                     ["checkout", "-q", "--detach", pin["rev"]]):
            res = _git(step, tmp)
            if res.returncode != 0:
                last = (res.stderr.strip().splitlines() or [""])[-1]
                raise Unavailable(f"{family}: git {step[0]} failed (offline or unavailable?): {last}")
        (tmp / ".git" / OWNER_MARK).write_text(f"{family} {pin['rev']}\n", encoding="utf-8")
        try:
            if stale is not None:
                kept = dest.with_name(f"{dest.name}.replaced-{int(time.time())}-{os.getpid()}")
                os.replace(dest, kept)
                print(f"{family}: kept the unverified checkout at {kept} ({stale})", file=sys.stderr)
            os.replace(tmp, dest)
        except OSError as exc:
            raise Unavailable(f"{family}: could not place checkout at {dest} ({exc})") from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:
        return verified_root(family, base)
    except Unavailable:
        shutil.rmtree(dest, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=None, help=f"checkout base (default: $PAWSTACK_UPSTREAM_DIR or {DEFAULT_DIR})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    f = sub.add_parser("fetch"); f.add_argument("family")
    p = sub.add_parser("path"); p.add_argument("family"); p.add_argument("file")
    ls = sub.add_parser("list"); ls.add_argument("family"); ls.add_argument("subdir", nargs="?", default="")
    a = ap.parse_args(argv)
    base = base_dir(a.dir)
    try:
        if a.cmd == "status":
            bad = 0
            for fam, pin in PINS.items():
                try:
                    verified_root(fam, base)
                    print(f"{fam}: verified {pin['url']}@{pin['rev']} ({pin['licence']})")
                except Unavailable as exc:
                    bad += 1
                    print(f"{fam}: UNAVAILABLE - {exc}")
            return 1 if bad else 0
        if a.cmd == "fetch":
            for fam in (sorted(PINS) if a.family == "all" else [a.family]):
                root = fetch(fam, base)
                notices = sorted(p.name for p in (base / fam / PINS[fam]["rev"]).glob("*") if p.name.startswith(("LICENSE", "NOTICE")))
                print(f"{fam}: verified {PINS[fam]['url']}@{PINS[fam]['rev']} at {root} ({PINS[fam]['licence']}; read {', '.join(notices) or 'the upstream licence'} in the checkout)")
            return 0
        if a.cmd == "path":
            print(guidance_path(a.family, a.file, base))
            return 0
        print("\n".join(list_guidance(a.family, a.subdir, base)))
        return 0
    except Unavailable as exc:
        print(f"UNAVAILABLE: {exc}. Use the skill's fallback and label it unverified.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
