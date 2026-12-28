"""Regression tests for .agents/setup, run against stub installers so nothing is downloaded."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = Path("skills/ui-gate/references/gate-runner.md")
STUB = """#!/bin/sh
echo "${0##*/} $*" >> "$STUB_LOG"
if [ "${0##*/}" = npm ] && [ -e "$HOME/.cache/pawstack-orb/node_modules" ]; then echo "npm found an old cache" >> "$STUB_LOG"; fi
[ "${0##*/}" = node ] || exit 0
case "$*" in
  *versions.node*) exit "${STUB_NODE_OLD:-0}" ;;
  *chromium.launch*) exit "${STUB_NO_LAUNCH:-0}" ;;
  *) exec "${STUB_REAL_NODE:-false}" "$@" ;;
esac
"""


@unittest.skipIf(os.name == "nt", "orbs run Linux; the script needs bash")
class TestOrbSetup(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.reference = (ROOT / REFERENCE).read_text(encoding="utf-8")
        package = re.search(r"^\{\n.*?^\}$", self.reference, re.MULTILINE | re.DOTALL)
        self.pin = json.loads(package.group(0))["dependencies"]["playwright"]

    def setup_script(self, reference: str, **env: str) -> tuple[subprocess.CompletedProcess, str]:
        """Run setup with this reference text; returns the process and the stub commands it called."""
        repo, stubs, log = self.tmp / "repo", self.tmp / "stubs", self.tmp / "log"
        for path in (repo, stubs):
            shutil.rmtree(path, ignore_errors=True)
        log.write_text("", encoding="utf-8")
        (repo / ".agents").mkdir(parents=True)
        shutil.copy(ROOT / ".agents" / "setup", repo / ".agents" / "setup")
        (repo / REFERENCE).parent.mkdir(parents=True)
        (repo / REFERENCE).write_text(reference, encoding="utf-8")
        stubs.mkdir()
        for name in ("python3", "node", "npm", "dpkg", "sudo"):
            (stubs / name).write_text(STUB, encoding="utf-8")
            (stubs / name).chmod(0o755)
        r = subprocess.run(
            ["bash", str(repo / ".agents" / "setup")],
            env={"PATH": f"{stubs}:/usr/bin:/bin", "HOME": str(self.tmp / "home"), "STUB_LOG": str(log), **env},
            capture_output=True, text=True, timeout=30, check=False,
        )
        return r, log.read_text(encoding="utf-8")

    def test_pip_and_npm_get_the_version_the_reference_pins(self) -> None:
        compact = self.reference.replace(f'"playwright": "{self.pin}"', f'"playwright":"{self.pin}"')
        self.assertNotEqual(compact, self.reference)
        for label, reference in (("as committed", self.reference), ("compact JSON", compact)):
            with self.subTest(label):
                r, calls = self.setup_script(reference)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertRegex(calls, rf"python3 -m pip install .* playwright=={re.escape(self.pin)}\n")
                self.assertRegex(calls, rf"npm install .* playwright@{re.escape(self.pin)}\n")

    def test_an_unclear_pin_stops_setup_before_it_installs(self) -> None:
        pin = f'"playwright": "{self.pin}"'
        for label, reference in (
            ("missing", self.reference.replace(pin, '"other": "1.0.0"')),
            ("conflicting", self.reference.replace(pin, '"playwright": "1.2.3"', 1)),
            ("one is a range", self.reference.replace(pin, f'"playwright": "^{self.pin}"', 1)),
            ("one is a compact comparator", self.reference.replace(pin, f'"playwright":">={self.pin}"', 1)),
            ("both are ranges", self.reference.replace(pin, f'"playwright": ">={self.pin}"')),
        ):
            with self.subTest(label):
                r, calls = self.setup_script(reference)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("no single Playwright pin", r.stderr)
                self.assertNotIn("install", calls)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js to load the cached package")
    def test_only_a_cache_that_loads_is_reused(self) -> None:
        modules = self.tmp / "home" / ".cache" / "pawstack-orb" / "node_modules"
        for label, core, version, reused in (
            ("healthy", True, self.pin, True), ("without playwright-core", False, self.pin, False), ("older version", True, "1.0.0", False),
        ):
            with self.subTest(label):
                shutil.rmtree(modules, ignore_errors=True)
                (modules / "playwright").mkdir(parents=True)
                (modules / "playwright" / "package.json").write_text(json.dumps({"name": "playwright", "version": version}), encoding="utf-8")
                (modules / "playwright" / "index.js").write_text("module.exports = require('playwright-core')", encoding="utf-8")
                if core:
                    (modules / "playwright-core").mkdir()
                    (modules / "playwright-core" / "index.js").write_text("module.exports = {}", encoding="utf-8")
                r, calls = self.setup_script(self.reference, STUB_REAL_NODE=str(shutil.which("node")))
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual("npm install" not in calls, reused)
                self.assertNotIn("old cache", calls)

    def test_setup_fails_when_node_cannot_run_the_self_test(self) -> None:
        for env, message in (({"STUB_NODE_OLD": "1"}, "Node.js 20 or newer"), ({"STUB_NO_LAUNCH": "1"}, "cannot start Chromium")):
            with self.subTest(message):
                r, _ = self.setup_script(self.reference, **env)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(message, r.stderr)
                self.assertNotIn("done", r.stdout)


if __name__ == "__main__":
    unittest.main()
