"""External pack sources: fixture toolkits compiled into every harness bundle."""

from __future__ import annotations

import hashlib
import io
import os
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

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

    def add_support_files(self) -> Path:
        skill = self.tmp / "kit" / "skills" / "fixture-entry"
        for rel, text in (
            ("references/notes.md", "toolkit reference\n"),
            ("templates/take.json", '{"take": "example"}\n'),
            ("templates/card.md", "# card\n"),
            ("scripts/check.py", "print('fixture helper')\n"),
            ("NOTICE.md", "Fixture notice.\n"),
            ("run.py", "print('root helper')\n"),
            ("templates/raw.wav", "not shipped\n"),
            ("docs/extra.md", "not shipped\n"),
            ("references/.draft.md", "not shipped\n"),
        ):
            (skill / rel).parent.mkdir(parents=True, exist_ok=True)
            (skill / rel).write_text(text, encoding="utf-8")
        return skill

    def test_toolkit_support_files_ship_like_repo_skills(self) -> None:
        sources_file = self.path_sources(["fixture-entry"])
        self.add_support_files()
        kits = self.toolkits(sources_file)
        expected = ["NOTICE.md", "SKILL.md", "references/notes.md", "scripts/check.py", "templates/card.md", "templates/take.json"]
        for host in paw_build.discover_harness_ids(ROOT):
            with self.subTest(host=host):
                manifest, _ = paw_build.load_adapter(ROOT, host)
                prefix = manifest["paths"]["skills_subdir"].strip("/") + "/fixture-entry/"
                bundle = paw_build.build_host_bundle(ROOT, host, "fixture:main", toolkits=kits)
                shipped = sorted(k[len(prefix):] for k in bundle if k.startswith(prefix))
                self.assertEqual(shipped, expected)
                self.assertEqual(bundle[prefix + "templates/take.json"], b'{"take": "example"}\n')
                if manifest.get("skill_export"):
                    export = json.loads(bundle[manifest["skill_export"]["file"]])
                    entry = next(s for s in export["custom_skills"] if s["name"] == "fixture-entry")
                    self.assertEqual(entry["files"], ["references/notes.md", "scripts/check.py", "templates/card.md", "templates/take.json"])
                    self.assertIn("`templates/`", entry["content"])

    def test_toolkit_support_files_are_never_read_or_shipped(self) -> None:
        """Files outside the shipped kinds, and folders of skills no pack lists, are neither read nor shipped."""
        sources_file = self.path_sources(["fixture-entry"])
        skill = self.add_support_files()
        (skill / "templates" / "raw.wav").write_bytes(b"RIFF\xff\xfe\x00binary")
        unlisted = self.tmp / "kit" / "skills" / "fixture-unlisted"
        (unlisted / "references").mkdir(parents=True)
        (unlisted / "SKILL.md").write_text(SKILL.format(name="fixture-unlisted"), encoding="utf-8")
        (unlisted / "references" / "bad.md").write_bytes(b"\xff\xfe not utf-8 {{UNKNOWN}}")
        (unlisted / "references" / "loop.md").symlink_to(self.tmp / "outside.md")
        bundle = paw_build.build_host_bundle(ROOT, "capy", "fixture:main", toolkits=self.toolkits(sources_file))
        shipped = sorted(k for k in bundle if k.startswith("skills/fixture-"))
        self.assertNotIn("skills/fixture-entry/run.py", shipped)
        self.assertNotIn("skills/fixture-entry/docs/extra.md", shipped)
        self.assertNotIn("skills/fixture-entry/templates/raw.wav", shipped)
        self.assertNotIn("skills/fixture-entry/references/.draft.md", shipped)
        self.assertEqual([k for k in shipped if "fixture-unlisted" in k], [])

    def test_toolkit_support_symlink_refused(self) -> None:
        sources_file = self.path_sources(["fixture-entry"])
        refs = self.add_support_files() / "references"
        outside = self.tmp / "outside.md"
        outside.write_text("outside\n", encoding="utf-8")
        (refs / "link.md").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symlinks are not shipped"):
            paw_build.build_host_bundle(ROOT, "capy", "fixture:main", toolkits=self.toolkits(sources_file))

    def test_toolkit_scripts_never_run_at_build_or_install(self) -> None:
        sentinel = self.tmp / "ran.txt"
        repo = write_toolkit(self.tmp / "repo", ["fixture-entry"])
        payload = f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('ran')\n"
        skill = repo / "skills" / "fixture-entry"
        (skill / "scripts").mkdir()
        (skill / "scripts" / "check.py").write_text(payload, encoding="utf-8")
        (skill / "scripts" / "__init__.py").write_text(payload, encoding="utf-8")
        (repo / "setup.py").write_text(payload, encoding="utf-8")
        (repo / "sources.py").write_text(payload, encoding="utf-8")
        git("init", "-q", cwd=repo)
        rev = commit_all(repo, "kit")
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev}})
        common = ["--sources", str(f), "--sources-cache", str(self.cache)]
        for script, args in (
            ("build.py", ["--host", "capy", "--pack", "fixture:main", "--out", str(self.tmp / "dist")]),
            ("check_budgets.py", []),
            ("install.py", ["--host", "capy", "--pack", "core,fixture:main", "--target-dir", str(self.tmp / "target")]),
            ("install.py", ["--status", "--target-dir", str(self.tmp / "target")]),
        ):
            with self.subTest(script=script, args=args[:1]):
                res = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / script), *args, *([] if "--status" in args else common)],
                                     cwd=str(repo), capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(sentinel.exists(), "a toolkit file ran during build, budgets or install")
        installed = self.tmp / "target" / "skills" / "fixture-entry" / "scripts" / "check.py"
        self.assertEqual(installed.read_text(encoding="utf-8"), payload)

    def test_nested_frontmatter_mapping_dropped_on_every_host(self) -> None:
        sources_file = self.path_sources(["fixture-entry"])
        (self.tmp / "kit" / "skills" / "fixture-entry" / "SKILL.md").write_text(
            "---\nname: fixture-entry\ndescription: Load before fixture work. Example external skill for tests.\n"
            "version: 1.0.0\nmetadata:\n  fixture-host:\n    tags: [alpha, beta]\n    related_skills:\n      - other-skill\n"
            "\n  owner: fixture\nlicense: MIT\n---\n# fixture-entry\n1. Do the fixture step.\n",
            encoding="utf-8",
        )
        kits = self.toolkits(sources_file)
        for host in paw_build.discover_harness_ids(ROOT):
            with self.subTest(host=host):
                manifest, _ = paw_build.load_adapter(ROOT, host)
                sub = manifest["paths"]["skills_subdir"].strip("/")
                text = paw_build.build_host_bundle(ROOT, host, "fixture:main", toolkits=kits)[f"{sub}/fixture-entry/SKILL.md"].decode("utf-8")
                front = text.split("\n---\n", 1)[0]
                for dropped in ("metadata", "fixture-host", "tags", "related_skills", "other-skill", "owner"):
                    self.assertNotIn(dropped, front)
                if manifest["frontmatter"]["mode"] == "denylist":
                    self.assertIn("\nversion: 1.0.0", front)
                    self.assertIn("\nlicense: MIT", front)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(paw_budgets.main(["--sources", str(sources_file), "--sources-cache", str(self.cache)]), 0)

    def test_nested_frontmatter_mapping_after_comment_lines(self) -> None:
        for lead in ("  # host settings\n", "\n  # host settings\n\n", "# column-zero note\n"):
            raw = f"---\nname: x\nmetadata:\n{lead}  host:\n    tags: [a]\nlicense: MIT\n---\nbody\n"
            with self.subTest(lead=lead):
                fields, order, _ = paw_build.parse_frontmatter(raw, "t")
                self.assertEqual(order, ["name", "metadata", "license"])
                self.assertIsInstance(fields["metadata"], paw_build.NestedMapping)
                self.assertEqual(fields["license"], "MIT")
        sources_file = self.path_sources(["fixture-entry"])
        (self.tmp / "kit" / "skills" / "fixture-entry" / "SKILL.md").write_text(
            "---\nname: fixture-entry\ndescription: Load before fixture work. Example external skill for tests.\n"
            "metadata:\n  # fixture-comment\n  fixture-host:\n    tags: [alpha]\nversion: 1.0.0\n---\n# fixture-entry\n",
            encoding="utf-8",
        )
        front = paw_build.build_host_bundle(ROOT, "claude-code", "fixture:main", toolkits=self.toolkits(sources_file))[
            "skills/fixture-entry/SKILL.md"].decode("utf-8").split("\n---\n", 1)[0]
        self.assertIn("\nversion: 1.0.0", front)
        for dropped in ("metadata", "fixture-comment", "fixture-host", "tags"):
            self.assertNotIn(dropped, front)

    def test_nested_frontmatter_parse_rules(self) -> None:
        fields, order, body = paw_build.parse_frontmatter(
            "---\nname: x\nmetadata:\n  host:\n    tags: [a]\nlicense: MIT\n---\nbody\n", "t"
        )
        self.assertEqual(order, ["name", "metadata", "license"])
        self.assertEqual((fields["name"], fields["license"], body), ("x", "MIT", "body\n"))
        self.assertIsInstance(fields["metadata"], paw_build.NestedMapping)
        self.assertEqual(paw_build.parse_frontmatter("---\nitems:\n  - a\n  - b\n---\n", "t")[0]["items"], ["a", "b"])
        for bad in ("---\nname: x\n  stray: y\n---\n", "---\nversion:\n  1.0\n---\n", "---\nmeta:\n  - a\n  b: c\n---\n"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "unsupported frontmatter line"):
                paw_build.parse_frontmatter(bad, "t")
        manifest, _ = paw_build.load_adapter(ROOT, "claude-code")
        for key in ("name", "description", "manual_only"):
            raw = "---\nname: x\ndescription: Load before x. Fixture.\n---\n".replace(f"{key}: ", f"{key}-old: ") if key != "manual_only" else "---\nname: x\ndescription: Load before x. Fixture.\n---\n"
            fields, order, _ = paw_build.parse_frontmatter(raw.replace("---\n", f"---\n{key}:\n  host: v\n", 1), "t")
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, f"'{key}' must be a plain value"):
                paw_build.transform_skill_frontmatter(fields, order, "x", manifest, set(), "t")

    def test_all_pack_includes_external_packs(self) -> None:
        kits = self.toolkits(self.path_sources(["fixture-entry"]))
        bundle = paw_build.build_host_bundle(ROOT, "capy", "all", toolkits=kits)
        self.assertIn("skills/fixture-entry/SKILL.md", bundle)

    def test_no_sources_is_byte_identical(self) -> None:
        kits = self.toolkits(self.path_sources(["fixture-entry"]))
        for host in paw_build.discover_harness_ids(ROOT):
            with self.subTest(host=host):
                plain = paw_build.build_host_bundle(ROOT, host, "core")
                self.assertNotIn("sources", json.loads(plain["build-manifest.json"]))
                self.assertEqual(plain, paw_build.build_host_bundle(ROOT, host, "core", toolkits=kits))

    def test_unselected_manual_only_does_not_flip_repo_skill(self) -> None:
        kit = write_toolkit(self.tmp / "kit", ["fixture-entry"])
        manifest = json.loads((kit / "pawstack-pack.json").read_text(encoding="utf-8"))
        manifest["packs"]["legacy"] = {"skills": ["pickup"]}
        manifest["manual_only"] = ["pickup"]
        (kit / "pawstack-pack.json").write_text(json.dumps(manifest), encoding="utf-8")
        (kit / "skills" / "pickup").mkdir()
        (kit / "skills" / "pickup" / "SKILL.md").write_text(SKILL.format(name="pickup"), encoding="utf-8")
        kits = self.toolkits(write_sources(self.tmp / "s.json", {"fixture": {"path": str(kit)}}))
        for host in ("claude-code", "workbuddy"):
            with self.subTest(host=host):
                self.assertEqual(
                    paw_build.build_host_bundle(ROOT, host, "core"),
                    paw_build.build_host_bundle(ROOT, host, "core", toolkits=kits),
                )

    def test_ssh_urls_without_password_keep_git_errors(self) -> None:
        for url in ("git@host.invalid:team/x.git", "ssh://git@host.invalid/team/x.git"):
            with self.subTest(url=url):
                self.assertEqual(
                    paw_sources._git_error_text("fatal: Could not read from remote repository.\n", url),
                    "fatal: Could not read from remote repository.",
                )

    def test_sources_file_scalar_named_by_json_type(self) -> None:
        f = self.tmp / "s.json"
        for raw, kind in (("null", "null"), ('"x"', "string"), ("5", "number"), ("true", "boolean"), ("[]", "array")):
            with self.subTest(raw=raw):
                f.write_text(raw, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"top level is a JSON {kind};"):
                    paw_sources.load_sources(f)

    def test_source_named_pawstack_cannot_replace_repo_skills(self) -> None:
        write_toolkit(self.tmp / "kit", ["pickup"])
        f = write_sources(self.tmp / "s.json", {"pawstack": {"path": str(self.tmp / "kit")}})
        with self.assertRaisesRegex(ValueError, "collides with pawstack"):
            paw_build.build_host_bundle(ROOT, "capy", "core,pawstack:main", toolkits=self.toolkits(f))

    def test_collision_only_checked_for_selected_packs(self) -> None:
        kit = write_toolkit(self.tmp / "kit", ["fixture-entry"])
        manifest = json.loads((kit / "pawstack-pack.json").read_text(encoding="utf-8"))
        manifest["packs"]["legacy"] = {"skills": ["commit"]}
        (kit / "pawstack-pack.json").write_text(json.dumps(manifest), encoding="utf-8")
        (kit / "skills" / "commit").mkdir()
        (kit / "skills" / "commit" / "SKILL.md").write_text(SKILL.format(name="commit"), encoding="utf-8")
        kits = self.toolkits(write_sources(self.tmp / "s.json", {"fixture": {"path": str(kit)}}))
        bundle = paw_build.build_host_bundle(ROOT, "capy", "core,fixture:main", toolkits=kits)
        self.assertEqual(bundle["skills/commit/SKILL.md"], paw_build.build_host_bundle(ROOT, "capy", "core")["skills/commit/SKILL.md"])
        with self.assertRaisesRegex(ValueError, "collides with pawstack"):
            paw_build.build_host_bundle(ROOT, "capy", "fixture:legacy", toolkits=kits)

    def test_non_string_skill_name_refused(self) -> None:
        kit = write_toolkit(self.tmp / "kit", ["fixture-entry"])
        for bad in (["fixture-entry", 5], [5]):
            with self.subTest(bad=bad):
                manifest = json.loads((kit / "pawstack-pack.json").read_text(encoding="utf-8"))
                manifest["packs"]["main"]["skills"] = bad
                (kit / "pawstack-pack.json").write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "invalid skill name 5"):
                    paw_sources.load_toolkit("fixture", "path", kit, None)

    def test_trailing_newline_refused_in_name_and_rev(self) -> None:
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": "https://example.invalid/k.git", "rev": "a" * 40 + "\n"}})
        with self.assertRaisesRegex(ValueError, "40-hex"):
            paw_sources.load_sources(f)
        f = write_sources(self.tmp / "s.json", {"fixture\n": {"path": "/x"}})
        with self.assertRaisesRegex(ValueError, "source name"):
            paw_sources.load_sources(f)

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
        repo, rev = self.git_kit(["fixture-entry"])
        template = self.tmp / "template"
        (template / "hooks").mkdir(parents=True)
        marker = self.tmp / "ran"
        hook = template / "hooks" / "post-checkout"
        hook.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
        hook.chmod(0o755)
        with mock.patch.dict(os.environ, {"GIT_TEMPLATE_DIR": str(template)}):
            self.toolkits(write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": rev}}))
        self.assertTrue((self.cache / "fixture" / rev / ".git" / "hooks" / "post-checkout").is_file())
        self.assertFalse(marker.exists())

    def _protocol_v0(self):
        return mock.patch.dict(
            os.environ, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.version", "GIT_CONFIG_VALUE_0": "0"}
        )

    def test_fetch_falls_back_when_server_refuses_commit_fetch(self) -> None:
        repo, first = self.git_kit(["fixture-entry"])
        (repo / "README.md").write_text("later\n", encoding="utf-8")
        commit_all(repo, "later")
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": first}})
        with self._protocol_v0():
            kits = self.toolkits(f)
        self.assertEqual(kits[0].rev, first)
        self.assertEqual(git("rev-parse", "HEAD", cwd=kits[0].root), first)
        self.assertFalse((kits[0].root / "README.md").exists())

    def test_fetch_fallback_still_refuses_unknown_commit(self) -> None:
        repo, _ = self.git_kit(["fixture-entry"])
        f = write_sources(self.tmp / "s.json", {"fixture": {"git": repo.as_uri(), "rev": "d" * 40}})
        with self._protocol_v0(), self.assertRaisesRegex(RuntimeError, "source fixture: rev d{40} not found"):
            self.toolkits(f)
        self.assertFalse((self.cache / "fixture" / ("d" * 40)).exists())

    def test_ledger_records_only_contributing_sources(self) -> None:
        f = self.path_sources(["fixture-entry"])
        target = self.tmp / "target"
        _, out = self.install(target, f, pack="core")
        ledger = json.loads((target / ".pawstack-manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("sources", ledger)
        self.assertNotIn("source fixture", out)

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
        self.assertIn("keep installed skill", out)
        self.assertIn("fixture-old", out)
        self.assertTrue((target / "skills" / "fixture-old" / "SKILL.md").is_file())
        with redirect_stdout(io.StringIO()) as buf:
            rc = paw_install.main([
                "--host", "capy", "--pack", "core,fixture:main", "--target-dir", str(target),
                "--sources", str(f), "--sources-cache", str(self.cache), "--allow-removed-skills",
            ])
        self.assertEqual(rc, 0)
        self.assertIn("prune retired file: skills/fixture-old/SKILL.md", buf.getvalue())
        self.assertNotIn("prune retired file: skills/fixture-entry", buf.getvalue())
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
        self.assertEqual(
            paw_sources._git_error_text("fatal: 'https://user:abc/def@host.invalid/x.git' failed"),
            "fatal: 'https://***@host.invalid/x.git' failed",
        )
        withheld = paw_sources._git_error_text("fatal: host: ss", "https://user:p@ss/w0rd@host.invalid/x.git")
        self.assertIn("withheld", withheld)
        self.assertNotIn("host: ss", withheld)
        clean = "fatal: 'https://host.invalid/team/x.git' and 'file:///tmp/x' failed"
        self.assertEqual(paw_sources._git_error_text(clean), clean)

    def test_unreachable_source_with_credentials_leaks_nothing(self) -> None:
        url = "https://user:p@ss/w0rd@host.invalid/x.git"
        f = write_sources(self.tmp / "s.json", {"demo": {"git": url, "rev": "e" * 40}})
        with self.assertRaises(RuntimeError) as ctx:
            self.toolkits(f)
        msg = str(ctx.exception)
        self.assertIn("source demo: git fetch failed: ", msg)
        for part in ("user", "p@ss", "w0rd", "ss/"):
            self.assertNotIn(part, msg.replace("source demo", ""))

    def test_sources_file_not_an_object_is_named(self) -> None:
        f = self.tmp / "s.json"
        for raw in ("[]", "not json"):
            with self.subTest(raw=raw):
                f.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError) as ctx:
                    paw_sources.load_sources(f)
                self.assertIn(str(f), str(ctx.exception))
                self.assertIn("JSON object", str(ctx.exception))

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
