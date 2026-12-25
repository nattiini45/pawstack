"""Regression tests for the Vibe Code adapter portable layout and budget."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class TestVibeCodeAdapter(unittest.TestCase):
    """Vibe Code portable commands expand $HOME under bash and stay within budget."""

    def test_portable_commands_expand_home_in_bash(self) -> None:
        manifest = json.loads((ROOT / "adapters" / "vibe-code" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["install"]["default_target"], "~/.vibe")
        self.assertEqual(manifest["install"].get("portable_root"), "$HOME/.vibe")

        tokens = manifest["tokens"]
        for key in ("PATH:worker", "PATH:quirks", "PATH:skills", "PATH:rules", "PRE_PR_GATE", "UPSTREAM_REFS"):
            self.assertIn("$HOME/.vibe", tokens[key], key)
            self.assertNotIn('"~/', tokens[key], key)

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home with spaces"
            bundle_dir = fake_home / ".vibe"
            out_dir = Path(tmp) / "dist"
            build = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "build.py"), "--host", "vibe-code", "--pack", "core", "--out", str(out_dir)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(build.returncode, 0, build.stderr)

            agents_md = out_dir / "vibe-code" / "AGENTS.md"
            agents_text = agents_md.read_text(encoding="utf-8")
            self.assertNotIn(".vibe/pawstack", agents_text)
            self.assertIn(tokens["PRE_PR_GATE"], agents_text)
            self.assertLessEqual(len(agents_text.encode("utf-8")), 7500)

            bash = shutil.which("bash")
            if bash is not None and shutil.which("python3") is not None:
                shutil.copytree(out_dir / "vibe-code", bundle_dir)
                env = dict(os.environ, HOME=str(fake_home))
                probe = subprocess.run(
                    [bash, "-c", f'{tokens["UPSTREAM_REFS"]} --help'],
                    cwd=tmp,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(probe.returncode, 0, probe.stderr)

                gate_probe = subprocess.run(
                    [bash, "-c", tokens["PRE_PR_GATE"].replace(" pre-pr", " --help")],
                    cwd=tmp,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(gate_probe.returncode, 0, gate_probe.stderr)

    def test_installer_concretizes_vibe_code_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "installed-vibe"
            res = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "install.py"), "--host", "vibe-code", "--pack", "core", "--target-dir", str(target)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            agents_text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertNotIn(".vibe/pawstack", agents_text)
            self.assertIn(f"{target.resolve().as_posix()}/hooks/shims/cli_gate.py", agents_text)

    def test_vibe_home_is_the_global_activation_root(self) -> None:
        manifest = json.loads((ROOT / "adapters" / "vibe-code" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["install"]["default_target"], "~/.vibe")
        self.assertEqual(manifest["install"].get("portable_root"), "$HOME/.vibe")
        self.assertIn({"var": "VIBE_HOME"}, manifest["install"].get("target_env", []))
        self.assertEqual(manifest["paths"]["rules_file"], "AGENTS.md")
        self.assertEqual(manifest["paths"]["skills_subdir"], "skills")
        for key in ("PATH:worker", "PATH:quirks", "PATH:skills", "PATH:rules", "PRE_PR_GATE", "UPSTREAM_REFS"):
            self.assertIn("$HOME/.vibe/", manifest["tokens"][key], key)
            self.assertNotIn(".vibe/pawstack", manifest["tokens"][key], key)

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "vibe home"
            env = dict(os.environ, VIBE_HOME=str(home))
            res = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "install.py"), "--host", "vibe-code", "--pack", "core"],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            agents = home / "AGENTS.md"
            self.assertTrue(agents.is_file())
            self.assertTrue((home / "skills" / "pickup" / "SKILL.md").is_file())
            agents_text = agents.read_text(encoding="utf-8")
            self.assertIn(f"{home.resolve().as_posix()}/hooks/shims/cli_gate.py", agents_text)
            self.assertNotIn("/.vibe/pawstack/", agents_text)


if __name__ == "__main__":
    unittest.main()
