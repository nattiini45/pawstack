"""ui-gate skill: embedded gate files verify and unpack, the skill fits pawstack's budgets and licence rules,
and the unpacked Playwright gate passes its own self-test where Node >= 20 and Playwright with Chromium exist."""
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

from test_hooks import _paw_build

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ui-gate"
TOOL = SKILL / "scripts" / "embedded_files.py"
COMMIT = "46dcafce7ec7a8a0ba3524a4647b370661a09465"
MIT = """MIT License

Copyright (c) 2026 sorrycc

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
GATE_FILES = {
    "gate/package.json", "gate/package-lock.json",
    "gate/run.mjs", "gate/rules.mjs", "gate/probe.mjs", "gate/interact.mjs", "gate/states.mjs",
    "gate/test.mjs", "gate/walk.mjs", "gate/compare.mjs",
    "gate/fixtures/clean.html", "gate/fixtures/app.html", "gate/fixtures/bad.html", "gate/fixtures/plain.html",
    "gate/fixtures/shift.html", "gate/fixtures/remove.html", "gate/fixtures/inline.html", "gate/fixtures/xorigin.html",
    "gate/fixtures/ignore.html", "gate/fixtures/twins.html", "gate/fixtures/imported.html", "gate/fixtures/scope.html",
    "gate/fixtures/split.html", "gate/fixtures/pinned.html", "gate/fixtures/loadfirst.html", "gate/fixtures/retry.html",
    "gate/fixtures/escape.html", "gate/fixtures/motion.html", "gate/fixtures/reduced.css", "gate/fixtures/login.html",
    "gate/fixtures/tokens.css", "gate/fixtures/base.css", "gate/fixtures/DESIGN.md",
    "gate/fixtures/retitle.html", "gate/fixtures/proto.html", "gate/fixtures/toolbar.html", "gate/fixtures/wide.html",
    "gate/fixtures/urlbar.html", "gate/fixtures/tworoots.html", "gate/fixtures/fieldset.html",
    "gate/fixtures/contents.html", "gate/fixtures/urlbadge.html", "gate/fixtures/shared.html", "gate/fixtures/delayed.html",
    "gate/fixtures/footer.html", "gate/fixtures/nested.html", "gate/fixtures/nofilled.html",
    "gate/fixtures/twoviews.html", "gate/fixtures/navtab.html", "gate/fixtures/tabselected.html",
    "gate/fixtures/twoviewstate.html", "gate/fixtures/twoviewerror.html", "gate/fixtures/urlplain.html",
    "gate/fixtures/responsive.html", "gate/fixtures/twotext.html", "gate/fixtures/urlretry.html",
    "gate/fixtures/urlheading.html", "gate/fixtures/sharedhead.html", "gate/fixtures/urlcount.html",
    "gate/fixtures/alonetext.html", "gate/fixtures/iconretry.html", "gate/fixtures/imgretry.html",
    "gate/fixtures/explain.html", "gate/fixtures/labelimg.html", "gate/fixtures/hiddenalt.html",
    "gate/fixtures/nestedref.html", "gate/fixtures/visref.html", "gate/fixtures/urlaside.html",
    "gate/fixtures/veiled.html", "gate/fixtures/collapsed.html",
    "gate/fixtures/phoneview.html", "gate/fixtures/pushstate.html", "gate/fixtures/opacity.html",
    "gate/fixtures/treeitem.html", "gate/fixtures/ignoreorder.html", "gate/fixtures/movedaction.html",
    "gate/fixtures/fadeclose.html", "gate/fixtures/urlmuted.html",
}
SELF_TEST_CHECKS = 114


def run_tool(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", "-I", str(TOOL), *args], cwd=str(cwd or SKILL), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120)


def references() -> list[Path]:
    return sorted((SKILL / "references").glob("*.md"))


def embedded_refs() -> list[Path]:
    return [p for p in references() if "<!-- embedded-file: " in p.read_text(encoding="utf-8")]


def frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise AssertionError("SKILL.md has no frontmatter")
    head, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in head.splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, body.lstrip("\n")


class TestUiGateEmbeddedFiles(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_every_block_verifies_and_a_tampered_copy_fails(self) -> None:
        refs = embedded_refs()
        self.assertGreaterEqual(len(refs), 2, "no embedded gate files found: the check tested nothing")
        r = run_tool("check", *map(str, refs))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"OK: {len(GATE_FILES)} embedded files verified", r.stdout)
        pixel = ROOT / "skills" / "pixel-water-and-25d-layers" / "scripts" / "embedded_files.py"
        self.assertEqual(TOOL.read_bytes(), pixel.read_bytes(), "embedded_files.py drifted from the Pixel Barista copy")
        for ref in refs:
            text = ref.read_text(encoding="utf-8")
            marker = text.index("<!-- embedded-file: ")
            body = text.index("\n", text.index("\n", marker) + 1) + 1
            tampered = self.tmp / ref.name
            tampered.write_text(text[:body] + "x" + text[body:], encoding="utf-8")
            r = run_tool("check", str(tampered))
            self.assertEqual(r.returncode, 1, f"{ref.name}: {r.stderr}")
            self.assertIn("does not match its sha256", r.stderr)
        unsafe = self.tmp / "unsafe.md"
        unsafe.write_text("<!-- embedded-file: ../escape.mjs sha256=" + "0" * 64 + " -->\n```js\nx\n```\n", encoding="utf-8")
        r = run_tool("extract", str(unsafe), "--out", str(self.tmp / "o"))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse((self.tmp / "escape.mjs").exists())
        empty = self.tmp / "empty.md"
        empty.write_text("# nothing embedded\n", encoding="utf-8")
        self.assertEqual(run_tool("check", str(empty)).returncode, 1)

    def test_extract_writes_the_gate_and_nothing_else(self) -> None:
        out = self.tmp / "scratch"
        r = run_tool("extract", *map(str, embedded_refs()), "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        written = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
        self.assertEqual(written, GATE_FILES)
        pkg = json.loads((out / "gate" / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((out / "gate" / "package-lock.json").read_text(encoding="utf-8"))
        version = pkg["dependencies"]["playwright"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$", "playwright must be pinned to an exact version")
        self.assertEqual(lock["packages"]["node_modules/playwright"]["version"], version)
        self.assertEqual(lock["packages"][""]["dependencies"]["playwright"], version)
        self.assertEqual(pkg["engines"]["node"], ">=20")
        for rel in sorted(GATE_FILES):
            text = (out / rel).read_text(encoding="utf-8")
            for stale in ("primitives.css", "themes/", "fonts.googleapis", "archetypes/", "SKILL_DIR", "check-theme", "tmpdir()"):
                self.assertNotIn(stale, text, f"{rel}: {stale}")
        r = run_tool("extract", *map(str, embedded_refs()), "--out", str(out))
        self.assertEqual(r.returncode, 0, "re-extracting identical files must succeed")
        (out / "gate" / "run.mjs").write_text("// local edit\n", encoding="utf-8")
        r = run_tool("extract", *map(str, embedded_refs()), "--out", str(out))
        self.assertEqual(r.returncode, 1, "extract must refuse to overwrite an edited file without --force")


class TestUiGateSkillText(unittest.TestCase):
    def test_frontmatter_and_budgets(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("paw_build_for_ui_gate", ROOT / "scripts" / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        fields, body = frontmatter(text)
        self.assertEqual(fields["name"], "ui-gate")
        self.assertEqual(fields["pack"], "web-ui")
        self.assertNotIn("manual_only", fields)
        desc = fields["description"]
        self.assertTrue(desc.startswith("Load "), desc)
        self.assertLessEqual(len(desc), 160)
        self.assertLessEqual(len(build.description_lead(desc)), 57, build.description_lead(desc))
        self.assertLessEqual(len(body.encode("utf-8")), 8192)
        for needle in ("look-change", "Node >= 20", "MODELS.md", "Hark", "scratch", "npm ci", "playwright install chromium"):
            self.assertIn(needle, body, needle)
        for ref in re.findall(r"references/([\w.-]+\.md)", body):
            self.assertTrue((SKILL / "references" / ref).is_file(), ref)
        self.assertNotRegex(text, r"\{\{[^}]+\}\}", "ui-gate uses no layout tokens")

    def test_notice_carries_mit_text_commit_and_changes(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(MIT, notice)
        self.assertIn(f"github.com/sorrycc/skills at commit {COMMIT}", notice)
        self.assertIn("skills/frontend-rails", notice)
        for changed in ("rules.mjs", "run.mjs", "test.mjs", "walk.mjs", "compare.mjs", "states.mjs", "fixtures"):
            self.assertIn(changed, notice, changed)
        files = [SKILL / "SKILL.md", *references(), *(SKILL / "scripts").glob("*.py")]
        adapted = [f for f in files if "Adapted in part from sorrycc/skills" in f.read_text(encoding="utf-8")]
        self.assertGreaterEqual(len(adapted), 6)
        for f in adapted:
            for line in f.read_text(encoding="utf-8").splitlines():
                if "Adapted in part from sorrycc/skills" in line:
                    self.assertIn("NOTICE.md in this skill's folder", line, f.name)
        for ref in embedded_refs():
            head = ref.read_text(encoding="utf-8").split("\n", 1)[0]
            self.assertIn("Changes:", head, f"{ref.name}: the header comment lists the changes to upstream")

    def test_no_private_data(self) -> None:
        files = [f for f in sorted(SKILL.rglob("*")) if f.is_file()]
        self.assertGreaterEqual(len(files), 10, "ui-gate files missing: the scan tested nothing")
        for f in files:
            text = f.read_text(encoding="utf-8")
            for email in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text):
                self.assertTrue(email.endswith("@example.com"), f"{f.name}: {email}")
            self.assertNotRegex(text, r"/home/|/Users/|C:\\\\Users", f.name)
            for ip in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
                self.assertEqual(ip, "127.0.0.1", f"{f.name}: {ip} (only the walk server's loopback is allowed)")


def find_node() -> str | None:
    node = os.environ.get("UI_GATE_NODE") or shutil.which("node")
    if not node:
        return None
    v = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=30)
    m = re.match(r"v(\d+)", v.stdout.strip()) if v.returncode == 0 else None
    return node if m and int(m.group(1)) >= 20 else None


class TestUiGateArguments(unittest.TestCase):
    """Argument checks run before Playwright loads, so they hold on any host with Node >= 20 and no dependencies."""

    def test_unknown_type_exits_2_before_loading_playwright(self) -> None:
        node = find_node()
        if not node:
            self.skipTest("no node >= 20 (UI_GATE_NODE or PATH)")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(run_tool("extract", *map(str, embedded_refs()), "--out", str(out)).returncode, 0)
            gate = out / "gate"
            self.assertFalse((gate / "node_modules").exists())
            for argv in (["--type", "appl"], ["--type"], ["--type", "app", "--audit", "--tokens"]):
                r = subprocess.run([node, "run.mjs", "fixtures/plain.html", *argv, "--out", str(out / "o")], cwd=str(gate),
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
                self.assertEqual(r.returncode, 2, f"{argv}: {r.stdout}{r.stderr}")
                self.assertFalse((out / "o" / "report.json").exists(), argv)
            r = subprocess.run([node, "compare.mjs", "a.html", "b.html", "--type", "appl"], cwd=str(gate), capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)


class TestUiGateSelfTest(unittest.TestCase):
    """Runs the unpacked gate's own test.mjs. Needs Node >= 20 (UI_GATE_NODE or node on PATH) and a node_modules
    holding the pinned playwright (UI_GATE_NODE_MODULES) whose Chromium launches; otherwise it skips with the reason."""

    def test_unpacked_gate_passes_its_own_self_test(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            r = run_tool("extract", *map(str, embedded_refs()), "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            gate = out / "gate"
            node = os.environ.get("UI_GATE_NODE") or shutil.which("node")
            if not node:
                self.skipTest("no node on PATH and UI_GATE_NODE unset")
            v = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=30)
            major = int(re.match(r"v(\d+)", v.stdout.strip()).group(1)) if v.returncode == 0 and v.stdout.startswith("v") else 0
            if major < 20:
                self.skipTest(f"node {v.stdout.strip() or '?'} is older than 20")
            modules = os.environ.get("UI_GATE_NODE_MODULES")
            if not modules or not (Path(modules) / "playwright" / "package.json").is_file():
                self.skipTest("UI_GATE_NODE_MODULES does not point at a node_modules holding playwright")
            pinned = json.loads((gate / "package.json").read_text(encoding="utf-8"))["dependencies"]["playwright"]
            found = json.loads((Path(modules) / "playwright" / "package.json").read_text(encoding="utf-8"))["version"]
            if found != pinned:
                self.skipTest(f"playwright {found} in UI_GATE_NODE_MODULES, the gate pins {pinned}")
            (gate / "node_modules").symlink_to(Path(modules).resolve(), target_is_directory=True)
            probe = subprocess.run([node, "--input-type=module", "-e",
                                    "const { chromium } = await import('playwright'); await (await chromium.launch()).close();"],
                                   cwd=str(gate), capture_output=True, text=True, timeout=120)
            if probe.returncode != 0:
                self.skipTest("Chromium for playwright does not launch: " + (probe.stderr.strip().splitlines() or ["?"])[-1][:200])
            r = subprocess.run([node, "test.mjs"], cwd=str(gate), capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=1200)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            oks = [line for line in r.stdout.splitlines() if line.startswith("ok ")]
            self.assertEqual(len(oks), SELF_TEST_CHECKS, r.stdout)
            self.assertNotIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()


class TestUiGateAdaptation(unittest.TestCase):
    """ui-gate is adapted from sorrycc/skills frontend-rails: credited in its own file, routed from ui-route and look-change."""

    def test_credit_lists_ui_gate_with_a_row_of_the_table_width(self) -> None:
        credit = (ROOT / "third_party" / "sorrycc-skills.md").read_text(encoding="utf-8")
        rows = [l for l in credit.splitlines() if l.startswith("|")]
        self.assertEqual(len({len(re.split(r"(?<!\\)\|", r)[1:-1]) for r in rows}), 1, "credit table rows share one width")
        self.assertIn("| `skills/ui-gate`", credit)
        self.assertIn("skills/frontend-rails", credit)
        self.assertNotIn("sorrycc", (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"))

    def test_routed_from_ui_route_and_look_change(self) -> None:
        skills = ROOT / "skills"
        self.assertIn("run `ui-gate` first", (skills / "ui-route" / "SKILL.md").read_text(encoding="utf-8"))
        look = (skills / "look-change" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`ui-gate` (web-ui pack)", look)
        self.assertIn("never this review", look)
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "web-ui")
            for rel in ("scripts/embedded_files.py", "references/gate-rules.md", "references/gate-fixtures.md"):
                self.assertIn(f"{subdir}/ui-gate/{rel}", bundle, host)
            all_bundle = paw_build.build_host_bundle(ROOT, host, "all")
            self.assertEqual(all_bundle.get(f"{subdir}/ui-gate/NOTICE.md"), (SKILL / "NOTICE.md").read_bytes(), host)
            if "hark-skills.json" in all_bundle:
                payload = {s["name"]: s["content"] for s in json.loads(all_bundle["hark-skills.json"])["custom_skills"]}
                self.assertIn((SKILL / "NOTICE.md").read_text(encoding="utf-8"), payload["ui-gate"])
