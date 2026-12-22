"""Per-change layout: changelog.d/, third_party/, core/rules.d/, derived counts, and merge_sim."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import build as paw_build
    import changelog as paw_changelog
finally:
    sys.path.pop(0)

COPIED = ("adapters", "core", "skills", "hooks", "scripts", "templates", "packs.json", "LICENSE", "THIRD_PARTY.md", "CHANGELOG.md", "changelog.d", "third_party")


def _env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PAWSTACK_", "GIT_")) and k != "CI"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *args], cwd=str(cwd or ROOT), env=_env(),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def _symlink(test: unittest.TestCase, target: Path, link: Path) -> None:
    try:
        os.symlink(target, link, target_is_directory=target.is_dir())
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            test.skipTest("this Windows account may not create symlinks")
        raise


def _merge_sim():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import merge_sim
    finally:
        sys.path.pop(0)
    return merge_sim


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _build_call(test: unittest.TestCase, root: Path, call: str) -> subprocess.CompletedProcess[str]:
    """Run `build.<call>` on root in a child with a timeout, so a read that blocks fails the test instead of hanging it."""
    code = f"import sys; from pathlib import Path; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import build; build.{call}"
    try:
        return subprocess.run([sys.executable, "-B", "-c", code, str(root)], capture_output=True, text=True, env=_env(), timeout=30)
    except subprocess.TimeoutExpired:
        test.fail(f"build.{call} blocked")


class _TempRepo(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def copy_repo(self) -> Path:
        dest = self.tmp / "repo"
        for name in COPIED:
            src = ROOT / name
            if src.is_dir():
                shutil.copytree(src, dest / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            elif src.is_file():
                (dest / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest / name)
        return dest

    def add_skill(self, root: Path, name: str, pack: str, extra: str = "", manual: bool = False) -> None:
        _write(root / "skills" / name / "SKILL.md",
               f"---\nname: {name}\ndescription: Load to check a fixture. Test skill only.\n{extra}---\n# {name}\n\n1. Check.\n")
        packs_path = root / "packs.json"
        data = json.loads(packs_path.read_text(encoding="utf-8"))
        data["packs"][pack]["skills"].append(name)
        if manual and name not in data["manual_only"]:
            data["manual_only"].append(name)
        packs_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


class TestPackCountsAndListing(_TempRepo):
    def test_packs_json_lists_every_skill_once_and_matches_disk(self) -> None:
        data = paw_build.load_packs(ROOT)
        listed = [s for info in data["packs"].values() for s in info["skills"]]
        on_disk = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(sorted(listed), on_disk)
        self.assertEqual(len(listed), len(set(listed)))
        self.assertTrue(set(data["manual_only"]) <= set(on_disk))
        self.assertIn("ship-deploy", data["manual_only"])
        self.assertNotIn("paid-spend", data["manual_only"])

    def test_no_duplicate_helper_files_across_skills_and_shared_embedded_files_ships(self) -> None:
        import hashlib

        def duplicate_shipped_support_files(skills_root: Path) -> list[tuple[str, str]]:
            seen: dict[str, str] = {}
            found: list[tuple[str, str]] = []
            for skill_dir in sorted(p for p in skills_root.iterdir() if p.is_dir()):
                for p in sorted(skill_dir.rglob("*")):
                    if not p.is_file():
                        continue
                    skill_rel = p.relative_to(skill_dir)
                    if not paw_build.is_shipped_support_file(skill_rel) or skill_rel.as_posix() == "NOTICE.md":
                        continue
                    rel = p.relative_to(skills_root).as_posix()
                    digest = hashlib.sha256(p.read_bytes()).hexdigest()
                    if digest in seen:
                        found.append((seen[digest], rel))
                    else:
                        seen[digest] = rel
            return found

        canonical = ROOT / "scripts" / "embedded_files.py"
        self.assertTrue(canonical.is_file(), "canonical scripts/embedded_files.py must live at repo root")
        dups = duplicate_shipped_support_files(ROOT / "skills")
        self.assertEqual(dups, [], f"duplicate support files across skills: {dups}")

        # Local hidden metadata (.DS_Store) and non-shipped files are ignored; duplicate shipped helpers are caught.
        probe_skills = self.tmp / "probe_skills"
        for name in ("skill-a", "skill-b"):
            _write(probe_skills / name / ".DS_Store", "meta\n")
            _write(probe_skills / name / "notes.txt", "scratch\n")
        self.assertEqual(duplicate_shipped_support_files(probe_skills), [])
        for name in ("skill-a", "skill-b"):
            _write(probe_skills / name / "scripts" / "dup.py", "print(1)\n")
        self.assertEqual(duplicate_shipped_support_files(probe_skills), [("skill-a/scripts/dup.py", "skill-b/scripts/dup.py")])

        bundle = paw_build.build_host_bundle(ROOT, "claude-code", "all")
        expected_bytes = canonical.read_bytes().replace(b"\r\n", b"\n")
        embedded_skills = [
            d.name for d in sorted((ROOT / "skills").iterdir())
            if (d / "references").is_dir()
            and any(
                "<!-- embedded-file: " in md.read_text(encoding="utf-8")
                for md in (d / "references").rglob("*.md")
                if md.is_file() and paw_build.is_shipped_support_file(md.relative_to(d))
            )
        ]
        self.assertGreaterEqual(len(embedded_skills), 4)
        for skill in embedded_skills:
            self.assertFalse((ROOT / "skills" / skill / "scripts" / "embedded_files.py").exists(), skill)
            self.assertEqual(bundle.get(f"skills/{skill}/scripts/embedded_files.py"), expected_bytes, skill)

    def test_skills_have_no_stale_pack_frontmatter(self) -> None:
        for sf in sorted((ROOT / "skills").glob("*/SKILL.md")):
            fields, _, _ = paw_build.parse_frontmatter(sf.read_text(encoding="utf-8"), sf.parent.name)
            self.assertNotIn("pack", fields, f"{sf.relative_to(ROOT)}: pack belongs in packs.json only")
        root = self.copy_repo()
        self.add_skill(root, "fixture-stale-pack", "core", extra="pack: core\n")
        with self.assertRaisesRegex(ValueError, "pack.*packs\\.json"):
            paw_build.build_host_bundle(root, "claude-code", "core")

    def test_check_budgets_reports_codex_skill_listing_headroom(self) -> None:
        r = _run(ROOT / "scripts" / "check_budgets.py", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        report = json.loads(r.stdout)
        self.assertIn("codex_listing_tokens", report)
        self.assertIn("codex_listing_budget", report)
        self.assertIn("codex_listing_cap", report)
        self.assertLessEqual(report["codex_listing_tokens"], report["codex_listing_cap"])

    def test_profiles_expand_cleanly_and_keep_verticals_out_of_dev(self) -> None:
        data = paw_build.load_packs(ROOT)
        self.assertIn("profiles", data)
        self.assertIn("media-qa", data["packs"]["verify-and-qa"]["skills"])
        self.assertIn("bird-rig", data["packs"]["blender-rigs"]["skills"])
        self.assertNotIn("bird-rig", data["packs"]["game-3d"]["skills"])
        self.assertEqual(
            sorted(data["packs"]["pixel-art"]["skills"]),
            ["pixel-character-craft", "pixel-scene-craft", "pixel-water-and-25d-layers"],
        )

        dev_skills = set(paw_build.resolve_pack_skills(data, "dev", host="antigravity"))
        self.assertIn("pickup", dev_skills)
        self.assertIn("media-qa", dev_skills)
        self.assertIn("ui-gate", dev_skills)
        for excluded in ("bird-rig", "game-lookdev", "pixel-character-craft", "audio-rt-safety", "store-console-ops", "memory-migration"):
            self.assertNotIn(excluded, dev_skills, f"{excluded} must stay out of dev profile")

        audio_skills = set(paw_build.resolve_pack_skills(data, "audio", host="claude-code"))
        self.assertIn("audio-rt-safety", audio_skills)
        self.assertIn("media-qa", audio_skills)
        self.assertIn("paid-spend", audio_skills)
        self.assertIn("look-change", audio_skills)
        for excluded in ("bird-rig", "game-lookdev", "pixel-character-craft"):
            self.assertNotIn(excluded, audio_skills, f"{excluded} must not leak into audio profile")
        self.assertEqual(paw_build.pack_recommend_warnings(data, "audio", host="claude-code"), [])

        game_skills = set(paw_build.resolve_pack_skills(data, "game", host="claude-code"))
        for expected in ("game-lookdev", "pixel-character-craft", "media-qa", "paid-spend", "heavy-run"):
            self.assertIn(expected, game_skills, f"game profile must include {expected}")
        for excluded in ("bird-rig", "audio-rt-safety", "store-console-ops"):
            self.assertNotIn(excluded, game_skills, f"{excluded} must stay out of game profile")
        self.assertEqual(paw_build.pack_recommend_warnings(data, "game", host="claude-code"), [])
        for pack_name in ("pixel-art", "game-3d", "blender-rigs"):
            self.assertIn("ops-and-platform", data["packs"][pack_name].get("recommends", []), pack_name)
        pixel_warn = "\n".join(paw_build.pack_recommend_warnings(data, "pixel-art", host="claude-code"))
        self.assertIn("paid-spend", pixel_warn)

        compat_skills = set(paw_build.resolve_pack_skills(data, "game-and-media", host="claude-code"))
        self.assertIn("game-terms", compat_skills)
        self.assertIn("pixel-character-craft", compat_skills)
        self.assertIn("media-qa", compat_skills)
        self.assertNotIn("bird-rig", compat_skills)

        listed = _run(ROOT / "scripts" / "build.py", "--list-packs")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("## Profiles", listed.stdout)
        self.assertIn("| `dev` |", listed.stdout)

        # Invalid profile referencing unknown pack, empty/null profiles container, or non-string member fails cleanly.
        root = self.copy_repo()
        packs_path = root / "packs.json"
        base_raw = json.loads(packs_path.read_text(encoding="utf-8"))

        bad = json.loads(json.dumps(base_raw))
        bad["profiles"]["bad-prof"] = {"description": "bad", "packs": ["nonexistent"]}
        packs_path.write_text(json.dumps(bad, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nonexistent"):
            paw_build.load_packs(root)

        for malformed_profiles in ([], None):
            bad_container = json.loads(json.dumps(base_raw))
            bad_container["profiles"] = malformed_profiles
            packs_path.write_text(json.dumps(bad_container, indent=2) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "profiles"):
                paw_build.load_packs(root)
            cli = _run(ROOT / "scripts" / "build.py", "--root", str(root), "--host", "codex", "--pack", "core", "--out", str(root / "dist"))
            self.assertEqual(cli.returncode, 1)
            self.assertIn("ERROR:", cli.stderr)
            self.assertNotIn("Traceback", cli.stderr)

        bad_member = json.loads(json.dumps(base_raw))
        bad_member["profiles"]["nested-prof"] = {"description": "bad", "packs": [["core"]]}
        packs_path.write_text(json.dumps(bad_member, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "nested-prof"):
            paw_build.load_packs(root)
        cli = _run(ROOT / "scripts" / "build.py", "--root", str(root), "--host", "codex", "--pack", "core", "--out", str(root / "dist"))
        self.assertEqual(cli.returncode, 1)
        self.assertIn("ERROR:", cli.stderr)
        self.assertIn("nested-prof", cli.stderr)
        self.assertNotIn("Traceback", cli.stderr)
        for bad_name in ("", " dev", "dev ", "core,web-ui", "ext:pack"):
            bad = json.loads(json.dumps(base_raw))
            bad["profiles"][bad_name] = {"description": "bad name", "packs": ["core"]}
            packs_path.write_text(json.dumps(bad, indent=2) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid profile name"):
                paw_build.load_packs(root)
        bad = json.loads(json.dumps(base_raw))
        bad["profiles"]["core"] = {"description": "collide", "packs": ["core"]}
        packs_path.write_text(json.dumps(bad, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "collides"):
            paw_build.load_packs(root)

    def test_os_metadata_files_in_credit_and_rule_directories_are_ignored(self) -> None:
        for rel, call in (("third_party", lambda r: paw_build.build_host_bundle(r, "codex", "core")),
                          ("core/rules.d", paw_build.render_rules_table)):
            with self.subTest(rel):
                shutil.rmtree(self.tmp / "repo", ignore_errors=True)
                root = self.copy_repo()
                before = call(root)
                _write(root / rel / ".DS_Store", "metadata\n")
                self.assertEqual(call(root), before)
                (root / rel / ".DS_Store").unlink()
                _write(root / rel / "notes.txt", "stray\n")
                with self.assertRaisesRegex(ValueError, f"{re.escape(rel)}/notes.txt: name it <slug>.md"):
                    call(root)
                (root / rel / "notes.txt").unlink()
                if os.name != "nt" and hasattr(os, "symlink"):
                    tmp_copy = self.tmp / "link-target.md"
                    _write(tmp_copy, "# x\n")
                    _symlink(self, tmp_copy, root / rel / ".DS_Store")
                    with self.assertRaisesRegex(ValueError, f"{re.escape(rel)}/.DS_Store"):
                        call(root)

    def test_counts_follow_a_new_skill(self) -> None:
        root = self.copy_repo()
        before = paw_build.load_packs(root)
        core = len(before["packs"]["core"]["skills"])
        self.add_skill(root, "fixture-core-skill", "core")
        after = paw_build.load_packs(root)
        self.assertEqual(len(after["packs"]["core"]["skills"]), core + 1)
        for host in ("hermes", "claude-code"):
            self.assertEqual(len(paw_build.resolve_pack_skills(after, "all", host)), len(paw_build.resolve_pack_skills(before, "all", host)) + 1)
        r = _run(root / "scripts" / "check_budgets.py", "--root", str(root))
        self.assertIn(f"| Core ({core + 1}) Passive FM", r.stdout)
        listed = _run(root / "scripts" / "build.py", "--root", str(root), "--list-packs")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("- `fixture-core-skill`: Load to check a fixture.", listed.stdout)
        self.assertIn(f"| `core` | yes | all | {core + 1} |", listed.stdout)

    def test_list_packs_names_every_skill_and_each_host_total(self) -> None:
        r = _run(ROOT / "scripts" / "build.py", "--list-packs")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = paw_build.load_packs(ROOT)
        for info in data["packs"].values():
            for skill in info["skills"]:
                self.assertRegex(r.stdout, r"(?m)^- `" + re.escape(skill) + r"`")
        for host in paw_build.discover_harness_ids(ROOT):
            n = len(paw_build.resolve_pack_skills(data, "all", host))
            self.assertRegex(r.stdout, rf"{n} on [a-z, -]*\b{re.escape(host)}\b")

    def test_list_packs_marks_frontmatter_only_manual_skills(self) -> None:
        root = self.copy_repo()
        self.add_skill(root, "fixture-fm-manual", "core", extra="manual_only: true\n", manual=False)
        listed = _run(root / "scripts" / "build.py", "--root", str(root), "--list-packs")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("- `fixture-fm-manual` (manual-only): Load to check a fixture.", listed.stdout)


class TestChangelogEntries(_TempRepo):
    def fixture(self, name: str = "") -> Path:
        root = self.tmp / name if name else self.tmp
        _write(root / "CHANGELOG.md", f"# Changelog\n\n## Unreleased\n\n{paw_changelog.POINTER}\n\n## 2026-01-01 — older\n\n- old entry\n")
        return root

    def test_repo_entries_are_valid_and_unreleased_holds_only_the_pointer(self) -> None:
        self.assertEqual(paw_changelog.check(ROOT), [])

    def test_a_release_fold_of_the_repo_leaves_a_valid_changelog(self) -> None:
        root = self.tmp / "repo"
        root.mkdir()
        shutil.copy2(ROOT / "CHANGELOG.md", root / "CHANGELOG.md")
        if (ROOT / "changelog.d").is_dir():
            shutil.copytree(ROOT / "changelog.d", root / "changelog.d")
        _write(root / "changelog.d" / "fixture-entry.md", "- **fixture:** entry.\n")
        paw_changelog.fold(root, "2026-12-31 — fixture release")
        self.assertEqual(paw_changelog.entries(root), [])
        self.assertEqual(paw_changelog.check(root), [])

    def test_fold_refuses_a_symlinked_changelog_d_or_changelog(self) -> None:
        root = self.fixture()
        outside = self.tmp.parent / f"{self.tmp.name}-outside"
        outside.mkdir()
        self.addCleanup(shutil.rmtree, outside, True)
        victim = outside / "victim.md"
        _write(victim, "- outside the checkout\n")
        _symlink(self, outside, root / "changelog.d")
        self.assertTrue(any("changelog.d" in p and "symlink" in p for p in paw_changelog.check(root)))
        before = (root / "CHANGELOG.md").read_bytes()
        self.assertEqual(paw_changelog.entries(root), [])
        with self.assertRaisesRegex(ValueError, "symlink"):
            paw_changelog.fold(root, "2026-12-31 — test")
        self.assertTrue(victim.is_file())
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        (root / "changelog.d").unlink()
        _write(root / "changelog.d" / "entry.md", "- entry\n")
        real = outside / "CHANGELOG.md"
        (root / "CHANGELOG.md").rename(real)
        _symlink(self, real, root / "CHANGELOG.md")
        with self.assertRaisesRegex(ValueError, "CHANGELOG.md.*symlink"):
            paw_changelog.fold(root, "2026-12-31 — test")
        self.assertTrue((root / "changelog.d" / "entry.md").is_file())

    def test_check_refuses_a_line_in_changelog_and_malformed_entries(self) -> None:
        root = self.fixture()
        self.assertEqual(paw_changelog.check(root), [])
        text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        _write(root / "CHANGELOG.md", text.replace("## Unreleased\n\n", "## Unreleased\n\n- **x:** added the old way.\n"))
        self.assertTrue(any("only the pointer" in p for p in paw_changelog.check(root)))
        _write(root / "CHANGELOG.md", text)
        _write(root / "changelog.d" / "two-bullets.md", "- first\n- second\n")
        (root / "changelog.d" / "crlf.md").write_bytes(b"- entry\r\n")
        _write(root / "changelog.d" / "Bad_Name.md", "- entry\n")
        _write(root / "changelog.d" / "nested.md", "- entry\n  - detail\n")
        problems = "\n".join(paw_changelog.check(root))
        self.assertIn("two-bullets.md:2: one bullet per file", problems)
        self.assertIn("crlf.md: CR line endings", problems)
        self.assertIn("Bad_Name.md: name it", problems)
        self.assertNotIn("nested.md", problems)
        r = _run(ROOT / "scripts" / "changelog.py", "--root", str(root), "check")
        self.assertEqual(r.returncode, 1)

    def test_check_refuses_mistyped_names_and_a_file_in_place_of_changelog_d(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "entry.MD", "- **entry:** mistyped extension.\n")
        _write(root / "changelog.d" / "other.txt", "- **other:** wrong extension.\n")
        problems = "\n".join(paw_changelog.check(root))
        self.assertIn("changelog.d/entry.MD: name it <slug>.md", problems)
        self.assertIn("changelog.d/other.txt: name it <slug>.md", problems)
        with self.assertRaisesRegex(ValueError, "entry.MD"):
            paw_changelog.fold(root, "2026-12-31 — test")
        shutil.rmtree(root / "changelog.d")
        if os.name != "nt":
            _write(root / "changelog.d" / "entry\n.md", "- **entry:** newline in the name.\n")
            self.assertTrue(any("name it <slug>.md" in p for p in paw_changelog.check(root)))
            shutil.rmtree(root / "changelog.d")
        _write(root / "changelog.d", "- **entry:** saved as a file.\n")
        self.assertIn("changelog.d: is not a directory; entries go in changelog.d/<slug>.md", paw_changelog.check(root))

    def fragments(self, root: Path) -> dict[str, str]:
        return {p.name: p.read_text(encoding="utf-8") for p in sorted((root / "changelog.d").iterdir())}

    def test_fold_rejects_line_breaks_in_the_heading_and_changes_nothing(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)
        for heading in ("v2.1\r## Extra", "v2.1\n## Extra"):
            with self.assertRaisesRegex(ValueError, "heading"):
                paw_changelog.fold(root, heading)
            self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
            self.assertEqual(self.fragments(root), frags)

    def test_a_failed_fold_rolls_back_and_a_retry_folds_once(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)
        real_rename = os.rename
        calls = []

        def flaky_rename(src, dst):
            calls.append(src)
            if len(calls) == 2:
                raise PermissionError("read-only changelog.d")
            return real_rename(src, dst)

        with mock.patch.object(paw_changelog.os, "rename", side_effect=flaky_rename):
            with self.assertRaises(OSError):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), frags)
        with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")):
            with self.assertRaises(OSError):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), frags)
        paw_changelog.fold(root, "2026-12-31 — test")
        text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("## 2026-12-31 — test"), 1)
        self.assertEqual(text.count("- **alpha:** first."), 1)
        self.assertEqual(list((root / "changelog.d").iterdir()), [])
        with self.assertRaisesRegex(ValueError, "no entries"):
            paw_changelog.fold(root, "2026-12-31 — test")

    def test_entries_stay_lf_in_a_checkout_with_automatic_crlf(self) -> None:
        src = self.tmp / "src"
        _write(src / "CHANGELOG.md", f"# Changelog\n\n## Unreleased\n\n{paw_changelog.POINTER}\n")
        _write(src / "changelog.d" / "entry.md", "- **entry:** first line.\n  - detail\n")
        if (ROOT / ".gitattributes").is_file():
            shutil.copy2(ROOT / ".gitattributes", src / ".gitattributes")
        env = {**_env(), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
               "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "fixture"]):
            subprocess.run(["git", *args], cwd=src, env=env, check=True, capture_output=True)
        clone = self.tmp / "clone"
        subprocess.run(["git", "-c", "core.autocrlf=true", "clone", "-q", str(src), str(clone)], env=env, check=True, capture_output=True)
        self.assertIn(b"\r\n", (clone / "CHANGELOG.md").read_bytes())
        self.assertEqual(paw_changelog.check(clone), [])
        dry = paw_changelog.fold(clone, "2026-12-31 — test", dry_run=True)
        self.assertIn(f"## Unreleased\n\n{paw_changelog.POINTER}\n\n## 2026-12-31 — test\n\n- **entry:** first line.\n  - detail\n", dry)
        self.assertNotIn("\r", dry)
        paw_changelog.fold(clone, "2026-12-31 — test")
        self.assertEqual((clone / "CHANGELOG.md").read_bytes().decode("utf-8"), dry)
        self.assertEqual(paw_changelog.entries(clone), [])
        self.assertEqual(paw_changelog.check(clone), [])

    def test_check_flags_entries_left_in_staging_by_an_interrupted_fold(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "pending.md", "- **pending:** not folded yet.\n")
        _write(root / "changelog.d" / ".fold-4242" / "staged.md", "- **staged:** moved aside.\n")
        problems = "\n".join(paw_changelog.check(root))
        self.assertIn("changelog.d/.fold-4242", problems)
        self.assertIn("compare", problems)
        with self.assertRaisesRegex(ValueError, "fold-4242"):
            paw_changelog.fold(root, "2026-12-31 — test")

    def test_a_cleanup_failure_after_the_fold_is_reported_not_raised(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(paw_changelog.os, "rmdir", side_effect=PermissionError("locked")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = paw_changelog.main(["--root", str(root), "fold", "2026-12-31 — test"])
        self.assertEqual(code, 0)
        self.assertIn("## 2026-12-31 — test\n\n- **alpha:** first.", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertIn("folded 1 entries", out.getvalue())
        self.assertNotIn("deleted", out.getvalue())
        self.assertIn("folded", err.getvalue())
        self.assertIn(".fold-", err.getvalue())
        self.assertTrue(any(".fold-" in p for p in paw_changelog.check(root)))

    def test_an_interruption_while_staging_restores_every_entry(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)
        real_rename = os.rename
        calls = []

        def rename_then_interrupt(src, dst):
            calls.append(src)
            real_rename(src, dst)
            if len(calls) == 1:
                raise KeyboardInterrupt

        with mock.patch.object(paw_changelog.os, "rename", side_effect=rename_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), frags)
        self.assertEqual(paw_changelog.check(root), [])

    def test_an_entry_edited_while_folding_aborts_the_fold(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        before = (root / "CHANGELOG.md").read_bytes()
        real_rename = os.rename

        def rename_and_edit(src, dst):
            real_rename(src, dst)
            if Path(dst).parent.name.startswith(".fold-"):
                Path(dst).write_text("- **alpha:** edited meanwhile.\n", encoding="utf-8", newline="\n")

        with mock.patch.object(paw_changelog.os, "rename", side_effect=rename_and_edit):
            with self.assertRaisesRegex(ValueError, "alpha.md changed"):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), {"alpha.md": "- **alpha:** edited meanwhile.\n"})

    def test_rollback_keeps_an_entry_recreated_during_the_fold(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        before = (root / "CHANGELOG.md").read_bytes()
        real_rename = os.rename
        calls = []

        def rename_recreate_fail(src, dst):
            calls.append(src)
            if len(calls) == 2:
                raise PermissionError("read-only changelog.d")
            real_rename(src, dst)
            Path(src).write_text("- **alpha:** newer copy.\n", encoding="utf-8", newline="\n")

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "rename", side_effect=rename_recreate_fail), contextlib.redirect_stderr(err):
            with self.assertRaises(PermissionError):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual((root / "changelog.d" / "alpha.md").read_text(encoding="utf-8"), "- **alpha:** newer copy.\n")
        self.assertEqual((root / "changelog.d" / "beta.md").read_text(encoding="utf-8"), "- **beta:** second.\n")
        staged = list((root / "changelog.d").glob(".fold-*/alpha.md"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in staged], ["- **alpha:** first.\n"])
        self.assertIn("alpha.md", err.getvalue())
        self.assertTrue(any(".fold-" in p for p in paw_changelog.check(root)))

    def test_rollback_without_hard_links_never_replaces_a_recreated_entry(self) -> None:
        import builtins
        import contextlib
        import errno
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        before = (root / "CHANGELOG.md").read_bytes()
        alpha = root / "changelog.d" / "alpha.md"
        real_rename, real_open = os.rename, os.open
        calls = []

        def recreate() -> None:
            alpha.write_text("- **alpha:** newer copy.\n", encoding="utf-8", newline="\n")

        def rename(src, dst):
            calls.append(src)
            if len(calls) == 2:
                raise PermissionError("read-only changelog.d")
            if Path(dst) == alpha:
                recreate()
            return real_rename(src, dst)

        def open_(path, flags, *args, **kwargs):
            if Path(path) == alpha and flags & os.O_EXCL:
                recreate()
            return real_open(path, flags, *args, **kwargs)

        def xopen(file, mode="r", *args, **kwargs):
            if Path(file) == alpha and "x" in mode:
                recreate()
            return builtins.open(file, mode, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "rename", side_effect=rename), \
                mock.patch.object(paw_changelog.os, "open", side_effect=open_), \
                mock.patch.object(paw_changelog, "open", side_effect=xopen, create=True), \
                mock.patch.object(paw_changelog.os, "link", side_effect=OSError(errno.EPERM, "no hard links here")), \
                contextlib.redirect_stderr(err):
            with self.assertRaises(PermissionError):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** newer copy.\n")
        self.assertEqual((root / "changelog.d" / "beta.md").read_text(encoding="utf-8"), "- **beta:** second.\n")
        staged = list((root / "changelog.d").glob(".fold-*/alpha.md"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in staged], ["- **alpha:** first.\n"])
        self.assertIn("alpha.md", err.getvalue())

    def test_fold_publishes_only_the_snapshot_it_validated(self) -> None:
        real_check = paw_changelog.check

        def edit_entry(r: Path) -> None:
            (r / "changelog.d" / "alpha.md").write_bytes(b"- **alpha:** first.")

        def link_entry(r: Path) -> None:
            same = r / "same.md"
            _write(same, "- **alpha:** first.\n")
            (r / "changelog.d" / "alpha.md").unlink()
            _symlink(self, same, r / "changelog.d" / "alpha.md")

        def edit_unreleased(r: Path) -> None:
            text = (r / "CHANGELOG.md").read_text(encoding="utf-8")
            _write(r / "CHANGELOG.md", text.replace("## Unreleased\n\n", "## Unreleased\n\n- **x:** added the old way.\n"))

        def add_bad_name(r: Path) -> None:
            _write(r / "changelog.d" / "Bad_Name.md", "- **bad:** wrong name.\n")

        for name, mutate, error in (("edited", edit_entry, "alpha.md changed"), ("linked", link_entry, "alpha.md changed"),
                                    ("unreleased", edit_unreleased, "CHANGELOG.md changed"), ("named", add_bad_name, None)):
            with self.subTest(name):
                root = self.fixture(name)
                _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")

                def check_then_edit(r, *args, **kwargs):
                    problems = real_check(r, *args, **kwargs)
                    mutate(r)
                    return problems

                with mock.patch.object(paw_changelog, "check", side_effect=check_then_edit):
                    if error is None:
                        paw_changelog.fold(root, "2026-12-31 — test")
                    else:
                        with self.assertRaisesRegex(ValueError, error):
                            paw_changelog.fold(root, "2026-12-31 — test")
                text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
                if error is None:
                    self.assertIn("## 2026-12-31 — test\n\n- **alpha:** first.\n", text)
                    self.assertNotIn("wrong name", text)
                    self.assertEqual([p.name for p in paw_changelog.entries(root)], ["Bad_Name.md"])
                    self.assertTrue(any("Bad_Name.md: name it" in p for p in paw_changelog.check(root)))
                else:
                    self.assertNotIn("2026-12-31 — test", text)
                    self.assertTrue(os.path.lexists(root / "changelog.d" / "alpha.md"))
                    self.assertFalse(list((root / "changelog.d").glob(".fold-*")))
                if name == "linked":
                    self.assertTrue((root / "changelog.d" / "alpha.md").is_symlink())

    def test_a_changelog_saved_during_the_fold_aborts_it(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        real_chmod = os.chmod

        def chmod_and_save(path, mode):
            real_chmod(path, mode)
            with open(root / "CHANGELOG.md", "a", encoding="utf-8", newline="\n") as handle:
                handle.write("saved meanwhile\n")

        with mock.patch.object(paw_changelog.os, "chmod", side_effect=chmod_and_save):
            with self.assertRaisesRegex(ValueError, "CHANGELOG.md changed"):
                paw_changelog.fold(root, "2026-12-31 — test")
        text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(text.endswith("saved meanwhile\n"))
        self.assertNotIn("2026-12-31 — test", text)
        self.assertEqual(self.fragments(root), {"alpha.md": "- **alpha:** first.\n"})
        self.assertFalse([p for p in root.iterdir() if p.name.startswith(".CHANGELOG.md.")])

    def test_an_interruption_after_the_swap_leaves_staging_for_check_to_flag(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        real_replace = os.replace

        def replace_then_interrupt(src, dst):
            real_replace(src, dst)
            raise KeyboardInterrupt

        with mock.patch.object(paw_changelog.os, "replace", side_effect=replace_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_text(encoding="utf-8").count("- **alpha:** first."), 1)
        self.assertFalse((root / "changelog.d" / "alpha.md").exists())
        self.assertTrue(any(".fold-" in p for p in paw_changelog.check(root)))
        with self.assertRaisesRegex(ValueError, "fold-"):
            paw_changelog.fold(root, "2026-12-31 — test")

    def test_an_entry_saved_after_the_swap_stays_in_staging(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        real_replace = os.replace

        def replace_then_save(src, dst):
            real_replace(src, dst)
            for staged in (root / "changelog.d").glob(".fold-*/alpha.md"):
                staged.write_text("- **alpha:** saved by an editor.\n", encoding="utf-8", newline="\n")

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=replace_then_save), contextlib.redirect_stderr(err):
            paw_changelog.fold(root, "2026-12-31 — test")
        self.assertIn("## 2026-12-31 — test\n\n- **alpha:** first.\n- **beta:** second.\n", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
        staged = list((root / "changelog.d").glob(".fold-*/*"))
        self.assertEqual([(p.name, p.read_text(encoding="utf-8")) for p in staged], [("alpha.md", "- **alpha:** saved by an editor.\n")])
        self.assertIn("alpha.md", err.getvalue())
        self.assertTrue(any(".fold-" in p for p in paw_changelog.check(root)))

    def test_a_failed_temp_cleanup_still_restores_the_entries(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)
        real_unlink = os.unlink

        def unlink(path, *args, **kwargs):
            if Path(path).name.startswith(".CHANGELOG.md."):
                raise PermissionError("temp file locked")
            return real_unlink(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")), \
                mock.patch.object(paw_changelog.os, "unlink", side_effect=unlink), contextlib.redirect_stderr(err):
            with self.assertRaisesRegex(PermissionError, "read-only CHANGELOG.md"):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), frags)
        self.assertIn(".CHANGELOG.md.", err.getvalue())
        for left in root.glob(".CHANGELOG.md.*"):
            left.unlink()
        self.assertEqual(paw_changelog.check(root), [])

    def test_a_cleanup_error_after_the_swap_advises_comparing_not_deleting(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        real_replace, real_unlink = os.replace, os.unlink

        def replace_then_save(src, dst):
            real_replace(src, dst)
            for staged in (root / "changelog.d").glob(".fold-*/beta.md"):
                staged.write_text("- **beta:** saved by an editor.\n", encoding="utf-8", newline="\n")

        def unlink(path, *args, **kwargs):
            if Path(path).parent.name.startswith(".fold-") and Path(path).name == "alpha.md":
                raise PermissionError("alpha.md locked")
            return real_unlink(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=replace_then_save), \
                mock.patch.object(paw_changelog.os, "unlink", side_effect=unlink), contextlib.redirect_stderr(err):
            paw_changelog.fold(root, "2026-12-31 — test")
        self.assertNotIn("delete it by hand", err.getvalue())
        self.assertIn("compare", err.getvalue())
        staged = {p.name: p.read_text(encoding="utf-8") for p in (root / "changelog.d").glob(".fold-*/*")}
        self.assertEqual(staged["beta.md"], "- **beta:** saved by an editor.\n")
        self.assertTrue(any(".fold-" in p for p in paw_changelog.check(root)))

    def test_rollback_continues_when_a_staged_copy_cannot_be_removed(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)
        real_unlink = os.unlink

        def unlink(path, *args, **kwargs):
            if Path(path).parent.name.startswith(".fold-") and Path(path).name == "beta.md":
                raise PermissionError("staged beta.md locked")
            return real_unlink(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")), \
                mock.patch.object(paw_changelog.os, "unlink", side_effect=unlink), contextlib.redirect_stderr(err):
            with self.assertRaisesRegex(PermissionError, "read-only CHANGELOG.md"):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual({p.name: p.read_text(encoding="utf-8") for p in sorted((root / "changelog.d").glob("*.md"))}, frags)
        self.assertEqual([p.name for p in (root / "changelog.d").glob(".fold-*/*")], ["beta.md"])
        self.assertIn("beta.md", err.getvalue())
        self.assertIn("copy", err.getvalue())

    def test_a_vanished_temp_file_before_the_swap_rolls_back(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        before, frags = (root / "CHANGELOG.md").read_bytes(), self.fragments(root)

        def lose_temp_then_fail(src, dst):
            os.unlink(src)
            raise FileNotFoundError(src)

        with mock.patch.object(paw_changelog.os, "replace", side_effect=lose_temp_then_fail):
            with self.assertRaises(FileNotFoundError):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(self.fragments(root), frags)
        self.assertEqual(paw_changelog.check(root), [])

    def test_a_failed_write_back_keeps_a_file_that_replaced_it(self) -> None:
        import builtins
        import contextlib
        import errno
        import io

        root = self.fixture()
        alpha = root / "changelog.d" / "alpha.md"
        _write(alpha, "- **alpha:** first.\n")
        before = (root / "CHANGELOG.md").read_bytes()
        real_fdopen = os.fdopen

        class ReplacedWhileWriting:
            def __init__(self, handle):
                self.handle = handle

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.handle.close()
                return False

            def write(self, data):
                self.handle.close()
                alpha.unlink()
                alpha.write_text("- **alpha:** newer copy.\n", encoding="utf-8", newline="\n")
                raise OSError(errno.ENOSPC, "disk full")

        def fdopen(fd, mode="r", *args, **kwargs):
            handle = real_fdopen(fd, mode, *args, **kwargs)
            return ReplacedWhileWriting(handle) if mode == "wb" else handle

        def xopen(file, mode="r", *args, **kwargs):
            handle = builtins.open(file, mode, *args, **kwargs)
            return ReplacedWhileWriting(handle) if Path(file) == alpha and "x" in mode else handle

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")), \
                mock.patch.object(paw_changelog.os, "link", side_effect=OSError(errno.EPERM, "no hard links here")), \
                mock.patch.object(paw_changelog.os, "fdopen", side_effect=fdopen), \
                mock.patch.object(paw_changelog, "open", side_effect=xopen, create=True), contextlib.redirect_stderr(err):
            with self.assertRaisesRegex(PermissionError, "read-only CHANGELOG.md"):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** newer copy.\n")
        staged = list((root / "changelog.d").glob(".fold-*/alpha.md"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in staged], ["- **alpha:** first.\n"])
        self.assertIn("alpha.md", err.getvalue())

    def test_rollback_keeps_the_staged_entry_when_its_name_is_replaced_after_the_write_back(self) -> None:
        import builtins
        import contextlib
        import errno
        import io

        real_link = os.link

        def replace(alpha: Path) -> None:
            alpha.unlink()
            alpha.write_text("- **alpha:** newer copy.\n", encoding="utf-8", newline="\n")

        for name in ("link", "copy"):
            with self.subTest(name):
                root = self.fixture(name)
                alpha = root / "changelog.d" / "alpha.md"
                _write(alpha, "- **alpha:** first.\n")
                before = (root / "CHANGELOG.md").read_bytes()

                class ReplacedAfterWriting:
                    def __init__(self, handle):
                        self.handle = handle

                    def __enter__(self):
                        return self

                    def __exit__(self, *exc):
                        self.handle.close()
                        replace(alpha)
                        return False

                    def write(self, data):
                        return self.handle.write(data)

                def link(src, dst, *args, **kwargs):
                    if name == "copy":
                        raise OSError(errno.EPERM, "no hard links here")
                    real_link(src, dst, *args, **kwargs)
                    if Path(dst) == alpha:
                        replace(alpha)

                def xopen(file, mode="r", *args, **kwargs):
                    handle = builtins.open(file, mode, *args, **kwargs)
                    return ReplacedAfterWriting(handle) if Path(file) == alpha and "x" in mode else handle

                err = io.StringIO()
                with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")), \
                        mock.patch.object(paw_changelog.os, "link", side_effect=link), \
                        mock.patch.object(paw_changelog, "open", side_effect=xopen, create=True), contextlib.redirect_stderr(err):
                    with self.assertRaisesRegex(PermissionError, "read-only CHANGELOG.md"):
                        paw_changelog.fold(root, "2026-12-31 — test")
                self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
                self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** newer copy.\n")
                staged = list((root / "changelog.d").glob(".fold-*/alpha.md"))
                self.assertEqual([p.read_text(encoding="utf-8") for p in staged], ["- **alpha:** first.\n"])
                self.assertIn("alpha.md", err.getvalue())

    def test_a_read_error_while_verifying_one_entry_still_restores_the_others(self) -> None:
        import contextlib
        import errno
        import io

        root = self.fixture()
        alpha, beta = root / "changelog.d" / "alpha.md", root / "changelog.d" / "beta.md"
        _write(alpha, "- **alpha:** first.\n")
        _write(beta, "- **beta:** second.\n")
        before = (root / "CHANGELOG.md").read_bytes()
        real_read = paw_changelog.read_regular

        def read(path, *args, **kwargs):
            if Path(path) == beta and list((root / "changelog.d").glob(".fold-*/beta.md")):
                raise OSError(errno.EIO, "read error")
            return real_read(path, *args, **kwargs)

        err = io.StringIO()
        with mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")), \
                mock.patch.object(paw_changelog, "read_regular", side_effect=read), contextlib.redirect_stderr(err):
            with self.assertRaisesRegex(PermissionError, "read-only CHANGELOG.md"):
                paw_changelog.fold(root, "2026-12-31 — test")
        self.assertEqual((root / "CHANGELOG.md").read_bytes(), before)
        self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** first.\n")
        self.assertEqual(beta.read_text(encoding="utf-8"), "- **beta:** second.\n")
        self.assertEqual([p.name for p in (root / "changelog.d").glob(".fold-*/*")], ["beta.md"])
        self.assertIn("beta.md", err.getvalue())

    def test_every_fold_verification_read_detects_a_save_by_rename(self) -> None:
        import builtins
        import contextlib
        import io

        real_replace = os.replace
        newer_entry = "- **alpha:** newer copy.\n"

        def staged(root: Path) -> list[Path]:
            return list((root / "changelog.d").glob(".fold-*/alpha.md"))

        def published(root: Path) -> bool:
            return "2026-12-31 — test" in (root / "CHANGELOG.md").read_text(encoding="utf-8")

        def temp(root: Path) -> bool:
            return bool(list(root.glob(".CHANGELOG.md.*")))

        cases = {
            "staging": (lambda r: staged(r)[0] if staged(r) and not temp(r) else None, newer_entry),
            "changelog": (lambda r: r / "CHANGELOG.md" if temp(r) else None, None),
            "rollback": (lambda r: r / "changelog.d" / "alpha.md" if staged(r) and (r / "changelog.d" / "alpha.md").exists() else None, newer_entry),
            "cleanup": (lambda r: staged(r)[0] if staged(r) and published(r) else None, newer_entry),
            "rollback-source": (lambda r: staged(r)[0] if staged(r) and (r / "changelog.d" / "alpha.md").exists() else None, newer_entry),
        }
        for name, (target, content) in cases.items():
            with self.subTest(name):
                root = self.fixture(name)
                alpha = root / "changelog.d" / "alpha.md"
                _write(alpha, "- **alpha:** first.\n")
                before = (root / "CHANGELOG.md").read_text(encoding="utf-8")
                saved = before + "saved meanwhile\n" if content is None else content
                fired = []

                class SavedDuringRead:
                    def __init__(self, handle, path):
                        self.handle, self.path = handle, path

                    def __enter__(self):
                        return self

                    def __exit__(self, *exc):
                        self.handle.close()
                        return False

                    def __getattr__(self, attr):
                        return getattr(self.handle, attr)

                    def read(self, *args):
                        data = self.handle.read(*args)
                        self.handle.close()
                        newer = root / ".editor-save"
                        newer.write_text(saved, encoding="utf-8", newline="\n")
                        real_replace(newer, self.path)
                        return data

                def xopen(file, mode="r", *args, **kwargs):
                    handle = builtins.open(file, mode, *args, **kwargs)
                    if mode == "rb" and not fired and target(root) is not None and Path(file) == target(root):
                        fired.append(file)
                        return SavedDuringRead(handle, Path(file))
                    return handle

                err = io.StringIO()
                replace = mock.patch.object(paw_changelog.os, "replace", side_effect=PermissionError("read-only CHANGELOG.md")) \
                    if name.startswith("rollback") else contextlib.nullcontext()
                with replace, mock.patch.object(paw_changelog, "open", side_effect=xopen, create=True), contextlib.redirect_stderr(err):
                    if name == "cleanup":
                        paw_changelog.fold(root, "2026-12-31 — test")
                    else:
                        with self.assertRaisesRegex((ValueError, PermissionError), "changed|read-only"):
                            paw_changelog.fold(root, "2026-12-31 — test")
                self.assertTrue(fired)
                if name == "cleanup":
                    self.assertIn("## 2026-12-31 — test\n\n- **alpha:** first.\n", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
                    self.assertEqual([p.read_text(encoding="utf-8") for p in staged(root)], [newer_entry])
                    self.assertIn("alpha.md", err.getvalue())
                    continue
                text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
                self.assertNotIn("2026-12-31 — test", text)
                if name == "changelog":
                    self.assertEqual(text, saved)
                    self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** first.\n")
                    self.assertFalse(staged(root))
                elif name == "staging":
                    self.assertEqual(alpha.read_text(encoding="utf-8"), newer_entry)
                    self.assertFalse(staged(root))
                elif name == "rollback-source":
                    self.assertEqual(alpha.read_text(encoding="utf-8"), "- **alpha:** first.\n")
                    self.assertEqual([p.read_text(encoding="utf-8") for p in staged(root)], [newer_entry])
                    self.assertIn("alpha.md", err.getvalue())
                else:
                    self.assertEqual(alpha.read_text(encoding="utf-8"), newer_entry)
                    self.assertEqual([p.read_text(encoding="utf-8") for p in staged(root)], ["- **alpha:** first.\n"])
                    self.assertIn("alpha.md", err.getvalue())

    def test_fold_reports_the_count_it_folded(self) -> None:
        import contextlib
        import io

        root = self.fixture()
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n")
        real_entries = paw_changelog.entries
        calls = []

        def entries_then_add(r):
            found = real_entries(r)
            calls.append(len(found))
            if len(calls) == 1:
                _write(r / "changelog.d" / "late.md", "- **late:** added during the fold.\n")
            return found

        out = io.StringIO()
        with mock.patch.object(paw_changelog, "entries", side_effect=entries_then_add), contextlib.redirect_stdout(out):
            self.assertEqual(paw_changelog.main(["--root", str(root), "fold", "2026-12-31 — test"]), 0)
        text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        section = text.split("## 2026-12-31 — test\n\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"folded {section.count('- **')} entries", out.getvalue())
        self.assertEqual(section.count("- **"), 1)
        self.assertTrue((root / "changelog.d" / "late.md").is_file())

    def test_check_rejects_a_special_file_without_blocking(self) -> None:
        if not hasattr(os, "mkfifo"):
            self.skipTest("no named pipes on this platform")
        root = self.fixture()
        (root / "changelog.d").mkdir()
        os.mkfifo(root / "changelog.d" / "pipe.md")
        try:
            r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "changelog.py"), "--root", str(root), "check"],
                               capture_output=True, text=True, env=_env(), timeout=20)
        except subprocess.TimeoutExpired:
            self.fail("check blocked reading a named pipe")
        self.assertEqual(r.returncode, 1)
        self.assertIn("changelog.d/pipe.md: not a regular file", r.stderr)

    def test_fold_moves_entries_under_the_heading_and_deletes_them(self) -> None:
        root = self.fixture()
        _write(root / "changelog.d" / "beta.md", "- **beta:** second.\n")
        _write(root / "changelog.d" / "alpha.md", "- **alpha:** first.\n  - detail\n")
        dry = paw_changelog.fold(root, "2026-12-31 — test", dry_run=True)
        self.assertTrue((root / "changelog.d" / "alpha.md").exists())
        r = _run(ROOT / "scripts" / "changelog.py", "--root", str(root), "fold", "2026-12-31 — test")
        self.assertEqual(r.returncode, 0, r.stderr)
        text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(text, dry)
        self.assertIn(f"## Unreleased\n\n{paw_changelog.POINTER}\n\n## 2026-12-31 — test\n\n- **alpha:** first.\n  - detail\n- **beta:** second.\n\n## 2026-01-01 — older\n", text)
        self.assertEqual(paw_changelog.entries(root), [])
        self.assertEqual(paw_changelog.check(root), [])
        again = _run(ROOT / "scripts" / "changelog.py", "--root", str(root), "fold", "next")
        self.assertEqual(again.returncode, 1)
        self.assertIn("no entries", again.stderr)


class TestThirdPartyCredits(_TempRepo):
    def test_third_party_md_keeps_sections_1_to_9_and_no_new_ones(self) -> None:
        text = (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8")
        headings = re.findall(r"(?m)^## (.*)$", text)
        self.assertEqual([h.split(".", 1)[0] for h in headings], [str(n) for n in range(1, 10)])
        self.assertIn("third_party/<slug>.md", text.split("\n## ", 1)[0])

    def test_each_credit_file_is_one_source_with_a_licence_heading(self) -> None:
        for label, raw in paw_build.per_change_files(ROOT, "third_party"):
            self.assertEqual(label, f"third_party/{Path(label).name}")
            self.assertRegex(raw.decode("utf-8").split("\n", 1)[0].removesuffix("\r"), r"^# .+ \(.+\)$", label)
        root = self.copy_repo()
        _write(root / "third_party" / ".DS_Store", "metadata\n")
        self.assertEqual(paw_build.build_host_bundle(root, "codex", "core")["THIRD_PARTY.md"],
                         paw_build.build_host_bundle(ROOT, "codex", "core")["THIRD_PARTY.md"])

    def test_credit_files_ship_beside_the_notices_and_install(self) -> None:
        root = self.copy_repo()
        before = {h: paw_build.build_host_bundle(root, h, "core") for h in paw_build.discover_harness_ids(root)}
        credit = b"# Fixture source (MIT)\n\nCopyright (c) 2026 Example Fixture\n"
        _write(root / "third_party" / "fixture-source.md", credit.decode("utf-8"))
        for host, old in before.items():
            new = paw_build.build_host_bundle(root, host, "core")
            if "THIRD_PARTY.md" in old:
                self.assertEqual(new["third_party/fixture-source.md"], credit, host)
                self.assertEqual(new["THIRD_PARTY.md"], old["THIRD_PARTY.md"], host)
                self.assertEqual(new["LICENSE"], old["LICENSE"], host)
            else:
                self.assertNotIn("third_party/fixture-source.md", new, host)
        self.assertIn("THIRD_PARTY.md", before["codex"])
        target = self.tmp / "codex-install"
        r = _run(root / "scripts" / "install.py", "--root", str(root), "--host", "codex", "--pack", "core", "--target-dir", str(target))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((target / "third_party" / "fixture-source.md").read_bytes(), credit)
        self.assertTrue((target / "THIRD_PARTY.md").is_file())


    def test_credits_refuse_a_linked_directory_a_special_file_or_a_bad_name(self) -> None:
        root = self.copy_repo()
        outside = self.tmp / "outside"
        _write(outside / "unrelated.md", "# Unrelated (MIT)\n")
        shutil.rmtree(root / "third_party", ignore_errors=True)
        _symlink(self, outside, root / "third_party")
        with self.assertRaisesRegex(ValueError, "third_party"):
            paw_build.build_host_bundle(root, "codex", "core")
        (root / "third_party").unlink()
        (root / "third_party" / "folder.md").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "third_party/folder.md"):
            paw_build.build_host_bundle(root, "codex", "core")
        (root / "third_party" / "folder.md").rmdir()
        _write(root / "third_party" / "Bad_Name.md", "# Bad (MIT)\n")
        with self.assertRaisesRegex(ValueError, "third_party/Bad_Name.md"):
            paw_build.build_host_bundle(root, "codex", "core")
        (root / "third_party" / "Bad_Name.md").unlink()
        if hasattr(os, "mkfifo"):
            os.mkfifo(root / "third_party" / "pipe.md")
            r = _build_call(self, root, "build_host_bundle(Path(sys.argv[1]), 'codex', 'core')")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("third_party/pipe.md", r.stderr)


    def test_credits_refuse_a_mistyped_extension_instead_of_dropping_it(self) -> None:
        root = self.copy_repo()
        for name in ("fixture-source.MD", "fixture-source.md.txt", "fixture-source.markdown"):
            with self.subTest(name):
                _write(root / "third_party" / name, "# Fixture source (MIT)\n")
                with self.assertRaisesRegex(ValueError, f"third_party/{re.escape(name)}"):
                    paw_build.build_host_bundle(root, "codex", "core")
                (root / "third_party" / name).unlink()


    def test_per_change_dirs_refuse_a_file_in_their_place_and_a_newline_before_the_extension(self) -> None:
        for rel, call in (("third_party", lambda r: paw_build.build_host_bundle(r, "codex", "core")),
                          ("core/rules.d", paw_build.render_rules_table)):
            with self.subTest(rel):
                shutil.rmtree(self.tmp / "repo", ignore_errors=True)
                root = self.copy_repo()
                shutil.rmtree(root / rel, ignore_errors=True)
                _write(root / rel, "saved as a file\n")
                with self.assertRaisesRegex(ValueError, f"{re.escape(rel)}: is not a directory"):
                    call(root)
                (root / rel).unlink()
                if os.name != "nt":
                    _write(root / rel / "fixture\n.md", "# Fixture (MIT)\n")
                    with self.assertRaisesRegex(ValueError, "name it <slug>.md"):
                        call(root)

    def test_codex_reinstall_without_third_party_fails_and_leaves_target_unchanged(self) -> None:
        root = self.copy_repo()
        target = self.tmp / "codex-install"
        cmd = ["--root", str(root), "--host", "codex", "--pack", "core", "--target-dir", str(target)]
        first = _run(root / "scripts" / "install.py", *cmd)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        before = {p.relative_to(target).as_posix(): p.read_bytes() for p in sorted(target.rglob("*")) if p.is_file()}
        self.assertTrue(any(k.startswith("third_party/") for k in before))
        shutil.rmtree(root / "third_party")
        second = _run(root / "scripts" / "install.py", *cmd)
        self.assertNotEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertIn("third_party", second.stderr + second.stdout)
        after = {p.relative_to(target).as_posix(): p.read_bytes() for p in sorted(target.rglob("*")) if p.is_file()}
        self.assertEqual(after, before)
        (root / "third_party").mkdir()
        _write(root / "third_party" / ".DS_Store", "metadata\n")
        with self.assertRaisesRegex(ValueError, "third_party"):
            paw_build.build_host_bundle(root, "codex", "core")


class TestRulesRows(_TempRepo):
    ROW = "| `E-fixture-rule` | Fixture rule | [`skills/pickup/SKILL.md`](../skills/pickup/SKILL.md) | skill | `core` | in-repo | none |"

    def test_rules_d_rows_reach_every_bundle_after_the_numbered_rows(self) -> None:
        root = self.copy_repo()
        _write(root / "core" / "rules.d" / "fixture-rule.md", self.ROW + "\n")
        for host in paw_build.discover_harness_ids(root):
            table = paw_build.build_host_bundle(root, host, "core")["rules-table.md"].decode("utf-8").split("\n")
            at = table.index(self.ROW)
            numbered = [i for i, line in enumerate(table) if re.match(r"^\| `E\d+` \|", line)]
            d2 = next(i for i, line in enumerate(table) if line.startswith("| `D2` |"))
            self.assertLess(numbered[-1], at, host)
            self.assertLess(at, d2, host)
            self.assertTrue(all(line.startswith("| `E-") for line in table[numbered[-1] + 1:d2]), host)

    def test_rules_d_refuses_a_wrong_id_or_cell_count(self) -> None:
        root = self.copy_repo()
        path = root / "core" / "rules.d" / "fixture-rule.md"
        _write(path, self.ROW.replace("E-fixture-rule", "E31") + "\n")
        with self.assertRaisesRegex(ValueError, "E-fixture-rule"):
            paw_build.render_rules_table(root)
        _write(path, self.ROW.replace(" none |", " none | extra |") + "\n")
        with self.assertRaisesRegex(ValueError, "cells"):
            paw_build.render_rules_table(root)
        _write(path, self.ROW + "\n" + self.ROW + "\n")
        with self.assertRaisesRegex(ValueError, "one table row"):
            paw_build.render_rules_table(root)

    def test_rules_d_refuses_a_linked_directory_or_a_special_file(self) -> None:
        root = self.copy_repo()
        outside = self.tmp / "outside"
        _write(outside / "fixture-rule.md", self.ROW + "\n")
        shutil.rmtree(root / "core" / "rules.d", ignore_errors=True)
        _symlink(self, outside, root / "core" / "rules.d")
        with self.assertRaisesRegex(ValueError, "core/rules.d"):
            paw_build.render_rules_table(root)
        (root / "core" / "rules.d").unlink()
        (root / "core" / "rules.d" / "folder.md").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "core/rules.d/folder.md"):
            paw_build.render_rules_table(root)
        (root / "core" / "rules.d" / "folder.md").rmdir()
        if hasattr(os, "mkfifo"):
            os.mkfifo(root / "core" / "rules.d" / "pipe.md")
            r = _build_call(self, root, "render_rules_table(Path(sys.argv[1]))")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("core/rules.d/pipe.md", r.stderr)

    def test_rules_d_refuses_a_mistyped_extension_and_counts_only_unescaped_pipes(self) -> None:
        root = self.copy_repo()
        _write(root / "core" / "rules.d" / "fixture-rule.markdown", self.ROW + "\n")
        with self.assertRaisesRegex(ValueError, "core/rules.d/fixture-rule.markdown"):
            paw_build.render_rules_table(root)
        (root / "core" / "rules.d" / "fixture-rule.markdown").unlink()
        path = root / "core" / "rules.d" / "fixture-rule.md"
        escaped = self.ROW.replace("| Fixture rule |", "| Fixture rule for `a \\| b` |")
        _write(path, escaped + "\n")
        self.assertIn(escaped, paw_build.render_rules_table(root).split("\n"))
        masked = escaped.replace(" | `core` |", " \\| `core` |")
        _write(path, masked + "\n")
        with self.assertRaisesRegex(ValueError, "row has 6 cells; the table has 7"):
            paw_build.render_rules_table(root)
        _write(path, self.ROW[:-1] + "\\|\n")
        with self.assertRaisesRegex(ValueError, "fixture-rule"):
            paw_build.render_rules_table(root)

    def test_without_rules_d_the_table_is_the_committed_file(self) -> None:
        root = self.copy_repo()
        shutil.rmtree(root / "core" / "rules.d", ignore_errors=True)
        self.assertEqual(paw_build.render_rules_table(root), (root / "core" / "rules-table.md").read_text(encoding="utf-8").strip())

    def test_rules_d_fragments_without_base_table_fail(self) -> None:
        root = self.copy_repo()
        (root / "core" / "rules-table.md").unlink()
        shutil.rmtree(root / "core" / "rules.d", ignore_errors=True)
        self.assertIsNone(paw_build.render_rules_table(root))
        _write(root / "core" / "rules.d" / "fixture-rule.md", self.ROW + "\n")
        with self.assertRaisesRegex(ValueError, "core/rules-table.md"):
            paw_build.render_rules_table(root)


class TestSharedDocs(unittest.TestCase):
    def test_every_test_module_is_discoverable_and_the_docs_say_so(self) -> None:
        import unittest.loader

        for path in sorted((ROOT / "hooks" / "tests").glob("test*.py")):
            self.assertTrue(unittest.loader.VALID_MODULE_NAME.match(path.name), f"unittest discover silently skips {path.name}")
        for name in ("README.md", "AGENTS.md", "CONTRIBUTING.md"):
            self.assertIn("test_skill_<name_with_underscores>.py", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_readme_keeps_no_skill_counts(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b\d+ (?:skills|playbooks)\b", readme), "README derives counts from build.py --list-packs")
        self.assertIn("build.py --list-packs", readme)

    def test_documented_devin_build_rebuilds_every_pack(self) -> None:
        for name in ("README.md", "CONTRIBUTING.md", "AGENTS.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"build\.py --host devin(?! --pack all)", name)
            self.assertIn("build.py --host all --pack all --write-repo-files", text, name)

    def test_readme_credits_every_third_party_origin(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import upstream_refs
        finally:
            sys.path.pop(0)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        heading = "## Origins and attribution\n"
        self.assertIn(heading, readme)
        tail = readme.split(heading, 1)[1]
        next_h2 = re.search(r"(?m)^## ", tail)
        origins_section = tail[: next_h2.start()] if next_h2 else tail

        link_targets = set(re.findall(r"\]\(([^)#]+)\)", origins_section))
        broken_links = [
            target
            for target in sorted(link_targets)
            if not target.startswith(("http://", "https://")) and not (ROOT / target).exists()
        ]
        self.assertEqual(broken_links, [], f"broken local links in README Origins section: {broken_links}")

        repo_re = re.compile(r"github\.com/[\w.-]+/[\w.-]+")
        expected_origins: dict[str, set[str]] = {}

        def record(origin: str, source: str) -> None:
            expected_origins.setdefault(origin.rstrip(".,;:)"), set()).add(source)

        tool_licences = "skills/audio-licence-guard/references/tool-licences.md"
        for src in ("THIRD_PARTY.md", tool_licences):
            for match in repo_re.findall((ROOT / src).read_text(encoding="utf-8")):
                record(match, src)
        record("gamedev-atlas.pages.dev", "THIRD_PARTY.md")
        record("github.com/anomalyco/tear", "skills/tear-model-test/SKILL.md")

        credits = paw_build.per_change_files(ROOT, "third_party")
        self.assertTrue(credits)
        expected_links = ["THIRD_PARTY.md", tool_licences]
        for rel, raw in credits:
            expected_links.append(rel)
            for match in repo_re.findall(raw.decode("utf-8")):
                record(match, rel)

        for family, pin in upstream_refs.PINS.items():
            record(pin["url"].removeprefix("https://"), f"scripts/upstream_refs.py ({family})")

        missing_links = [rel for rel in expected_links if rel not in link_targets]
        missing_origins = [
            f"{origin} (from {', '.join(sorted(sources))})"
            for origin, sources in sorted(expected_origins.items(), key=lambda kv: kv[0].lower())
            if not re.search(r"(?<![\w.-])" + re.escape(origin) + r"(?![\w.-])", origins_section)
        ]
        self.assertEqual(missing_links, [], "README.md Origins section is missing notice links:\n" + "\n".join(missing_links))
        self.assertEqual(missing_origins, [], "README.md Origins section is missing origins:\n" + "\n".join(missing_origins))


class TestTwoSkillPullRequestsMerge(_TempRepo):
    def git_fixture(self) -> Path:
        repo = self.tmp / "src"
        _write(repo / "tracked.md", "tracked\n")
        _write(repo / "tool" / "run.py", "print('run')\n")
        (repo / "tool" / "run.py").chmod(0o755)
        merge_sim = _merge_sim()
        merge_sim.git(repo, "init", "-q")
        merge_sim.git(repo, "add", "tracked.md", "tool/run.py")
        merge_sim.git(repo, "commit", "-q", "-m", "fixture")
        _write(repo / "changelog.d" / "untracked-draft.md", "not a bullet\n")
        return repo

    def test_snapshot_takes_tracked_files_only(self) -> None:
        merge_sim = _merge_sim()
        dest = self.tmp / "snap"
        dest.mkdir()
        merge_sim.materialize(self.git_fixture(), None, dest)
        self.assertEqual(sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()), ["tool/run.py", "tracked.md"])

    def test_snapshot_without_git_metadata_copies_the_source_tree(self) -> None:
        merge_sim = _merge_sim()
        src = self.tmp / "plain"
        _write(src / "core" / "a.md", "a\n")
        _write(src / "dist" / "built.md", "built\n")
        _write(src / "scripts" / "__pycache__" / "x.pyc", "x")
        dest = self.tmp / "snap"
        dest.mkdir()
        merge_sim.materialize(src, None, dest)
        self.assertEqual(sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()), ["core/a.md"])

    def test_snapshot_ignores_an_inherited_git_index(self) -> None:
        scratch = self.tmp / "scratch"
        _write(scratch / "other.md", "other\n")
        env = {**_env(), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        for args in (["init", "-q"], ["add", "other.md"]):
            subprocess.run(["git", *args], cwd=scratch, env=env, check=True, capture_output=True)
        external = self.tmp / "external-index"
        shutil.copy2(scratch / ".git" / "index", external)
        before = external.read_bytes()
        dest = self.tmp / "snap"
        dest.mkdir()
        with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": str(external)}):
            repo = self.git_fixture()
            _merge_sim().materialize(repo, None, dest)
        self.assertEqual(external.read_bytes(), before)
        self.assertEqual(sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()), ["tool/run.py", "tracked.md"])

    def test_snapshot_fails_on_unreadable_git_metadata_instead_of_copying_everything(self) -> None:
        src = self.tmp / "broken"
        _write(src / "core" / "a.md", "a\n")
        _write(src / ".git", "gitdir: does-not-exist\n")
        dest = self.tmp / "snap"
        dest.mkdir()
        with self.assertRaises(subprocess.CalledProcessError):
            _merge_sim().materialize(src, None, dest)
        self.assertEqual(list(dest.iterdir()), [])

    def test_commit_snapshot_extracts_safely_without_tar_filters(self) -> None:
        merge_sim = _merge_sim()
        dest = self.tmp / "snap"
        dest.mkdir()
        with mock.patch.object(merge_sim, "HAS_DATA_FILTER", False):
            merge_sim.materialize(self.git_fixture(), "HEAD", dest)
        self.assertEqual(sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()), ["tool/run.py", "tracked.md"])
        self.assertEqual((dest / "tracked.md").read_text(encoding="utf-8"), "tracked\n")
        if os.name == "posix":
            self.assertEqual((dest / "tool" / "run.py").stat().st_mode & 0o777, 0o755)
            self.assertEqual((dest / "tracked.md").stat().st_mode & 0o777, 0o644)
        import io
        import tarfile
        for name, kind in (("../evil.md", tarfile.REGTYPE), ("/abs.md", tarfile.REGTYPE), ("link.md", tarfile.SYMTYPE)):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as tar:
                info = tarfile.TarInfo(name)
                info.type = kind
                info.linkname = "/etc/passwd" if kind == tarfile.SYMTYPE else ""
                tar.addfile(info, io.BytesIO(b""))
            buf.seek(0)
            with tarfile.open(fileobj=buf) as tar, self.assertRaises(ValueError, msg=name):
                merge_sim.safe_extract(tar, self.tmp / "evil")
        self.assertFalse((self.tmp / "evil.md").exists())

    def test_snapshot_refuses_a_tracked_path_behind_a_linked_directory(self) -> None:
        repo = self.git_fixture()
        outside = self.tmp / "outside"
        _write(outside / "run.py", "print('outside')\n")
        shutil.rmtree(repo / "tool")
        _symlink(self, outside, repo / "tool")
        dest = self.tmp / "snap"
        dest.mkdir()
        with self.assertRaisesRegex(ValueError, "tool/run.py"):
            _merge_sim().materialize(repo, None, dest)
        self.assertFalse((dest / "tool" / "run.py").exists())

    def test_snapshot_refuses_a_tracked_symlink(self) -> None:
        repo = self.git_fixture()
        (repo / "third_party").mkdir()
        _symlink(self, Path("../tracked.md"), repo / "third_party" / "example.md")
        merge_sim = _merge_sim()
        merge_sim.git(repo, "add", "third_party/example.md")
        merge_sim.git(repo, "commit", "-q", "-m", "tracked symlink")
        dest = self.tmp / "snap"
        dest.mkdir()
        with self.assertRaisesRegex(ValueError, "third_party/example.md"):
            merge_sim.materialize(repo, None, dest)
        self.assertFalse((dest / "third_party" / "example.md").exists())
        dest_head = self.tmp / "snap-head"
        dest_head.mkdir()
        with self.assertRaisesRegex(ValueError, "third_party/example.md"):
            merge_sim.materialize(repo, "HEAD", dest_head)
        self.assertFalse((dest_head / "third_party" / "example.md").exists())

    def test_crlf_packs_json_merges_without_conflict(self) -> None:
        root = self.copy_repo()
        shutil.copy2(ROOT / ".gitignore", root / ".gitignore")
        packs = root / "packs.json"
        packs.write_bytes(packs.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        r = _run(ROOT / "scripts" / "merge_sim.py", "--root", str(root), "--gates", "none")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("merge: both PRs merged with no conflict", r.stdout)

    def test_relative_keep_directory_works(self) -> None:
        r = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "merge_sim.py"), "--root", str(ROOT), "--gates", "none", "--keep", "kept"],
                           cwd=str(self.tmp), env=_env(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.tmp / "kept" / "repo" / ".git").is_dir())

    def test_two_prs_adding_skills_merge_without_conflict_and_pass_the_gates(self) -> None:
        r = _run(ROOT / "scripts" / "merge_sim.py", "--gates", "quick")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("layout: per-change files", r.stdout)
        self.assertIn("merge: both PRs merged with no conflict", r.stdout)
        self.assertEqual(r.stdout.count("shared files touched: packs.json"), 2, r.stdout)
        self.assertNotIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
