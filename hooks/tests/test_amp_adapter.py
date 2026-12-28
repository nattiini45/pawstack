"""Regression tests for the native Amp plugin bundle, its Python shim and the plugin's event mapping."""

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

ROOT = Path(__file__).resolve().parents[2]
LINE = "Don't settle for functional when exceptional is an option."

# Loads the compiled index.ts with a stub of Amp's plugin API and replays one scripted list of events.
DRIVER = r"""
import { pathToFileURL } from 'node:url'
const { plugin, root, confirm, events } = JSON.parse(process.argv[2])
const handlers = {}, skills = [], notices = [], confirms = []
const uri = (path) => ({ path, toString: () => 'file://' + path })
const amp = {
  logger: { log() {} },
  system: { workspaceRoot: uri(root) },
  helpers: {
    filePathFromURI: (u) => u.path,
    shellCommandFromToolCall: (e) => e.tool === 'shell_command' ? { command: e.input.command, dir: e.input.workdir } : null,
    filesModifiedByToolCall: (e) => ['edit_file', 'create_file'].includes(e.tool) ? [uri(e.input.path)] : null,
    isPluginUINotAvailableError: (e) => e.message === 'no ui',
  },
  registerSkill: async (s) => { skills.push(s.path) },
  on: (name, handler) => { handlers[name] = handler },
}
const ctx = {
  ui: {
    notify: async (m) => { notices.push(m) },
    confirm: async (o) => { confirms.push(o); if (confirm === 'no-ui') throw new Error('no ui'); return confirm },
  },
  thread: { messages: async () => [{ id: 'M-1' }] },
}
await (await import(pathToFileURL(plugin).href)).default(amp)
const results = []
for (const [name, event] of events) results.push((await handlers[name]({ thread: { id: 'T-1' }, ...event }, ctx)) ?? null)
console.log(JSON.stringify({ skills, notices, confirms, results, handlers: Object.keys(handlers) }))
"""


def _ts_runtime() -> str | None:
    """bun, or a Node.js that runs TypeScript without flags (22.18+)."""
    node = shutil.which("node")
    if node:
        m = re.match(r"v(\d+)\.(\d+)", subprocess.run([node, "--version"], capture_output=True, text=True, check=False).stdout)
        if m and (int(m.group(1)), int(m.group(2))) >= (22, 18):
            return node
    return shutil.which("bun")


class AmpBundleCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.bundle = Path(cls._tmp.name).resolve() / "out" / "amp"
        r = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / "build.py"), "--host", "amp", "--pack", "core", "--out", str(cls.bundle.parent)],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        if r.returncode != 0:
            raise AssertionError(r.stderr)

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        state = self.tmp / "state"
        state.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("PAWSTACK_", "CLAUDE_", "HERMES_")) and k != "CI"}
        self.env |= {"TMPDIR": str(state), "TEMP": str(state), "TMP": str(state)}

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def freeze(self, directory: Path) -> None:
        directory.mkdir(exist_ok=True)
        (self.repo / ".pawstack").mkdir(exist_ok=True)
        (self.repo / ".pawstack" / "freeze").write_text(str(directory), encoding="utf-8")


class TestAmpShim(AmpBundleCase):
    """hooks/shims/amp.py: Amp tool names, patches, compaction and stop handling reach the shared guards."""

    def shim_raw(self, event: str, stdin: str) -> dict:
        r = subprocess.run(
            [sys.executable, "-B", str(self.bundle / "hooks" / "shims" / "amp.py"), event],
            input=stdin, env=self.env, cwd=self.tmp, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def shim(self, event: str, **payload: object) -> dict:
        return self.shim_raw(event, json.dumps({"root": str(self.repo), "cwd": str(self.repo), "session_id": "T-1", **payload}))

    def test_shell_decisions(self) -> None:
        for command, decision, rule in (
            ("git status", "allow", ""),
            ("git add -A", "deny", "E13:stage-by-name"),
            ("git push origin main", "ask", "E14:no-push-default"),
        ):
            with self.subTest(command=command):
                out = self.shim("PreToolUse", tool="shell_command", input={"command": command}, command=command)
                self.assertEqual(out["decision"], decision)
                self.assertIn(rule, out["message"])

    def test_freeze_covers_every_file_a_patch_touches(self) -> None:
        self.freeze(self.repo / "src")
        inside = "*** Begin Patch\n*** Update File: src/a.py\n@@\n-a\n+b\n"
        for extra, decision in (
            ("", "allow"),
            ("*** Add File: docs/b.md\n+x\n", "deny"),
            ("*** Delete File: c.txt\n", "deny"),
            ("*** Move to: ../out.py\n", "deny"),
        ):
            with self.subTest(extra=extra):
                out = self.shim("PreToolUse", tool="apply_patch", input={"patchText": f"{inside}{extra}*** End Patch"})
                self.assertEqual(out["decision"], decision, out)
        self.assertEqual(self.shim("PreToolUse", tool="apply_patch", input={"patchText": "garbled"})["decision"], "deny")

    def test_freeze_covers_large_files_and_in_place_sed(self) -> None:
        self.freeze(self.repo / "src")
        big = {"path": str(self.repo / "big.txt"), "content": "x" * 400_000}
        self.assertEqual(self.shim("PreToolUse", tool="create_file", input=big, files=[big["path"]])["decision"], "deny")
        command = "sed -i s/a/b/ notes.md"
        for name, decision in (("notes.md", "deny"), ("src/notes.md", "warn")):
            out = self.shim("PreToolUse", tool="shell_command", input={"command": command}, command=command, files=[str(self.repo / name)])
            self.assertEqual(out["decision"], decision, name)

    def test_post_tool_notes_gate_edits_only(self) -> None:
        for text, noted in (("threshold = 5\n", True), ("hello\n", False)):
            target = self.repo / "conf.txt"
            target.write_text(text, encoding="utf-8")
            note = self.shim("PostToolUse", tool="create_file", input={"path": str(target), "content": text})["note"]
            self.assertEqual("E20:gate-edit" in note, noted, text)

    def test_rules_load_once_and_again_after_compaction(self) -> None:
        first = self.shim("UserPromptSubmit", prompt="fix the bug", context_id="M-1")["context"]
        self.assertEqual(first.count(LINE), 1)
        self.assertIn("<!-- PAWSTACK:START -->", first)
        self.assertIn(f"PAWSTACK_PLUGIN_ROOT={self.bundle.as_posix()}", first)
        self.assertEqual(self.shim("UserPromptSubmit", prompt="now add tests", context_id="M-1")["context"], "")
        compacted = self.shim("UserPromptSubmit", prompt="continue the work", context_id="M-9")["context"]
        self.assertIn("<!-- PAWSTACK:START -->", compacted)
        self.assertIn("Context was just compacted", compacted)
        self.assertNotIn(LINE, compacted)
        self.assertEqual(self.shim("UserPromptSubmit", prompt="and the docs", context_id="M-9")["context"], "")

    def test_stop_continues_once_and_accepts_an_armed_wake(self) -> None:
        promise = {"last_assistant_message": "I will check back in 3 minutes."}
        reply = self.shim("Stop", prompt="deploy", **promise)["continue"]
        self.assertIn("E18:unarmed-wait-promise", reply)
        self.assertEqual(self.shim("Stop", prompt=reply, **promise), {}, "the follow-up turn must not continue again")
        self.assertEqual(self.shim("Stop", prompt="deploy", session_crons=["amp"], **promise), {})

    def test_failures_are_reported_not_hidden(self) -> None:
        self.assertIn("error", self.shim_raw("PreToolUse", "{not json"))
        self.assertIn("error", self.shim("NoSuchEvent"))


@unittest.skipUnless(_ts_runtime(), "needs bun or Node.js 22.18+ to run index.ts")
class TestAmpPlugin(AmpBundleCase):
    """adapters/amp/files/index.ts: hook replies become the matching Amp event results."""

    PUSH = ("tool.call", {"toolUseID": "u", "tool": "shell_command", "input": {"command": "git push origin main"}})

    def play(self, *events: tuple[str, dict], confirm: object = True, plugin: Path | None = None, **env: str) -> dict:
        driver = self.tmp / "driver.mjs"
        driver.write_text(DRIVER, encoding="utf-8")
        spec = {"plugin": str((plugin or self.bundle) / "index.ts"), "root": str(self.repo), "confirm": confirm, "events": events}
        r = subprocess.run(
            [str(_ts_runtime()), str(driver), json.dumps(spec)],
            env=self.env | env, cwd=self.tmp, capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_registers_exactly_the_selected_skills_and_declared_events(self) -> None:
        out = self.play()
        selected = json.loads((self.bundle / "build-manifest.json").read_text(encoding="utf-8"))["skills"]
        self.assertEqual(out["skills"], sorted(f"skills/{s}" for s in selected))
        manifest = json.loads((ROOT / "adapters" / "amp" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(out["handlers"]), sorted(manifest["hooks"]["events"]))

    def test_deny_rejects_and_ask_follows_the_user(self) -> None:
        deny = ("tool.call", {"toolUseID": "d", "tool": "shell_command", "input": {"command": "git add -A"}})
        out = self.play(deny)
        self.assertEqual(out["results"][0]["action"], "reject-and-continue")
        self.assertIn("E13:stage-by-name", out["results"][0]["message"])
        self.assertEqual(out["confirms"], [])
        for confirm, action in ((True, "allow"), (False, "reject-and-continue"), ("no-ui", "reject-and-continue")):
            with self.subTest(confirm=confirm):
                out = self.play(self.PUSH, confirm=confirm)
                self.assertEqual(out["results"][0]["action"], action)
                self.assertIn("git push origin main", out["confirms"][0]["message"])

    def test_notes_keep_the_original_result(self) -> None:
        shell = {"toolUseID": "s", "tool": "shell_command", "input": {"command": "pytest | tail -1"}, "status": "done"}
        edit = {"toolUseID": "e", "tool": "edit_file", "input": {"path": str(self.repo / "budget.txt"), "new_str": "x"}, "status": "done"}
        quiet = {**shell, "input": {"command": "ls"}, "output": {"output": "ok", "exitCode": 0}}
        out = self.play(
            ("tool.result", {**shell, "output": {"output": "1 failed", "exitCode": 0}}),
            ("tool.result", {**edit, "output": {"diff": "-a\n+x", "lineRange": [1, 1]}}),
            ("tool.result", quiet),
        )["results"]
        self.assertTrue(out[0]["output"]["output"].startswith("1 failed\n[pawstack:E19:pipe-exit-code]"), out[0])
        self.assertEqual(out[0]["output"]["exitCode"], 0)
        self.assertTrue(out[1]["output"]["diff"].startswith("-a\n+x\n[pawstack:E20:gate-edit]"), out[1])
        self.assertEqual(out[1]["output"]["lineRange"], [1, 1])
        self.assertIsNone(out[2])

    def test_agent_end_counts_only_real_wakes(self) -> None:
        def end(tool: dict) -> tuple[str, dict]:
            blocks = [{"type": "tool_use", "id": "x", **tool}, {"type": "text", "text": "I will check back in 3 minutes."}]
            return ("agent.end", {"message": "go", "status": "done", "messages": [{"role": "assistant", "content": blocks}]})

        out = self.play(
            end({"name": "shell_command", "input": {"command": "ls"}}),
            end({"name": "code_exec", "input": {"code": "import { set_schedule } from 'amp'"}}),
        )["results"]
        self.assertEqual((out[0]["action"], out[0]["maxContinuations"]), ("continue", 1))
        self.assertIsNone(out[1])

    def test_missing_guards_are_announced_and_rules_still_load(self) -> None:
        broken = self.tmp / "broken"
        shutil.copytree(self.bundle, broken)
        (broken / "hooks" / "shims" / "amp.py").unlink()
        start = ("agent.start", {"message": "hi", "id": "M-1"})
        out = self.play(start, start, self.PUSH, ("tool.result", {**self.PUSH[1], "status": "done", "output": {"output": "pushed"}}), plugin=broken)
        self.assertIn("did NOT run", out["results"][0]["message"]["content"])
        self.assertIn("<!-- PAWSTACK:START -->", out["results"][0]["message"]["content"])
        self.assertEqual(out["results"][1], {})
        self.assertEqual(out["results"][2], {"action": "allow"})
        self.assertIn("did NOT run", out["results"][3]["output"]["output"])
        self.assertEqual(len(out["notices"]), 1)

    @unittest.skipIf(os.name == "nt", "uses a POSIX shell script as the interpreter")
    def test_a_failed_python_lookup_is_retried(self) -> None:
        # Fails its first run, then behaves as the real interpreter; PATH offers no other Python.
        fake, flag, empty = self.tmp / "flaky-python", self.tmp / "ran-once", self.tmp / "empty"
        empty.mkdir()
        fake.write_text(f'#!/bin/sh\n[ -e "{flag}" ] || {{ : > "{flag}"; exit 1; }}\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
        fake.chmod(0o755)
        deny = ("tool.call", {"toolUseID": "d", "tool": "shell_command", "input": {"command": "git add -A"}})
        out = self.play(deny, deny, PAWSTACK_PYTHON=str(fake), PATH=str(empty))["results"]
        self.assertEqual([r["action"] for r in out], ["allow", "reject-and-continue"])


class TestAmpBundle(AmpBundleCase):
    """Bundle layout: portable for hosted repositories, concrete when installed, honest about its limits."""

    def test_portable_bundle_fits_hosted_plugin_limits(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import build as paw_build
        finally:
            sys.path.pop(0)
        files = paw_build.build_host_bundle(ROOT, "amp", "all")
        self.assertLessEqual(len(files), 500)
        self.assertLessEqual(max(map(len, files.values())), 10 * 1024 * 1024)
        self.assertLessEqual(sum(map(len, files.values())), 25 * 1024 * 1024)

    def test_banner_names_what_amp_cannot_enforce(self) -> None:
        guard = (self.bundle / "skills" / "safety-guard" / "SKILL.md").read_text(encoding="utf-8")
        for text in ("**Not enforced:**", "`Task` itself", "`code_exec`", "MCP servers from Amp settings"):
            self.assertIn(text, guard)

    def test_install_writes_concrete_paths_and_uninstalls(self) -> None:
        env = self.env | {"XDG_CONFIG_HOME": str(self.tmp / "xdg")}
        target = self.tmp / "xdg" / "amp" / "plugins" / "pawstack"

        def install(*args: str) -> str:
            r = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "install.py"), "--host", "amp", *args],
                cwd=str(ROOT), env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout

        install("--pack", "core")
        self.assertTrue((target / "index.ts").is_file())
        rules = (target / "rules.md").read_text(encoding="utf-8")
        self.assertIn(f"{target.as_posix()}/worker.md", rules)
        self.assertNotIn("<PAWSTACK_PLUGIN_ROOT>", rules)
        self.assertIn("missing=0 modified=0", install("--status"))
        install("--uninstall")
        self.assertFalse((target / "index.ts").exists())


if __name__ == "__main__":
    unittest.main()
