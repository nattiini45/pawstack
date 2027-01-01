"""Regression tests for the StepCode adapter layout and installer."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    import build as paw_build
finally:
    sys.path.pop(0)


class TestStepCodeAdapter(unittest.TestCase):
    """StepCode discovers ~/.agents/skills and receives concrete installed paths."""

    def test_manifest_uses_native_stepcode_paths_and_advisory_hooks(self) -> None:
        manifest = json.loads((ROOT / "adapters" / "stepcode" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "stepcode")
        self.assertEqual(manifest["install"]["default_target"], "~/.agents")
        self.assertEqual(manifest["paths"]["skills_subdir"], "skills")
        self.assertEqual(manifest["paths"]["rules_file"], "AGENTS.md")
        self.assertEqual(manifest["session_start"], "rules")
        self.assertEqual(manifest["hooks"]["mode"], "advisory")
        self.assertEqual(manifest["frontmatter"]["manual_only_policy"], "description")
        self.assertEqual(manifest["frontmatter"]["description_limit"], 160)
        self.assertFalse(manifest["install"].get("descriptive_tokens"))
        self.assertLessEqual(len((ROOT / "adapters" / "stepcode" / "quirks.md").read_bytes()), 500)

    def test_native_plugin_bundle_declares_real_resources_and_user_paths(self) -> None:
        files = paw_build.build_host_bundle(ROOT, "stepcode", "dev")
        self.assertIn("step.plugin.json", files)
        plugin = json.loads(files["step.plugin.json"])
        self.assertEqual(plugin["id"], "pawstack")
        self.assertEqual(plugin["version"], "0.1.0")
        self.assertEqual(plugin["skills"], ["skills"])
        self.assertEqual(plugin["commands"], ["commands"])
        self.assertTrue(files["commands/pawstack-core.md"].startswith(b"<!-- PAWSTACK:START -->\n"))
        self.assertIn(b"~/.stepcode/plugins/pawstack/worker.md", files["AGENTS.md"])
        self.assertIn(b"~/.stepcode/plugins/pawstack/hooks/shims/cli_gate.py", files["AGENTS.md"])
        self.assertNotIn(b"~/.agents/worker.md", files["AGENTS.md"])
        self.assertNotIn(b"~/.agents/hooks", files["AGENTS.md"])
        self.assertNotIn(b"{{", files["skills/pickup/SKILL.md"])
        for path in plugin["skills"] + plugin["commands"]:
            self.assertTrue(any(name.startswith(f"{path}/") for name in files), path)

    def test_native_plugin_is_committed_from_repo_files(self) -> None:
        repo_files = paw_build.render_repo_files(ROOT, "stepcode")
        self.assertIsNotNone(repo_files)
        self.assertIn("plugins/pawstack-stepcode/step.plugin.json", repo_files)
        self.assertIn("plugins/pawstack-stepcode/skills/pickup/SKILL.md", repo_files)
        self.assertIn("plugins/pawstack-stepcode/commands/pawstack-core.md", repo_files)
        self.assertNotIn("plugins/pawstack-stepcode/rules-table.md", repo_files)
        committed = ROOT / "plugins" / "pawstack-stepcode" / "step.plugin.json"
        self.assertTrue(committed.is_file())
        self.assertEqual(committed.read_bytes(), repo_files["plugins/pawstack-stepcode/step.plugin.json"])

    def test_installer_concretizes_paths_and_preserves_existing_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "agents"
            existing = target / "skills" / "existing-skill" / "SKILL.md"
            existing.parent.mkdir(parents=True)
            existing.write_text("---\nname: existing-skill\ndescription: Keep me.\n---\n", encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "install.py"),
                    "--host",
                    "stepcode",
                    "--pack",
                    "core",
                    "--target-dir",
                    str(target),
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), "---\nname: existing-skill\ndescription: Keep me.\n---\n")

            agents_text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(agents_text.startswith("<!-- PAWSTACK:START -->\nDon't settle for functional when exceptional is an option.\n"))
            self.assertEqual(agents_text.count("Don't settle for functional when exceptional is an option."), 1)
            self.assertIn(f"{target.resolve().as_posix()}/worker.md", agents_text)
            self.assertIn(f"{target.resolve().as_posix()}/hooks/shims/cli_gate.py", agents_text)
            self.assertNotIn("<Pawstack plugin root>", agents_text)

            pickup = (target / "skills" / "pickup" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"{target.resolve().as_posix()}/worker.md", pickup)
            self.assertNotIn("<Pawstack plugin root>", pickup)
            self.assertNotIn("{{", pickup)

            ship_deploy = (target / "skills" / "ship-deploy" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("description: Manual-only. ", ship_deploy)
            self.assertTrue((target / "LICENSE").is_file())
            self.assertTrue((target / "THIRD_PARTY.md").is_file())

            status = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "install.py"),
                    "--host",
                    "stepcode",
                    "--pack",
                    "core",
                    "--target-dir",
                    str(target),
                    "--status",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(status.returncode, 0, status.stderr)
            self.assertIn("missing=0 modified=0", status.stdout)


if __name__ == "__main__":
    unittest.main()
