#!/usr/bin/env python3
"""Simulate two pull requests from the same base that each add a skill, then merge both.

Each simulated PR adds a skill the way the base commit's layout asks: pack membership,
a third-party credit, a changelog entry, a rules-table row, README text, a test and the
regenerated committed Devin files. The script reports every file `git merge` conflicts on
(exit 1). With no conflict it runs the repo gates on the merged tree (exit 1 on a failure).

    python -B scripts/merge_sim.py                  # tracked files as they are on disk
    python -B scripts/merge_sim.py --base <rev>     # any commit, e.g. one from before changelog.d/
    python -B scripts/merge_sim.py --gates full     # also run the unittest suite on the merged tree

Layouts: a base with `scripts/changelog.py` uses per-change files (current); an older base gets the
shared-file edits the repo asked for before them, which is what the comparison is for.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HAS_DATA_FILTER = hasattr(tarfile, "data_filter")
PACKS = ("game-and-media", "verify-and-qa")
SKILL_STEMS = ("sim-alpha-check", "sim-beta-check")
SIM_ENV = {
    "GIT_AUTHOR_NAME": "merge-sim", "GIT_AUTHOR_EMAIL": "merge-sim@example.invalid",
    "GIT_COMMITTER_NAME": "merge-sim", "GIT_COMMITTER_EMAIL": "merge-sim@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
}


def _env(git_identity: bool = False) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PAWSTACK_", "GIT_")) and k != "CI"}
    if git_identity:
        env.update(SIM_ENV)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    r = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, *args], cwd=repo, env=_env(git_identity=True),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def py(repo: Path, script: str, *args: str, timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(repo / script), *args], cwd=repo, env=_env(),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _validate_archive_members(tar: tarfile.TarFile, dest: Path) -> list[tarfile.TarInfo]:
    """Ensure every archive member is a regular file or directory inside dest."""
    base = dest.resolve()
    members = tar.getmembers()
    for m in members:
        target = (dest / m.name).resolve()
        if not (m.isfile() or m.isdir()) or m.name.startswith(("/", "\\")) or not target.is_relative_to(base):
            raise ValueError(f"refusing archive member {m.name!r}")
    return members


def safe_extract(tar: tarfile.TarFile, dest: Path) -> None:
    """Extract regular files and directories only, all inside dest (for Pythons without tarfile filters)."""
    members = _validate_archive_members(tar, dest)
    for m in members:
        target = dest / m.name
        if m.isdir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        src = tar.extractfile(m)
        target.write_bytes(src.read() if src else b"")
        if os.name == "posix":
            target.chmod(0o755 if m.mode & 0o100 else 0o644)


def materialize(root: Path, base: str | None, dest: Path) -> None:
    """Copy the base tree: a commit via git archive, or the tracked files as they are on disk.

    A source tree with no `.git` at all (an unpacked archive) is copied whole, minus dist/ and caches.
    """
    if base:
        data = subprocess.run(["git", "archive", "--format=tar", base], cwd=root, env=_env(), capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            if HAS_DATA_FILTER:
                _validate_archive_members(tar, dest)
                tar.extractall(dest, filter="data")
            else:
                safe_extract(tar, dest)
        return
    if (root / ".git").exists():
        listed = subprocess.run(["git", "ls-files", "-z", "--cached"], cwd=root, env=_env(),
                                capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    else:
        skip = {".git", "dist", "__pycache__"}
        listed = [p.relative_to(root).as_posix() for p in sorted(root.rglob("*"))
                  if (p.is_file() or p.is_symlink()) and not skip & set(p.relative_to(root).parts) and p.suffix != ".pyc"]
    inside = root.resolve()
    for rel in filter(None, listed):
        src = root / rel
        if src.is_symlink():
            raise ValueError(f"{rel}: tracked symlink is refused")
        if not src.exists():
            continue
        if not src.resolve().is_relative_to(inside):
            raise ValueError(f"{rel}: resolves outside the checkout through a linked directory")
        if src.is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / rel)


def write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def edit(repo: Path, rel: str, fn) -> None:
    path = repo / rel
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    old = raw.decode("utf-8").replace("\r\n", "\n")
    new = fn(old)
    if new == old:
        raise RuntimeError(f"{rel}: simulated edit changed nothing")
    path.write_text(new, encoding="utf-8", newline=eol)


def camel(name: str) -> str:
    return "Test" + "".join(part.capitalize() for part in name.split("-"))


def register_in_packs(repo: Path, name: str, pack: str, manual: bool) -> None:
    def packs(text: str) -> str:
        block = re.search(r'("' + re.escape(pack) + r'": \{.*?"skills": \[\n)(.*?)(\n\s*\])', text, re.S)
        if block is None:
            raise RuntimeError(f"packs.json: pack {pack!r} has no skills array")
        items = block.group(2) + f',\n        "{name}"'
        text = text[:block.start(2)] + items + text[block.end(2):]
        if manual:
            m = re.search(r'("manual_only": \[\n)(.*?)(\n\s*\])', text, re.S)
            if m is None:
                raise RuntimeError("packs.json: missing manual_only array")
            text = text[:m.end(2)] + f',\n    "{name}"' + text[m.end(2):]
        return text
    edit(repo, "packs.json", packs)


def skill_files(repo: Path, name: str, pack: str, manual: bool) -> None:
    head = [f"name: {name}", f"description: Load to check {name.split('-')[1]} assets. Simulated skill for the merge test, never shipped."]
    head.append(f"pack: {pack}")
    if manual:
        head.append("manual_only: true")
    write(repo, f"skills/{name}/SKILL.md", "---\n" + "\n".join(head) + f"\n---\n# {name}\n\n1. Read the asset.\n2. Report what fails.\n")
    write(repo, f"skills/{name}/NOTICE.md", f"Adapted from example.invalid/{name} (MIT). Simulated notice.\n")


def add_skill_current(repo: Path, name: str, pack: str, manual: bool) -> None:
    skill_files(repo, name, pack, manual)
    register_in_packs(repo, name, pack, manual)
    write(repo, f"third_party/{name}.md", f"# {name} (MIT)\n\nSource: `example.invalid/{name}`. Simulated credit.\n")
    write(repo, f"changelog.d/{name}.md", f"- **`{name}` skill** (`{pack}`, on demand): simulated entry.\n")
    write(repo, f"core/rules.d/{name}.md",
          f"| `E-{name}` | Simulated rule for {name} | [`skills/{name}/SKILL.md`](../skills/{name}/SKILL.md) | skill | `core` | in-repo | none |\n")
    write(repo, f"hooks/tests/test_skill_{name.replace('-', '_')}.py",
          "import unittest\nfrom pathlib import Path\n\n\n"
          f"class {camel(name)}(unittest.TestCase):\n"
          "    def test_notice_ships(self) -> None:\n"
          f"        self.assertTrue((Path(__file__).resolve().parents[2] / \"skills\" / \"{name}\" / \"NOTICE.md\").is_file())\n")


def add_skill_legacy(repo: Path, name: str, pack: str, manual: bool) -> None:
    """The edits a skill PR made to shared files before changelog.d/ existed."""
    skill_files(repo, name, pack, manual=False)
    register_in_packs(repo, name, pack, manual)
    edit(repo, "CHANGELOG.md", lambda t: t.replace("## Unreleased\n\n", f"## Unreleased\n\n- **`{name}` skill** (`{pack}`): simulated entry.\n", 1))
    edit(repo, "THIRD_PARTY.md", lambda t: t.rstrip("\n") + f"\n\n---\n\n## 10. {name} (MIT)\n\nSource: `example.invalid/{name}`. Simulated credit.\n")
    edit(repo, "core/rules-table.md", lambda t: re.sub(r"(\| `E30` \|.*?`TestAudioDevSkills`)", lambda m: m.group(1) + f", `{camel(name)}`", t, count=1))

    def readme(text: str) -> str:
        text = re.sub(r"\*\*(\d+) playbooks", lambda m: f"**{int(m.group(1)) + 1} playbooks", text)
        text = re.sub(r"\((\d+) on hermes, (\d+) on every other", lambda m: f"({int(m.group(1)) + 1} on hermes, {int(m.group(2)) + 1} on every other", text)
        text = re.sub(r"\((\d+) skills\)", lambda m: m.group(0) if m.group(1) == "12" else f"({int(m.group(1)) + 1} skills)", text)
        text = re.sub(r"; (\d+) skills\)", lambda m: f"; {int(m.group(1)) + 1} skills)", text)
        text = re.sub(r"\(all (\d+) skills\)", lambda m: f"(all {int(m.group(1)) + 1} skills)", text)
        bullet = re.sub(r"(`" + re.escape(pack) + r"` \(all compiled hosts — )(\d+) skills\): ",
                        lambda m: f"{m.group(1)}{int(m.group(2)) + 1} skills): `{name}`, ", text, count=1)
        if bullet != text:
            return bullet
        return text.replace(f"`{pack}` (", f"`{pack}` (`{name}`, ", 1)
    edit(repo, "README.md", readme)

    def tests(text: str) -> str:
        text = re.sub(r"(assertEqual\(len\((?:manifest\[\"skills\"\]|skills|names)\), )(\d+)\)",
                      lambda m: m.group(1) + str(int(m.group(2)) + 1) + ")", text)
        return text.rstrip("\n") + f"\n\n\nclass {camel(name)}(unittest.TestCase):\n    def test_notice_ships(self) -> None:\n" \
            f"        self.assertTrue((_HOOKS_ROOT.parent / \"skills\" / \"{name}\" / \"NOTICE.md\").is_file())\n"
    edit(repo, "hooks/tests/test_hooks.py", tests)


def fresh_names(repo: Path) -> list[str]:
    """Skill names the base does not have yet (a base may already hold an earlier simulation's skills)."""
    n = 0
    while True:
        names = [stem if n == 0 else f"{stem}-{n}" for stem in SKILL_STEMS]
        if not any((repo / "skills" / name).exists() for name in names):
            return names
        n += 1


def build_repo_files(repo: Path) -> None:
    r = py(repo, "scripts/build.py", "--host", "all", "--pack", "all", "--write-repo-files")
    if r.returncode != 0:
        raise RuntimeError(f"build --write-repo-files failed:\n{r.stdout}{r.stderr}")


def gates(repo: Path, level: str, current: bool, skills: list[str]) -> list[tuple[str, int, str]]:
    runs = [("build --host all --pack all", ["scripts/build.py", "--host", "all", "--pack", "all"]),
            ("build --check", ["scripts/build.py", "--host", "all", "--pack", "all", "--check"]),
            ("check_budgets", ["scripts/check_budgets.py"])]
    if current:
        runs.append(("changelog check", ["scripts/changelog.py", "check"]))
        runs.append(("--list-packs", ["scripts/build.py", "--list-packs"]))
    out = []
    for label, cmd in runs:
        r = py(repo, *cmd)
        tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
        if label == "--list-packs" and r.returncode == 0 and not all(f"`{s}`" in r.stdout for s in skills):
            out.append((label + " lists both skills", 1, "missing a simulated skill"))
            continue
        out.append((label, r.returncode, " | ".join(tail)))
    if level == "full":
        r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "hooks/tests"], cwd=repo, env=_env(),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        failed = [line for line in r.stderr.splitlines() if line.startswith(("FAIL:", "ERROR:"))]
        out.append(("unittest", r.returncode, " | ".join(failed + r.stderr.strip().splitlines()[-1:])))
    return out


def simulate(root: Path, base: str | None, level: str, work: Path) -> int:
    repo = work / "repo"
    repo.mkdir(parents=True)
    materialize(root, base, repo)
    current = (repo / "scripts" / "changelog.py").is_file()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    print(f"base: {base or 'working tree'}; layout: {'per-change files' if current else 'shared files (legacy)'}")
    skills = fresh_names(repo)
    for i, name in enumerate(skills):
        git(repo, "checkout", "-q", "-b", f"pr-{name}", "main")
        (add_skill_current if current else add_skill_legacy)(repo, name, PACKS[i], manual=i == 1)
        build_repo_files(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"add {name}")
        changed = git(repo, "diff", "--name-only", "main", "HEAD").stdout.split()
        shared = sorted(p for p in changed if f"/{name}/" not in f"/{p}" and name.replace("-", "_") not in p and not p.endswith(f"/{name}.md"))
        print(f"pr-{name}: {len(changed)} files, shared files touched: {', '.join(shared) or 'none'}")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", f"pr-{skills[0]}")
    r = git(repo, "merge", "--no-ff", "--no-edit", f"pr-{skills[1]}", check=False)
    conflicts = git(repo, "diff", "--name-only", "--diff-filter=U").stdout.split()
    if r.returncode != 0:
        print("CONFLICT merging the second PR:" if conflicts else "merge failed:")
        for p in conflicts:
            print(f"  {p}")
        if not conflicts:
            print(r.stdout + r.stderr)
        return 1
    print("merge: both PRs merged with no conflict")
    if level == "none":
        return 0
    failed = 0
    for label, code, tail in gates(repo, level, current, skills):
        print(f"gate {label}: {'ok' if code == 0 else f'FAIL ({code})'}  {tail}")
        failed |= code != 0
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(REPO_ROOT), help="Repository to read the base from")
    ap.add_argument("--base", default=None, help="Base commit (default: tracked files as they are on disk)")
    ap.add_argument("--gates", choices=("none", "quick", "full"), default="quick", help="Gates on the merged tree (default: quick)")
    ap.add_argument("--keep", default=None, help="Keep the simulated repository in this new directory")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.keep:
        work = Path(args.keep).resolve()
        work.mkdir(parents=True, exist_ok=False)
        return simulate(root, args.base, args.gates, work)
    with tempfile.TemporaryDirectory(prefix="merge-sim-") as tmp:
        return simulate(root, args.base, args.gates, Path(tmp))


if __name__ == "__main__":
    raise SystemExit(main())
