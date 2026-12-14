"""External pack sources: fixture toolkits compiled into every harness bundle."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build as paw_build
import check_budgets as paw_budgets
import install as paw_install
import sources as paw_sources

SKILL = "---\nname: {name}\ndescription: Load before fixture work. Example external skill for tests.\n---\n# {name}\n1. Do the fixture step.\n"


def write_toolkit(base: Path, skills: list[str], name: str = "fixture") -> Path:
    base.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema_version": 1,
        "name": name,
        "entry_skill": skills[0],
        "packs": {"main": {"description": "Fixture pack.", "hosts": None, "skills": skills}},
    }
    (base / "pawstack-pack.json").write_text(json.dumps(manifest), encoding="utf-8")
    for s in skills:
        d = base / "skills" / s
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(SKILL.format(name=s), encoding="utf-8")
    return base


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", *args],
        cwd=cwd, check=True, capture_output=True, text=True,
    ).stdout.strip()


def commit_all(repo: Path, msg: str) -> str:
    git("add", "-A", cwd=repo)
    git("commit", "-q", "-m", msg, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


def write_sources(path: Path, sources: dict) -> Path:
    path.write_text(json.dumps({"schema_version": 1, "sources": sources}), encoding="utf-8")
    return path


class ExternalPackSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.cache = self.tmp / "cache"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def path_sources(self, skills: list[str]) -> Path:
        write_toolkit(self.tmp / "kit", skills)
        return write_sources(self.tmp / "sources.json", {"fixture": {"path": str(self.tmp / "kit")}})

    def toolkits(self, sources_file: Path) -> list:
        return paw_sources.resolve_all(sources_file, cache_dir=self.cache)

    def test_build_includes_external_pack(self) -> None:
        kits = self.toolkits(self.path_sources(["fixture-entry"]))
        for host in paw_build.discover_harness_ids(ROOT):
            with self.subTest(host=host):
                bundle = paw_build.build_host_bundle(ROOT, host, "core,fixture:main", toolkits=kits)
                manifest, _ = paw_build.load_adapter(ROOT, host)
                sub = manifest["paths"]["skills_subdir"].strip("/")
                self.assertIn(f"{sub}/fixture-entry/SKILL.md", bundle)
                self.assertIn(f"{sub}/pickup/SKILL.md", bundle)
                built = json.loads(bundle["build-manifest.json"])
                self.assertEqual(built["sources"]["fixture"]["kind"], "path")
                if manifest.get("plugin_manifest"):
                    plugin = json.loads(bundle[manifest["plugin_manifest"]["file"]])
                    self.assertIn(f"{sub}/fixture-entry/SKILL.md", plugin["skills"])
                if manifest.get("skill_export"):
                    export = json.loads(bundle[manifest["skill_export"]["file"]])
                    self.assertIn("fixture-entry", [s["name"] for s in export["custom_skills"]])

    def test_all_pack_includes_external_packs(self) -> None:
        kits = self.toolkits(self.path_sources(["fixture-entry"]))
        bundle = paw_build.build_host_bundle(ROOT, "capy", "all", toolkits=kits)
        self.assertIn("skills/fixture-entry/SKILL.md", bundle)

    def test_no_sources_is_byte_identical(self) -> None:
        for host in paw_build.discover_harness_ids(ROOT):
            self.assertEqual(
                paw_build.build_host_bundle(ROOT, host, "all"),
                paw_build.build_host_bundle(ROOT, host, "all", toolkits=[]),
            )

    def test_sources_rejects_unpinned_rev(self) -> None:
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": "https://example.invalid/kit.git", "rev": "main"}})
        with self.assertRaisesRegex(ValueError, "40-hex"):
            paw_sources.load_sources(f)

    def test_toolkit_name_collision(self) -> None:
        kits = self.toolkits(self.path_sources(["pickup"]))
        with self.assertRaisesRegex(ValueError, "collides"):
            paw_build.build_host_bundle(ROOT, "capy", "fixture:main", toolkits=kits)

    def test_external_skill_budget_enforced(self) -> None:
        f = self.path_sources(["fixture-entry"])
        (self.tmp / "kit" / "skills" / "fixture-entry" / "SKILL.md").write_text(
            "---\nname: fixture-entry\ndescription: " + "x" * 200 + "\n---\nbody\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "description is"):
            paw_build.build_host_bundle(ROOT, "capy", "fixture:main", toolkits=self.toolkits(f))

    def test_check_budgets_covers_external_skills(self) -> None:
        f = self.path_sources(["fixture-entry"])
        args = ["--sources", str(f), "--sources-cache", str(self.cache)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(paw_budgets.main(args), 0)
        (self.tmp / "kit" / "skills" / "fixture-entry" / "SKILL.md").write_text(
            SKILL.format(name="fixture-entry") + "x" * 9000 + "\n", encoding="utf-8"
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(paw_budgets.main(args), 1)
        self.assertIn("fixture-entry/SKILL.md body", buf.getvalue())

    def test_toolkit_symlink_refused(self) -> None:
        f = self.path_sources(["fixture-entry"])
        outside = self.tmp / "outside.md"
        outside.write_text(SKILL.format(name="fixture-entry"), encoding="utf-8")
        target = self.tmp / "kit" / "skills" / "fixture-entry" / "SKILL.md"
        target.unlink()
        target.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.toolkits(f)

    def test_missing_skill_file_refused(self) -> None:
        f = self.path_sources(["fixture-entry"])
        shutil.rmtree(self.tmp / "kit" / "skills" / "fixture-entry")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.toolkits(f)

    # git sources -------------------------------------------------------

    def git_kit(self, skills: list[str]) -> tuple[Path, str]:
        repo = write_toolkit(self.tmp / "repo", skills)
        git("init", "-q", cwd=repo)
        return repo, commit_all(repo, "kit")

    def test_git_source_fetches_pinned_rev_and_uses_cache_offline(self) -> None:
        repo, rev = self.git_kit(["fixture-entry"])
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev}})
        kits = self.toolkits(f)
        self.assertEqual(kits[0].rev, rev)
        shutil.rmtree(repo)
        kits2 = self.toolkits(f)
        self.assertEqual(kits2[0].manifest_sha256, kits[0].manifest_sha256)

    def test_unreachable_uncached_source_fails(self) -> None:
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": (self.tmp / "nope").as_uri(), "rev": "a" * 40}})
        with self.assertRaisesRegex(RuntimeError, "fixture"):
            self.toolkits(f)

    def test_cache_tamper_detected(self) -> None:
        repo, rev = self.git_kit(["fixture-entry"])
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev}})
        kits = self.toolkits(f)
        (kits[0].root / "skills" / "fixture-entry" / "SKILL.md").write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "modified"):
            self.toolkits(f)

    def test_fetch_runs_no_toolkit_hooks(self) -> None:
        repo, _ = self.git_kit(["fixture-entry"])
        hook = repo / ".githooks" / "post-checkout"
        hook.parent.mkdir()
        marker = self.tmp / "ran"
        hook.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
        hook.chmod(0o755)
        git("config", "core.hooksPath", ".githooks", cwd=repo)
        rev = commit_all(repo, "hook")
        self.toolkits(write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev}}))
        self.assertFalse(marker.exists())

    # install lifecycle -------------------------------------------------

    def install(self, target: Path, sources_file: Path, pack: str = "core,fixture:main") -> tuple[int, str]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = paw_install.main([
                "--host", "capy", "--pack", pack, "--target-dir", str(target),
                "--sources", str(sources_file), "--sources-cache", str(self.cache),
            ])
        return rc, buf.getvalue()

    def test_install_status_bump_prune_uninstall(self) -> None:
        repo, rev1 = self.git_kit(["fixture-entry", "fixture-old"])
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev1}})
        target = self.tmp / "target"
        rc, _ = self.install(target, f)
        self.assertEqual(rc, 0)
        self.assertTrue((target / "skills" / "fixture-old" / "SKILL.md").is_file())
        ledger = json.loads((target / ".pawstack-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(ledger["sources"]["fixture"]["rev"], rev1)
        self.assertNotIn(repo.as_uri(), json.dumps(ledger))

        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(paw_install.main(["--status", "--target-dir", str(target)]), 0)
        self.assertIn(f"fixture@{rev1[:12]}", buf.getvalue())

        shutil.rmtree(repo / "skills" / "fixture-old")
        manifest = json.loads((repo / "pawstack-pack.json").read_text(encoding="utf-8"))
        manifest["packs"]["main"]["skills"] = ["fixture-entry"]
        (repo / "pawstack-pack.json").write_text(json.dumps(manifest), encoding="utf-8")
        rev2 = commit_all(repo, "drop old")
        write_sources(f, {"fixture": {"git": repo.as_uri(), "rev": rev2}})
        rc, out = self.install(target, f)
        self.assertEqual(rc, 0)
        self.assertIn(f"source fixture: {rev1[:12]} -> {rev2[:12]}", out)
        self.assertIn("prune retired file: skills/fixture-old/SKILL.md", out)
        self.assertFalse((target / "skills" / "fixture-old").exists())

        with redirect_stdout(io.StringIO()):
            self.assertEqual(paw_install.main(["--uninstall", "--target-dir", str(target)]), 0)
        self.assertFalse((target / "skills" / "fixture-entry" / "SKILL.md").exists())

    def test_check_budgets_prints_one_line_error_for_bad_toolkit(self) -> None:
        f = self.path_sources(["fixture-entry"])
        (self.tmp / "kit" / "pawstack-pack.json").unlink()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = paw_budgets.main(["--sources", str(f), "--sources-cache", str(self.cache)])
        self.assertEqual(rc, 1)
        self.assertEqual(err.getvalue(), "ERROR: source fixture: pawstack-pack.json is missing\n")

    def test_git_error_redacts_credentials_with_at_and_slash(self) -> None:
        self.assertEqual(
            paw_sources._git_error_text("fatal: 'https://user:p@ss@host.invalid/x.git' failed"),
            "fatal: 'https://***@host.invalid/x.git' failed",
        )
        slash_url = "https://user:abc/def@host.invalid/x.git"
        self.assertEqual(
            paw_sources._git_error_text(f"fatal: '{slash_url}' failed", slash_url),
            "fatal: 'https://***@host.invalid/x.git' failed",
        )
        clean_url = "https://host.invalid/team/x.git"
        clean = f"fatal: '{clean_url}' and 'file:///tmp/x' and 'https://host.invalid/a@b' failed"
        self.assertEqual(paw_sources._git_error_text(clean), clean)
        self.assertEqual(paw_sources._git_error_text(clean, clean_url), clean)

    def test_check_budgets_one_line_error_for_non_object_sources(self) -> None:
        f = self.tmp / "s.json"
        f.write_text("[]", encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = paw_budgets.main(["--sources", str(f), "--sources-cache", str(self.cache)])
        self.assertEqual(rc, 1)
        self.assertTrue(err.getvalue().startswith("ERROR: "), err.getvalue())
        self.assertEqual(err.getvalue().count("\n"), 1)

    def test_changed_path_source_says_what_changed(self) -> None:
        f = self.path_sources(["fixture-entry", "fixture-old"])
        target = self.tmp / "target"
        _, first = self.install(target, f)
        self.assertIn("source fixture: none -> path", first)
        _, same = self.install(target, f)
        self.assertNotIn("source fixture", same)
        manifest_path = self.tmp / "kit" / "pawstack-pack.json"
        old_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["packs"]["main"]["skills"] = ["fixture-entry"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        new_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        _, changed = self.install(target, f)
        self.assertIn(f"source fixture: path manifest {old_sha[:12]} -> {new_sha[:12]}", changed)
        self.assertNotIn("path -> path", changed)

    def test_unreachable_git_source_message_is_text(self) -> None:
        missing = self.tmp / "nope"
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": missing.as_uri(), "rev": "c" * 40}})
        with self.assertRaises(RuntimeError) as ctx:
            self.toolkits(f)
        msg = str(ctx.exception)
        self.assertNotIn("['", msg)
        self.assertIn("source fixture: git fetch failed: ", msg)
        self.assertNotIn("\n", msg)

    def test_git_error_redacts_url_credentials(self) -> None:
        self.assertEqual(
            paw_sources._git_error_text("fatal: unable to access 'https://user:tok@host.invalid/x.git/': boom\n\nretry\n"),
            "fatal: unable to access 'https://***@host.invalid/x.git/': boom retry",
        )

    def test_install_aborts_before_write_when_source_missing(self) -> None:
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": (self.tmp / "nope").as_uri(), "rev": "b" * 40}})
        target = self.tmp / "target"
        with redirect_stdout(io.StringIO()):
            rc, _ = self.install(target, f)
        self.assertEqual(rc, 1)
        self.assertFalse(target.exists() and any(target.iterdir()))


if __name__ == "__main__":
    unittest.main()
