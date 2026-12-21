"""game-headless-qa skill tests: the Godot gate fails runs Godot reports as exit 0, reads scenes back and canaries linters."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))


def _run_py(script: Path, args: list[str], stdin_data: str = "", cwd: str | None = None,
            env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    base = {k: v for k, v in os.environ.items() if not k.startswith("PAWSTACK_") and k != "CI"}
    base["PYTHONDONTWRITEBYTECODE"] = "1"
    if env:
        base.update(env)
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        input=stdin_data,
        cwd=cwd,
        env=base,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


class TestGodotHeadlessGate(unittest.TestCase):
    """game-headless-qa's Godot gate fails the runs Godot reports as exit 0. Logs are excerpts of real Godot 4.8-stable output;
    a Python stand-in replays them, because no Godot binary runs in this suite."""

    ROOT = _HOOKS_ROOT.parent
    SKILL = _HOOKS_ROOT.parent / "skills" / "game-headless-qa"
    GATE = SKILL / "scripts" / "godot_gate.py"
    SCRIPT_ERROR_LOG = (
        "Godot Engine v4.8.stable.official.6b1d9928d - https://godotengine.org\n\n"
        "SCRIPT ERROR: Cannot call method 'get_name' on a null value.\n"
        "          at: bad (res://script_error.gd:4)\n"
        "PROBE_DONE\n"
    )
    BUILDER_LOG = (
        "ERROR: Node not inside tree. Use look_at_from_position() instead.\n"
        "   at: look_at (scene/3d/node_3d.cpp:1245)\n"
        "LOOK_DONE\n"
    )
    LEAK_LOG = (
        "LEAK_DONE\n"
        "WARNING: 2 ObjectDB instances were leaked at exit (run with `--verbose` for details).\n"
        "   at: cleanup (core/object/object.cpp:2609)\n"
        "ERROR: ObjectDB cleanup found a leaked reference at exit.\n"
        "   at: cleanup (core/object/object.cpp:2610)\n"
        "Leaked instance: Node:27078428144 - Node path: \n"
        "Leaked instance: Node3D:27095205361 - Node path: \n"
        "ERROR: 3 RID allocations of type 'N10RendererRD14TextureStorage7TextureE' were leaked at exit.\n"
    )
    EDITOR_LOG = "\x1b[92m[ DONE ]\x1b[39m \x1b[1mloading_editor_layout\x1b[22m\n"
    OWNER_CHAIN_TSCN = (
        '[gd_scene format=3]\n\n'
        '[node name="Root" type="Node3D" unique_id=1922935765]\n\n'
        '[node name="A" type="Node3D" parent="." unique_id=1218169252]\n'
    )
    FULL_TSCN = OWNER_CHAIN_TSCN + (
        '\n[node name="B" type="Node3D" parent="A" unique_id=11]\n\n'
        '[node name="C" type="MeshInstance3D" parent="A/B" unique_id=12]\n'
    )

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.fake = self.tmp / "fake_godot.py"
        self.fake.write_text(
            "import sys, time\n"
            "log, code = sys.argv[1], int(sys.argv[2])\n"
            "sys.stdout.write(open(log, encoding='utf-8').read()); sys.stdout.flush()\n"
            "if code < 0:\n    time.sleep(60)\n"
            "sys.exit(code)\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def godot(self, log: str, code: int) -> list[str]:
        path = self.tmp / f"log{len(list(self.tmp.iterdir()))}.txt"
        path.write_text(log, encoding="utf-8")
        return [sys.executable, "-B", str(self.fake), str(path), str(code)]

    def gate(self, *args: str) -> tuple[int, dict]:
        r = _run_py(self.GATE, list(args), cwd=str(self.tmp))
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def test_script_error_with_exit_zero_fails_the_run(self) -> None:
        cmd = self.godot(self.SCRIPT_ERROR_LOG, 0)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0, "stand-in must exit 0 like Godot")
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_DONE", "--", *cmd)
        self.assertEqual(code, 1)
        self.assertTrue(any("SCRIPT ERROR" in f for f in v["fails"]), v)
        self.assertEqual(v["script_errors"], ["SCRIPT ERROR: Cannot call method 'get_name' on a null value."])

    def test_builder_error_fails_unless_allowed_and_allowed_lines_stay_visible(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "LOOK_DONE", "--", *self.godot(self.BUILDER_LOG, 0))
        self.assertEqual(code, 1)
        self.assertEqual(len(v["errors"]), 1)
        code, v = self.gate("run", "--timeout", "10", "--marker", "LOOK_DONE", "--allow-error", "look_at_from_position",
                            "--", *self.godot(self.BUILDER_LOG, 0))
        self.assertEqual(code, 0, v)
        self.assertEqual(len(v["allowed"]), 1)

    def test_clean_run_with_marker_passes_and_log_is_written(self) -> None:
        log = self.tmp / "run.log"
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--log", str(log), "--",
                            *self.godot("Godot Engine v4.8\nPROBE_RUN_OK\n", 0))
        self.assertEqual(code, 0, v)
        self.assertIn("PROBE_RUN_OK", log.read_text(encoding="utf-8"))

    def test_hang_is_killed_at_the_timeout_and_fails(self) -> None:
        import time

        start = time.monotonic()
        code, v = self.gate("run", "--timeout", "1", "--marker", "PROBE_RUN_OK", "--", *self.godot("started, never quits\n", -1))
        self.assertLess(time.monotonic() - start, 12)
        self.assertEqual(code, 1)
        self.assertIsNone(v["exit"])
        self.assertTrue(v["fails"][0].startswith("timeout"), v)

    def test_short_marker_is_refused_because_engine_lines_can_contain_it(self) -> None:
        r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "DONE", "--", *self.godot("Import DONE\n", 0)])
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("too short to be unique", r.stderr)

    def test_missing_marker_is_a_vacuous_pass_and_fails(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "doctor: validated", "--",
                            *self.godot(self.EDITOR_LOG, 0))
        self.assertEqual(code, 1)
        self.assertEqual(v["markers_missing"], ["doctor: validated"])
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--",
                            *self.godot("wrapper: expecting PROBE_RUN_OK after scene loads\n", 0))
        self.assertEqual(code, 1, "mentioning the marker in another line must not count as printing it")
        self.assertEqual(v["markers_missing"], ["PROBE_RUN_OK"])
        code, v = self.gate("run", "--timeout", "10", "--marker", "doctor: validated", "--marker-substring", "--",
                            *self.godot("doctor: validated 4 scenes\n", 0))
        self.assertEqual(code, 0, v)

    def test_gdunit_v6_headless_refusal_names_its_cause(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "SUITE_FINISHED", "--", *self.godot("", 103))
        self.assertEqual(code, 1)
        self.assertTrue(any("--ignoreHeadlessMode" in f for f in v["fails"]), v)

    def test_leaks_fail_without_baseline_and_compare_each_count_on_its_own(self) -> None:
        cmd = self.godot(self.LEAK_LOG, 0)
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--", *cmd)
        self.assertEqual(code, 1)
        self.assertEqual(v["leaks"], {"objectdb": 2, "rid": 3, "resources_in_use": 0, "string_names": 0, "leaked_instances": 2, "shutdown_errors": 1})
        self.assertEqual(v["errors"], [], "lines printed while reporting leaks are not script errors")
        base = self.tmp / "base.json"
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--write-leaks", str(base), "--", *cmd)
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--leaks", str(base), "--", *cmd)
        self.assertEqual(code, 0, v)
        lower = json.loads(base.read_text(encoding="utf-8"))
        lower.update(objectdb=1, rid=4)
        base.write_text(json.dumps(lower), encoding="utf-8")
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--leaks", str(base), "--", *cmd)
        self.assertEqual(code, 1)
        self.assertEqual(v["fails"], ["leaks above baseline: objectdb 1 -> 2"])

        sn_base = self.tmp / "sn_base.json"
        sn_one = self.godot("LEAK_DONE\nWARNING: StringName: 1 unclaimed string names at exit.\n", 0)
        sn_many = self.godot("LEAK_DONE\nWARNING: StringName: 500 unclaimed string names at exit.\n", 0)
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--write-leaks", str(sn_base), "--", *sn_one)
        self.assertEqual(code, 0, v)
        self.assertEqual(v["leaks"]["string_names"], 1, v)
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--leaks", str(sn_base), "--", *sn_many)
        self.assertEqual(code, 1, v)
        self.assertEqual(v["leaks"]["string_names"], 500, v)
        self.assertEqual(v["fails"], ["leaks above baseline: string_names 1 -> 500"])

    def test_bad_baseline_and_missing_command_are_input_errors(self) -> None:
        bad = self.tmp / "bad.json"
        bad.write_text('{"objectdb": 1}', encoding="utf-8")
        for args, says in (
            (["--leaks", str(bad), "--", *self.godot("PROBE_RUN_OK\n", 0)], "must hold the keys"),
            ([], "give the command after --"),
            (["--timeout", "0", "--", sys.executable, "-c", "0"], "--timeout must be above 0"),
        ):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", *args])
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(says, r.stderr)
        keys = {"objectdb": 0, "rid": 0, "resources_in_use": 0, "string_names": 0, "leaked_instances": 0, "shutdown_errors": 0}
        for label, value in (("bool", True), ("negative", -1), ("float", 1.0)):
            path = self.tmp / f"bad-{label}.json"
            path.write_text(json.dumps(dict(keys, objectdb=value)), encoding="utf-8")
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", "--leaks", str(path), "--",
                                    *self.godot("PROBE_RUN_OK\n", 0)])
            self.assertEqual(r.returncode, 2, (label, r.stdout + r.stderr))
            self.assertIn("baseline", r.stderr)

    def test_saved_scene_read_back_catches_the_owner_chain_drop(self) -> None:
        dropped, full = self.tmp / "dropped.tscn", self.tmp / "full.tscn"
        dropped.write_text(self.OWNER_CHAIN_TSCN, encoding="utf-8")
        full.write_text(self.FULL_TSCN, encoding="utf-8")
        code, v = self.gate("tscn", str(dropped), "--expect-nodes", "4", "--require", "A/B/C")
        self.assertEqual(code, 1)
        self.assertEqual(v["fails"], ["2 node(s) saved, expected 4", "missing node path(s): A/B/C"])
        code, v = self.gate("tscn", str(full), "--expect-nodes", "4", "--require", "A/B/C")
        self.assertEqual(code, 0, v)
        self.assertEqual(v["paths"], [".", "A", "A/B", "A/B/C"])
        code, v = self.gate("tscn", str(full), "--max-bytes", "64")
        self.assertEqual(code, 1)
        labeled = self.tmp / "label.tscn"
        labeled.write_text(
            self.OWNER_CHAIN_TSCN
            + 'text = "Header\\n\n'
            + '[node name=\\"C\\" type=\\"MeshInstance3D\\" parent=\\"A/B\\"]\n'
            + '[node name=Fake type=Node parent=.]\n'
            + 'footer"\n',
            encoding="utf-8",
        )
        code, v = self.gate("tscn", str(labeled), "--expect-nodes", "2", "--require", "A/B/C")
        self.assertEqual(code, 1, v)
        self.assertEqual(v["nodes"], 2, v)
        self.assertEqual(v["paths"], [".", "A"], v)
        self.assertEqual(v["fails"], ["missing node path(s): A/B/C"], v)
        multiline = self.tmp / "multiline.tscn"
        multiline.write_text(
            '[gd_scene format=3]\n'
            '[node name="Root" type="Node3D"] ; root comment with ]\n'
            '[node name="A"\n'
            ' type="Node3D" ; inline comment with ]\n'
            ' groups=["enemy", "name=\\"Fake\\""]\n'
            ' parent="."]\n'
            '[node\n'
            ' name="B"\n'
            ' parent="A"] ; trailing comment\n',
            encoding="utf-8",
        )
        code, v = self.gate("tscn", str(multiline), "--expect-nodes", "3", "--require", "A", "--require", "A/B")
        self.assertEqual(code, 0, v)
        self.assertEqual(v["paths"], [".", "A", "A/B"], v)

    def test_scene_read_back_refuses_binary_scenes_and_empty_expectations(self) -> None:
        scn = self.tmp / "x.scn"
        scn.write_bytes(b"RSRC\x00\x01")
        r = _run_py(self.GATE, ["tscn", str(scn), "--expect-nodes", "1"])
        self.assertEqual((r.returncode, "is not a text scene" in r.stderr), (2, True), r.stderr)
        tscn = self.tmp / "x.tscn"
        tscn.write_text(self.FULL_TSCN, encoding="utf-8")
        r = _run_py(self.GATE, ["tscn", str(tscn)])
        self.assertEqual((r.returncode, "checks nothing" in r.stderr), (2, True), r.stderr)

    def test_canary_fails_a_linter_that_passes_a_planted_fault(self) -> None:
        code, v = self.gate("canary", "--timeout", "10", "--expect-exit", "1", "--", *self.godot("bad_test.gd: warning\n", 0))
        self.assertEqual(code, 1)
        self.assertIn("checks nothing", v["fails"][0])
        code, v = self.gate("canary", "--timeout", "10", "--expect-exit", "1", "--", *self.godot("bad_test.gd: error\n", 1))
        self.assertEqual(code, 0, v)

    def test_skill_points_to_the_reference_and_the_reference_names_its_untested_parts(self) -> None:
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/godot.md", body)
        ref = (self.SKILL / "references" / "godot.md").read_text(encoding="utf-8")
        for fact in ("SCRIPT ERROR", "owner", "pack()", "timeout", "103", "--ignoreHeadlessMode", "godot_doctor",
                     "--max-warnings 0", "print_orphan_nodes", "SHA512-SUMS", "Not run here"):
            self.assertIn(fact, ref, fact)

    def test_notice_carries_both_adapted_licences_at_their_commits(self) -> None:
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        for who, sha in (("Copyright 2026 Alex Ermolov", "07eaa1d11e82dc15bfdee1fcda994ec09cb6d965"),
                         ("Copyright (c) 2026 godot-fun", "757f927dce53f4abe0a5cd9ef48da9505b691234")):
            self.assertIn(who, notice)
            self.assertIn(sha, notice)
        self.assertEqual(notice.count("Permission is hereby granted"), 3, "godogen, gai and unreal-5.9-skill")
        third = (self.ROOT / "third_party" / "game-headless-qa-godot-sources.md").read_text(encoding="utf-8")
        for repo in ("htdt/godogen", "godot-fun/gai", "godot-gdunit-labs/gdUnit4", "atelico/gdstyle", "codevogel/godot_doctor"):
            self.assertIn(repo, third)

    def test_canary_requires_the_expected_fault_and_refuses_non_verdict_exits(self) -> None:
        bare = _run_py(self.GATE, ["canary", "--timeout", "10", "--", *self.godot("bad_test.gd: error\n", 1)])
        self.assertEqual(bare.returncode, 2, bare.stdout + bare.stderr)
        self.assertIn("--expect-exit", bare.stderr)
        marker = self.tmp / "blank-diag-should-not-run"
        for blank in ("", "   "):
            b = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-diag", blank, "--",
                                    sys.executable, "-c", f"from pathlib import Path; Path({str(marker)!r}).write_text('ran'); raise SystemExit(1)"])
            self.assertEqual(b.returncode, 2, (blank, b.stdout + b.stderr))
            self.assertFalse(marker.exists(), "blank --expect-diag must fail before launching the command")
            b2 = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--expect-diag", blank, "--",
                                     sys.executable, "-c", f"from pathlib import Path; Path({str(marker)!r}).write_text('ran'); raise SystemExit(1)"])
            self.assertEqual(b2.returncode, 2, (blank, b2.stdout + b2.stderr))
            self.assertFalse(marker.exists(), "blank --expect-diag paired with --expect-exit must still be rejected")
        for code, says in ((103, "gdUnit4 v6 refuses headless mode"), (126, "could not run"), (127, "could not run")):
            r = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--", *self.godot("", code)])
            self.assertEqual(r.returncode, 1, (code, r.stdout + r.stderr))
            v = json.loads(r.stdout)
            self.assertTrue(any(says in f for f in v["fails"]), (code, v))
        ok = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--", *self.godot("bad_test.gd: error\n", 1)])
        self.assertEqual(ok.returncode, 0, ok.stdout)
        usage = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--", sys.executable, "-c", "import sys; sys.exit(2)"])
        self.assertEqual(usage.returncode, 1, usage.stdout + usage.stderr)
        self.assertTrue(any("exit 2" in f and "expected 1" in f for f in json.loads(usage.stdout)["fails"]), usage.stdout)
        fault = "bad_test.gd:1: error: planted fault\n"
        diag = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--expect-diag", "bad_test.gd:1: error", "--",
                                   *self.godot(fault, 1)])
        self.assertEqual(diag.returncode, 0, diag.stdout)
        colored = "bad_test.gd:1: \x1b[31merror\x1b[0m: planted fault\n"
        c_diag = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--expect-diag", "error: planted fault", "--",
                                     *self.godot(colored, 1)])
        self.assertEqual(c_diag.returncode, 0, c_diag.stdout + c_diag.stderr)
        self.assertEqual(json.loads(c_diag.stdout)["tail"], ["bad_test.gd:1: error: planted fault"])
        other = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--expect-diag", "bad_test.gd:1: error", "--",
                                    *self.godot("unknown option --frobnicate\n", 2)])
        self.assertEqual(other.returncode, 1, other.stdout + other.stderr)
        self.assertTrue(any("bad_test.gd:1: error" in f for f in json.loads(other.stdout)["fails"]), other.stdout)
        echo = sys.executable, "-c", "import sys; print('usage: linter bad_test.gd'); sys.exit(2)"
        echoed = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-diag", "bad_test.gd", "--", *echo])
        self.assertEqual(echoed.returncode, 0, "a filename alone can be an argument echoed by a usage error")
        guarded = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--expect-diag", "bad_test.gd:1: error", "--", *echo])
        self.assertEqual(guarded.returncode, 1, guarded.stdout + guarded.stderr)
        if os.name == "posix":
            killed = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--", sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"])
            self.assertEqual(killed.returncode, 1, killed.stdout + killed.stderr)
            self.assertTrue(any("signal" in f for f in json.loads(killed.stdout)["fails"]), killed.stdout)
        import importlib.util
        import io
        spec = importlib.util.spec_from_file_location("godot_gate_canary_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for crash_code in (0xC0000005, 0xC0000409, 0x80000003, 0x40000015):
            buf = io.StringIO()
            with (mock.patch.object(mod, "run_bounded", return_value=(crash_code, fault, True)),
                  contextlib.redirect_stdout(buf)):
                rc = mod.main(["canary", "--timeout", "10", "--expect-diag", "bad_test.gd:1: error", "--", "linter", "bad_test.gd"])
            self.assertEqual(rc, 1, (hex(crash_code), buf.getvalue()))
            cv = json.loads(buf.getvalue())
            self.assertTrue(any("abnormal" in f or "crash" in f for f in cv["fails"]), (hex(crash_code), cv))

    def test_a_clean_parent_that_leaves_stdout_open_fails_both_modes(self) -> None:
        pids = self.tmp / "pids"
        pids.mkdir()
        script = self.tmp / "loner.py"
        script.write_text(
            "import subprocess, sys\n"
            "kw = {'start_new_session': True} if sys.platform != 'win32' else {}\n"
            "subprocess.Popen([sys.executable, '-c', 'import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)', sys.argv[1]],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT, **kw)\n"
            "print('PROBE_RUN_OK', flush=True)\n",
            encoding="utf-8",
        )
        base = self.tmp / "base.json"
        try:
            r = _run_py(self.GATE, ["run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--write-leaks", str(base), "--",
                                    sys.executable, "-B", str(script), str(pids / "run.pid")])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertTrue(any("log ended before" in f or "incomplete" in f for f in v["fails"]), v)
            self.assertFalse(base.exists(), "an incomplete log never writes a leak baseline")
            c = _run_py(self.GATE, ["canary", "--timeout", "10", "--expect-exit", "1", "--",
                                    sys.executable, "-B", str(script), str(pids / "canary.pid")])
            self.assertEqual(c.returncode, 1, c.stdout + c.stderr)
            self.assertTrue(any("log ended before" in f or "incomplete" in f for f in json.loads(c.stdout)["fails"]), c.stdout)
        finally:
            for pidfile in sorted(pids.glob("*.pid")):
                pid = int(pidfile.read_text(encoding="utf-8") or 0)
                if pid:
                    if os.name == "posix":
                        with contextlib.suppress(OSError):
                            os.kill(pid, 9)
                    else:
                        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)

    def test_a_non_detached_child_is_terminated_when_the_drain_stalls(self) -> None:
        if os.name != "posix":
            self.skipTest("process groups are POSIX only")
        import time

        pids = self.tmp / "drain-pids"
        pids.mkdir()
        script = self.tmp / "group_child.py"
        script.write_text(
            "import subprocess, sys\n"
            "subprocess.Popen([sys.executable, '-c', 'import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)', sys.argv[1]],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT)\n"
            "print('PROBE_RUN_OK', flush=True)\n",
            encoding="utf-8",
        )
        try:
            r = _run_py(self.GATE, ["run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--log", str(self.tmp / "stall.log"), "--",
                                    sys.executable, "-B", str(script), str(pids / "child.pid")])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertTrue(any("log ended before" in f for f in v["fails"]), v)
            pid = int((pids / "child.pid").read_text(encoding="utf-8") or 0)
            self.assertTrue(pid, "the child wrote its pid")
            alive = True
            proc_stat = Path(f"/proc/{pid}/stat")
            for _ in range(60):
                try:
                    os.kill(pid, 0)
                except OSError:
                    alive = False
                    break
                if proc_stat.is_file():
                    with contextlib.suppress(OSError):
                        stat_text = proc_stat.read_text(encoding="utf-8", errors="replace")
                        if ")" in stat_text and stat_text.rsplit(")", 1)[1].split()[:1] == ["Z"]:
                            alive = False
                            break
                time.sleep(0.05)
            self.assertFalse(alive, "the gate left the runner's child holding stdout alive after the drain stalled")
        finally:
            for pidfile in sorted(pids.glob("*.pid")):
                pid = int(pidfile.read_text(encoding="utf-8") or 0)
                if pid:
                    with contextlib.suppress(OSError):
                        os.kill(pid, 9)

    def test_windows_stalled_drain_kills_remaining_tree_and_keeps_incomplete_verdict(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("godot_gate_under_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        r_fd, w_fd = os.pipe()
        os.write(w_fd, b"PROBE_RUN_OK\n")

        class FakeProc:
            pid = 9001
            _handle = 777
            stdout = os.fdopen(r_fd, "rb")

            def wait(proc_self, timeout=None):
                return 0

            def kill(proc_self):
                pass

        events = []
        kills = []
        popen_kwargs = {}

        def fake_popen(cmd, **kw):
            events.append("popen")
            popen_kwargs.update(kw)
            return FakeProc()

        def fake_attach(proc):
            events.append(("attach", proc.pid))
            return 12345

        def fake_resume(proc):
            events.append(("resume", proc.pid))

        def fake_kill(proc, job=None):
            events.append(("kill", proc.pid, job))
            kills.append((proc.pid, job))
            with contextlib.suppress(OSError):
                os.close(w_fd)

        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod, "DRAIN_TIMEOUT", 0.1),
                  mock.patch.object(mod.subprocess, "Popen", side_effect=fake_popen),
                  mock.patch.object(mod, "_win_attach_job", side_effect=fake_attach),
                  mock.patch.object(mod, "_win_resume", side_effect=fake_resume),
                  mock.patch.object(mod, "_win_close_job"),
                  mock.patch.object(mod, "_kill_tree", side_effect=fake_kill)):
                code, out, complete = mod.run_bounded(["godot"], 5.0)
            self.assertEqual(popen_kwargs.get("creationflags"), mod.CREATE_SUSPENDED)
            self.assertEqual(events[:3], ["popen", ("attach", 9001), ("resume", 9001)],
                             "Windows child must start suspended and join the job object before resuming")
            self.assertEqual(code, 0)
            self.assertIn("PROBE_RUN_OK", out)
            self.assertFalse(complete, "stalled drain must keep complete=False even if cleanup closes the pipe")
            self.assertEqual(kills, [(9001, 12345)], "Windows stalled drain must terminate the attached job")
        finally:
            with contextlib.suppress(OSError):
                os.close(w_fd)

        r_fd2, w_fd2 = os.pipe()
        resume_kills = []
        closed_jobs = []

        class FakeProc2:
            pid = 9002
            _handle = 888
            stdout = os.fdopen(r_fd2, "rb")

            def kill(proc_self):
                pass

        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod.subprocess, "Popen", return_value=FakeProc2()),
                  mock.patch.object(mod, "_win_attach_job", return_value=54321),
                  mock.patch.object(mod, "_win_resume", side_effect=OSError("resume denied")),
                  mock.patch.object(mod, "_win_close_job", side_effect=lambda j: closed_jobs.append(j)),
                  mock.patch.object(mod, "_kill_tree", side_effect=lambda p, j=None: resume_kills.append((p.pid, j)))):
                with self.assertRaises(SystemExit):
                    mod.run_bounded(["godot"], 5.0)
            self.assertEqual(resume_kills, [(9002, 54321)])
            self.assertEqual(closed_jobs, [54321])
        finally:
            with contextlib.suppress(OSError):
                os.close(r_fd2)
            with contextlib.suppress(OSError):
                os.close(w_fd2)

        r_fd3, w_fd3 = os.pipe()
        attach_kills = []
        resumed = []

        class FakeProc3:
            pid = 9003
            _handle = 999
            stdout = os.fdopen(r_fd3, "rb")

            def kill(proc_self):
                pass

        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod.subprocess, "Popen", return_value=FakeProc3()),
                  mock.patch.object(mod, "_win_attach_job", return_value=None),
                  mock.patch.object(mod, "_win_resume", side_effect=lambda p: resumed.append(p.pid)),
                  mock.patch.object(mod, "_kill_tree", side_effect=lambda p, j=None: attach_kills.append((p.pid, j)))):
                with self.assertRaises(SystemExit):
                    mod.run_bounded(["godot"], 5.0)
            self.assertEqual(resumed, [], "suspended runner must never resume when job attachment fails")
            self.assertEqual(attach_kills, [(9003, None)])
        finally:
            with contextlib.suppress(OSError):
                os.close(r_fd3)
            with contextlib.suppress(OSError):
                os.close(w_fd3)

        # Late EOF arriving after deadline must still fail with timeout even if pump finishes before check.
        import time as _time
        r_fd4, w_fd4 = os.pipe()
        real_sleep = _time.sleep

        class FakeProc4:
            pid = 9004
            stdout = os.fdopen(r_fd4, "rb")

            def wait(proc_self, timeout=None):
                os.write(w_fd4, b"PROBE_RUN_OK\n")
                os.close(w_fd4)
                real_sleep(0.05)
                return 0

            def kill(proc_self):
                pass

        clock = iter([100.0, 102.0, 102.0, 102.0, 102.0])
        late_kills = []
        try:
            with (mock.patch.object(mod, "WINDOWS", False),
                  mock.patch.object(mod.subprocess, "Popen", return_value=FakeProc4()),
                  mock.patch.object(mod, "_kill_tree", side_effect=lambda p, j=None: late_kills.append((p.pid, j))),
                  mock.patch.object(mod.time, "monotonic", side_effect=lambda: next(clock, 102.0))):
                code4, out4, complete4 = mod.run_bounded(["godot"], 1.0)
            self.assertIsNone(code4, "EOF recorded after the command deadline must count as a timeout")
            self.assertIn("PROBE_RUN_OK", out4)
            self.assertTrue(complete4)
            self.assertEqual(late_kills, [(9004, None)], "late EOF past deadline must still terminate remaining group members")
        finally:
            with contextlib.suppress(OSError):
                os.close(w_fd4)

    def test_inherited_output_past_command_timeout_fails_both_modes(self) -> None:
        import time

        script = self.tmp / "late_child.py"
        script.write_text(
            "import subprocess, sys\n"
            "payload = sys.argv[1]\n"
            "code = int(sys.argv[2])\n"
            "subprocess.Popen([sys.executable, '-c', 'import sys, time; time.sleep(2.5); print(sys.argv[1], flush=True)', payload],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT)\n"
            "sys.exit(code)\n",
            encoding="utf-8",
        )
        start = time.monotonic()
        r = _run_py(self.GATE, ["run", "--timeout", "0.6", "--marker", "PROBE_RUN_OK", "--",
                                sys.executable, "-B", str(script), "PROBE_RUN_OK", "0"])
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 4.0, "drain must stop at the command deadline, not wait for late output")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        v = json.loads(r.stdout)
        self.assertIsNone(v["exit"], v)
        self.assertTrue(any(f.startswith("timeout") for f in v["fails"]), v)

        c = _run_py(self.GATE, ["canary", "--timeout", "0.6", "--expect-exit", "1", "--expect-diag", "bad_test.gd:1: error", "--",
                                sys.executable, "-B", str(script), "bad_test.gd:1: error: planted", "1"])
        self.assertEqual(c.returncode, 1, c.stdout + c.stderr)
        cv = json.loads(c.stdout)
        self.assertIsNone(cv["exit"], cv)
        self.assertTrue(any(f.startswith("timeout") for f in cv["fails"]), cv)

    def test_an_unwritable_log_destination_is_bad_input(self) -> None:
        r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", "--log", str(self.tmp / "missing" / "run.log"), "--",
                                *self.godot("PROBE_RUN_OK\n", 0)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("cannot write log", r.stderr)

    def test_log_path_that_aliases_a_baseline_is_refused_before_launch(self) -> None:
        base = self.tmp / "base.json"
        base.write_text("{}", encoding="utf-8")
        for args in (["--log", str(base), "--write-leaks", str(base)],
                     ["--log", str(base), "--leaks", str(base)],
                     ["--log", str(self.tmp / "sub" / ".." / "base.json"), "--leaks", "base.json"]):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", *args, "--", *self.godot("PROBE_RUN_OK\n", 0)],
                        cwd=str(self.tmp))
            self.assertEqual(r.returncode, 2, (args, r.stdout + r.stderr))
            self.assertIn("aliases", r.stderr, args)
        link = self.tmp / "alias.json"
        with contextlib.suppress(OSError):
            os.link(base, link)
        if link.exists():
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", "--log", str(link), "--leaks", str(base), "--",
                                    *self.godot("PROBE_RUN_OK\n", 0)])
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("aliases", r.stderr)

    def test_non_finite_timeouts_are_bad_input(self) -> None:
        for value in ("inf", "nan", "-inf"):
            r = _run_py(self.GATE, ["run", "--timeout", value, "--marker", "PROBE_RUN_OK", "--", *self.godot("PROBE_RUN_OK\n", 0)])
            self.assertEqual(r.returncode, 2, (value, r.stdout + r.stderr))
            c = _run_py(self.GATE, ["canary", "--timeout", value, "--expect-exit", "1", "--", *self.godot("", 1)])
            self.assertEqual(c.returncode, 2, (value, c.stdout + c.stderr))

    def test_windows_kill_path_bounds_taskkill_and_still_kills_the_process(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("godot_gate_under_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        killed = []

        class FakeProc:
            pid = 4242

            def kill(proc_self):
                killed.append(True)

        with mock.patch.object(mod, "WINDOWS", True):
            with mock.patch.object(mod.subprocess, "run", side_effect=subprocess.TimeoutExpired(["taskkill"], 5)):
                mod._kill_tree(FakeProc())
            with mock.patch.object(mod.subprocess, "run", side_effect=OSError("no taskkill")) as raced:
                mod._kill_tree(FakeProc())
            self.assertEqual(raced.call_args.kwargs.get("timeout"), mod.DRAIN_TIMEOUT, "taskkill runs under the cleanup deadline")
            with mock.patch.object(mod.subprocess, "run", return_value=subprocess.CompletedProcess(["taskkill"], 0)):
                mod._kill_tree(FakeProc())
        self.assertEqual(len(killed), 3, "the direct kill fallback always runs on the Windows path")

    def test_failed_run_leaves_an_existing_leak_baseline_unchanged(self) -> None:
        base = self.tmp / "base.json"
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--write-leaks", str(base), "--",
                            *self.godot("PROBE_RUN_OK\n", 0))
        self.assertEqual(code, 0, v)
        before = base.read_text(encoding="utf-8")
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--write-leaks", str(base), "--",
                            *self.godot("SCRIPT ERROR: Cannot call method 'get_name' on a null value.\n"
                                        "ERROR: 4 ObjectDB instances were leaked at exit.\nPROBE_RUN_OK\n", 0))
        self.assertEqual(code, 1, v)
        self.assertEqual(base.read_text(encoding="utf-8"), before)
        self.assertIn("not written", v["leak_baseline"])

    def test_timeout_returns_bounded_when_a_surviving_child_holds_stdout(self) -> None:
        import time

        pidfile = self.tmp / "grandchild.pid"
        script = self.tmp / "spawner.py"
        script.write_text(
            "import subprocess, sys, time\n"
            "kw = {'start_new_session': True} if sys.platform != 'win32' else {}\n"
            "subprocess.Popen([sys.executable, '-c', 'import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)', sys.argv[1]],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT, **kw)\n"
            "print('PARTIAL_OUTPUT_LINE', flush=True)\n"
            "time.sleep(60)\n",
            encoding="utf-8",
        )
        log = self.tmp / "timeout.log"
        start = time.monotonic()
        r = _run_py(self.GATE, ["run", "--timeout", "1", "--marker", "PROBE_RUN_OK", "--log", str(log), "--",
                                sys.executable, "-B", str(script), str(pidfile)])
        elapsed = time.monotonic() - start
        try:
            self.assertLess(elapsed, 20, "the gate waited for the inherited pipe to close")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertTrue(v["fails"][0].startswith("timeout"), v)
            self.assertIn("PARTIAL_OUTPUT_LINE", log.read_text(encoding="utf-8"))
        finally:
            if pidfile.is_file():
                pid = int(pidfile.read_text(encoding="utf-8") or 0)
                if pid:
                    if os.name == "posix":
                        try:
                            os.kill(pid, 9)
                        except OSError:
                            pass
                    else:
                        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)

    def test_leak_report_without_a_count_fails_and_keeps_its_errors(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--",
                            *self.godot("PROBE_RUN_OK\nWARNING: some RID allocations of unknown type were leaked at exit.\n"
                                        "ERROR: Cannot get path of node as it is not in a scene tree.\n", 0))
        self.assertEqual(code, 1, v)
        self.assertEqual(len(v["leaks_unquantified"]), 1, v)
        self.assertTrue(any("no count" in f for f in v["fails"]), v)
        self.assertEqual(len(v["errors"]), 1, "an ERROR after an uncounted leak line is still an ordinary error")

    def test_malformed_allow_error_pattern_is_bad_input(self) -> None:
        marker = self.tmp / "blank-allow-should-not-run"
        for blank in ("", "   "):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", "--allow-error", blank, "--",
                                    sys.executable, "-c", f"from pathlib import Path; Path({str(marker)!r}).write_text('ran'); print('PROBE_RUN_OK')"])
            self.assertEqual(r.returncode, 2, (blank, r.stdout + r.stderr))
            self.assertIn("allow-error", r.stderr)
            self.assertFalse(marker.exists(), "blank --allow-error must fail before launching the runner")
        for pattern in ("[", "a{999999999999999999}", "(" * 10000, "a{" + "9" * 5000 + "}"):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "PROBE_RUN_OK", "--allow-error", pattern, "--",
                                    *self.godot("PROBE_RUN_OK\n", 0)])
            self.assertEqual(r.returncode, 2, (pattern[:20], r.stdout + r.stderr))
            self.assertIn("allow-error", r.stderr)

    def test_an_unrelated_error_after_a_leak_summary_is_an_ordinary_error(self) -> None:
        head = ("LEAK_DONE\n"
                "WARNING: 2 ObjectDB instances were leaked at exit (run with `--verbose` for details).\n"
                "   at: cleanup (core/object/object.cpp:2609)\n")
        tail = "ERROR: 3 RID allocations of type 'X' were leaked at exit.\n"
        shutdown = self.godot(head + "ERROR: ObjectDB cleanup found a leaked reference at exit.\n" + tail, 0)
        base = self.tmp / "base.json"
        code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--write-leaks", str(base), "--", *shutdown)
        self.assertEqual(code, 0, v)
        self.assertEqual((v["leaks"]["shutdown_errors"], v["errors"]), (1, []), v)
        self.assertEqual(json.loads(base.read_text(encoding="utf-8"))["shutdown_errors"], 1)
        for error in ("ERROR: Cannot get path of node as it is not in a scene tree.\n",
                      "ERROR: Resource leak detected in shader cache.\n",
                      "ERROR: RID allocation failed for texture 'res://x'.\n",
                      "ERROR: Save file leaked at exit.\n",
                      "ERROR: Worker handle still in use at exit.\n",
                      "ERROR: Cleanup failed at exit while checking memory leak.\n",
                      "ERROR: Failed assertion: expected 1 resource still in use at exit\n",
                      "ERROR: Failed assertion: ObjectDB cleanup found a leaked reference at exit.\n",
                      "ERROR: Failed assertion: StringName: 1 unclaimed string names at exit.\n",
                      "USER ERROR: ObjectDB cleanup found a leaked reference at exit.\n"):
            unrelated = self.godot(head + error + tail, 0)
            code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--leaks", str(base), "--", *unrelated)
            self.assertEqual(code, 1, (error, v))
            self.assertEqual(v["leaks"]["shutdown_errors"], 0, (error, v))
            self.assertEqual(len(v["errors"]), 1, (error, v))
            fresh = self.tmp / "fresh.json"
            code, v = self.gate("run", "--timeout", "10", "--marker", "LEAK_DONE", "--write-leaks", str(fresh), "--", *unrelated)
            self.assertEqual(code, 1, (error, v))
            self.assertFalse(fresh.exists(), "an unrelated error prevents baseline creation")

    def test_a_failed_baseline_write_reports_and_keeps_the_previous_file(self) -> None:
        import importlib.util

        r = _run_py(self.GATE, ["run", "--timeout", "10", "--marker", "PROBE_RUN_OK", "--write-leaks",
                                str(self.tmp / "missing" / "base.json"), "--", *self.godot("PROBE_RUN_OK\n", 0)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("cannot write baseline", r.stderr)
        spec = importlib.util.spec_from_file_location("godot_gate_under_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        keep = self.tmp / "keep.json"
        keep.write_text('{"objectdb": 0}\n', encoding="utf-8")
        with mock.patch.object(mod.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                mod.write_baseline(str(keep), {"objectdb": 9})
        self.assertEqual(keep.read_text(encoding="utf-8"), '{"objectdb": 0}\n')
        leftovers = sorted(p.name for p in self.tmp.iterdir() if p.name.startswith("keep.json"))
        self.assertEqual(leftovers, ["keep.json"], "the temporary file is removed on failure")


class TestUnrealHeadlessGate(unittest.TestCase):
    """game-headless-qa's Unreal gate: pin, editors the agent did not start, and runs that exit 0 while broken.
    No Unreal Engine runs here: logs are replayed lines, Build.version and .uproject are stand-ins, editors are stand-in processes."""

    ROOT = _HOOKS_ROOT.parent
    SKILL = _HOOKS_ROOT.parent / "skills" / "game-headless-qa"
    GATE = SKILL / "scripts" / "unreal_gate.py"
    MATERIAL_LOG = (
        "LogInit: Display: Engine is initialized.\n"
        "LogMaterial: Warning: Failed to compile Material for platform PCD3D_ES31, Default Material will be used in game.\n"
        "LogScreenshot: Screenshot taken with size: 1280 x 720\n"
    )
    PYTHON_ERROR_LOG = "LogPython: Error: Traceback (most recent call last):\nLogPython: Error: RuntimeError: boom\n"
    EMPTY_TESTS_LOG = "LogAutomationController: Display: ...Automation Test Queue Empty 0 tests performed.\n"
    TESTS_LOG = (
        "LogAutomationController: Display: Test Completed. Result={Success} Name={A} Path={Game.A}\n"
        "LogAutomationController: Display: Test Completed. Result={Fail} Name={B} Path={Game.B}\n"
        "LogAutomationController: Display: ...Automation Test Queue Empty 2 tests performed.\n"
    )
    UAT_CONFLICT_LOG = "ERROR: UnrealBuildTool failed: ConflictingInstance\nAutomationTool exiting with ExitCode=10 (Error_SDKNotFound)\n"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.fake = self.tmp / "fake_ue.py"
        self.fake.write_text(
            "import sys, time, pathlib\n"
            "log, code = sys.argv[1], int(sys.argv[2])\n"
            "result, target, text = (sys.argv[3:6] + ['-', '-', '-'])[:3]\n"
            "if result != '-':\n    pathlib.Path(result).write_text('{\"ok\": true}', encoding='utf-8')\n"
            "if target != '-':\n"
            "    with pathlib.Path(target).open('a', encoding='utf-8') as fh:\n        fh.write(text)\n"
            "sys.stdout.write(open(log, encoding='utf-8').read()); sys.stdout.flush()\n"
            "if code < 0:\n    time.sleep(60)\n"
            "sys.exit(code)\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def ue(self, log: str, code: int, result: str | None = None, append: tuple[str, str] | None = None) -> list[str]:
        p = self.tmp / f"log{len(list(self.tmp.iterdir()))}.txt"
        p.write_text(log, encoding="utf-8")
        target, text = append if append else ("-", "-")
        return [sys.executable, "-B", str(self.fake), str(p), str(code), result or "-", target, text]

    def gate(self, *args: str) -> tuple[int, dict]:
        r = _run_py(self.GATE, list(args), cwd=str(self.tmp))
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def engine(self, major=5, minor=9, patch=0, cl=60738873) -> str:
        root = self.tmp / "UE"
        (root / "Engine" / "Build").mkdir(parents=True, exist_ok=True)
        (root / "Engine" / "Build" / "Build.version").write_text(json.dumps(
            {"MajorVersion": major, "MinorVersion": minor, "PatchVersion": patch, "Changelist": cl, "BranchName": "++UE5+Release-5.9"}), encoding="utf-8")
        return str(root)

    def project(self, assoc: str = "5.9") -> str:
        p = self.tmp / "Game" / "Game.uproject"
        p.parent.mkdir(exist_ok=True)
        p.write_text(json.dumps({"FileVersion": 3, "EngineAssociation": assoc}), encoding="utf-8")
        return str(p)

    def test_pin_fails_another_version_changelist_or_project_association(self) -> None:
        code, v = self.gate("pin", "--engine", self.engine(), "--expect", "5.9.0", "--changelist", "60738873", "--project", self.project())
        self.assertEqual(code, 0, v)
        code, v = self.gate("pin", "--engine", self.engine(patch=1), "--expect", "5.9.0")
        self.assertEqual((code, len(v["fails"])), (1, 1))
        code, v = self.gate("pin", "--engine", self.engine(), "--expect", "5.9.0", "--changelist", "60351404")
        self.assertIn("changelist 60738873", v["fails"][0])
        code, v = self.gate("pin", "--engine", self.engine(), "--expect", "5.9.0", "--project", self.project("5.8"))
        self.assertIn("asks for engine 5.8", v["fails"][0])
        r = _run_py(self.GATE, ["pin", "--engine", str(self.tmp / "nowhere"), "--expect", "5.9.0"])
        self.assertEqual((r.returncode, "cannot read the engine version" in r.stderr), (2, True), r.stderr)
        for bad_json in ("[]", "123", '"text"'):
            bad_proj = self.tmp / "BadProj.uproject"
            bad_proj.write_text(bad_json, encoding="utf-8")
            rp = _run_py(self.GATE, ["pin", "--engine", self.engine(), "--expect", "5.9.0", "--project", str(bad_proj)])
            self.assertEqual(rp.returncode, 2, (bad_json, rp.stdout + rp.stderr))
            self.assertNotIn("Traceback", rp.stderr)
        bad_eng = self.tmp / "BadUE"
        (bad_eng / "Engine" / "Build").mkdir(parents=True, exist_ok=True)
        (bad_eng / "Engine" / "Build" / "Build.version").write_text("[]", encoding="utf-8")
        re_bad = _run_py(self.GATE, ["pin", "--engine", str(bad_eng), "--expect", "5.9.0"])
        self.assertEqual(re_bad.returncode, 2, re_bad.stdout + re_bad.stderr)
        self.assertNotIn("Traceback", re_bad.stderr)

    def test_material_compile_failure_with_exit_0_and_a_marker_still_fails(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "Screenshot taken with size: 1280 x 720", "--",
                            *self.ue(self.MATERIAL_LOG, 0))
        self.assertEqual(code, 1)
        self.assertTrue(any("Failed to compile Material" in f for f in v["fails"]), v)

    def test_python_error_fails_on_any_non_zero_exit_without_pinning_a_code(self) -> None:
        for exit_code in (1, 127, 255, 4294967295 % 256):
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(self.PYTHON_ERROR_LOG, exit_code))
            self.assertEqual(code, 1)
            self.assertIn(f"exit {exit_code}", v["fails"][0])
            self.assertIn("Python script raised", v["fails"][0])

    def test_result_file_must_be_written_by_this_run(self) -> None:
        out = self.tmp / "result.json"
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(out), "--", *self.ue("LogInit: done\n", 0, str(out)))
        self.assertEqual(code, 0, v)
        os.utime(out, (time.time() - 3600, time.time() - 3600))
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(out), "--", *self.ue("LogInit: done\n", 0))
        self.assertEqual(code, 1)
        self.assertIn("older than this run", v["fails"][0])
        out.unlink()
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(out), "--", *self.ue("LogInit: done\n", 0))
        self.assertIn("missing or empty", v["fails"][0])
        res_dir = self.tmp / "result_dir"
        res_dir.mkdir()
        ran_flag = self.tmp / "should_not_run.txt"
        r_dir = _run_py(self.GATE, ["run", "--timeout", "10", "--result-file", str(res_dir), "--",
                                    sys.executable, "-c", f"from pathlib import Path; Path({str(ran_flag)!r}).write_text('ran')"])
        self.assertEqual(r_dir.returncode, 2, r_dir.stdout + r_dir.stderr)
        self.assertFalse(ran_flag.exists(), "existing non-regular --result-file must be refused before launch")
        created_dir = self.tmp / "created_dir"
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(created_dir), "--",
                            sys.executable, "-c", f"from pathlib import Path; Path({str(created_dir)!r}).mkdir()")
        self.assertEqual(code, 1, v)
        self.assertTrue(any("regular" in f for f in v["fails"]), v)

    def test_empty_and_failed_automation_runs_fail(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(self.EMPTY_TESTS_LOG, 0))
        self.assertEqual(code, 1)
        self.assertIn("0 automation test(s) ran", v["fails"][0])
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(self.TESTS_LOG, 0))
        self.assertEqual((code, v["tests_performed"], v["tests_failed"]), (1, 2, 1))

    def test_build_lock_conflict_is_named_and_uat_exit_code_behind_exit_0_fails(self) -> None:
        code, v = self.gate("run", "--timeout", "10", "--marker", "BUILD SUCCESSFUL", "--", *self.ue(self.UAT_CONFLICT_LOG, 10))
        self.assertEqual(code, 1)
        self.assertIn("UnrealBuildTool", v["fails"][0])
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=25 (Error_Unknown)\n", 0))
        self.assertIn("ExitCode=25", v["fails"][0])

    def test_project_log_is_read_when_redirected_output_is_partial(self) -> None:
        full = self.tmp / "Game.log"
        code, v = self.gate("run", "--timeout", "10", "--marker", "Engine exit requested", "--read-log", str(full), "--",
                            *self.ue("Engine exit requested (reason: -ExecutePythonScript finished)\n", 0, append=(str(full), self.MATERIAL_LOG)))
        self.assertEqual(code, 1)
        self.assertTrue(any("Failed to compile Material" in f for f in v["fails"]), v)
        code, v = self.gate("run", "--timeout", "10", "--marker", "Engine exit requested", "--read-log", str(full), "--",
                            *self.ue("Engine exit requested (reason: -ExecutePythonScript finished)\n", 0))
        self.assertIn("not written by this run", v["fails"][0])
        os.utime(full, (time.time() - 3600, time.time() - 3600))
        code, v = self.gate("run", "--timeout", "10", "--marker", "Engine exit requested", "--read-log", str(full), "--",
                            *self.ue("Engine exit requested (reason: -ExecutePythonScript finished)\n", 0))
        self.assertIn("not written by this run", v["fails"][0])

    def test_hung_editor_is_killed_with_its_children(self) -> None:
        start = time.monotonic()
        code, v = self.gate("run", "--timeout", "1", "--marker", "SCRATCH_JOB_OK", "--", *self.ue("keep-alive on\n", -1))
        self.assertLess(time.monotonic() - start, 12)
        self.assertEqual((code, v["exit"]), (1, None))
        self.assertTrue(v["fails"][0].startswith("timeout"), v)

    def test_min_tests_counts_both_the_quit_form_and_the_test_exit_form(self) -> None:
        test_exit = ("[2026.12.21-07.19.01:446][591]LogAutomationController: Display: Test Completed. Result={Success} Name={R} Path={System.R}\n"
                     "[2026.12.21-07.19.01:449][592]LogAutomationCommandLine: Display: ...Automation Test Queue Empty 1 tests performed.\n")
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(test_exit, 0))
        self.assertEqual((code, v["tests_performed"]), (0, 1), v)
        quit_form = ("LogAutomationCommandLine: Display: Found 1 automation tests based on 'System.Core.Math.RoundToIntHalfToEven'\n"
                     "LogAutomationController: Display: Test Completed. Result={Success} Name={R} Path={System.R}\n"
                     "[2026.12.21-07.18.09:960][593]LogAutomationCommandLine: Display: **** TEST COMPLETE. EXIT CODE: 0 ****\n")
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(quit_form, 0))
        self.assertEqual((code, v["tests_performed"]), (0, 1), v)
        none_found = "LogAutomationCommandLine: Display: Found 0 automation tests based on 'NoSuchTest'\n" \
                     "LogAutomationCommandLine: Display: **** TEST COMPLETE. EXIT CODE: 0 ****\n"
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(none_found, 0))
        self.assertEqual(code, 1)
        self.assertIn("0 automation test(s) ran", v["fails"][0])
        bad_exit = quit_form.replace("EXIT CODE: 0", "EXIT CODE: 1")
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(bad_exit, 0))
        self.assertEqual(code, 1)
        self.assertIn("TEST COMPLETE. EXIT CODE: 1", v["fails"][0])

    def test_short_marker_is_refused_because_engine_lines_can_contain_it(self) -> None:
        r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "done", "--",
                                *self.ue("LogAssetRegistry: The Asset Registry is done with its initial scan\n", 0)])
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("too short to be unique", r.stderr)

    def test_lines_echoed_by_stdout_the_project_log_and_loginit_count_once(self) -> None:
        line = "LogMaterial: Warning: Failed to compile Material for platform PCD3D_SM5, Default Material will be used in game."
        full = self.tmp / "Scratch.log"
        echoed = (f"[2026.12.21-07.10.00:001][  0]{line}\n[2026.12.21-07.10.09:001][ 12]LogInit: Display: {line}\n"
                  "LogPython: Error: Traceback (most recent call last):\n")
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--read-log", str(full), "--",
                            *self.ue(f"{line}\nLogPython: Error: Traceback (most recent call last):\nSCRATCH_JOB_OK\n", 0,
                                     append=(str(full), echoed)))
        self.assertEqual(code, 1)
        self.assertEqual((len(v["material_failures"]), len(v["errors"])), (1, 1), v)

    def test_run_without_a_positive_sign_is_refused(self) -> None:
        r = _run_py(self.GATE, ["run", "--timeout", "5", "--", sys.executable, "-c", "0"])
        self.assertEqual((r.returncode, "checks nothing" in r.stderr), (2, True), r.stderr)

    def test_busy_fails_on_an_editor_someone_else_started_on_this_project(self) -> None:
        proj = self.project()
        code, v = self.gate("busy", "--project", proj)
        self.assertEqual(code, 0, v)
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", proj])
        wrapper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "unreal_gate.py", "run", "--", "UnrealEditor-Cmd", proj])
        scripted = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor-Cmd", proj,
                                     "-ExecutePythonScript=/jobs/check_unreal_gate.py"])
        try:
            time.sleep(0.3)
            code, v = self.gate("busy", "--project", proj)
            self.assertEqual(code, 1)
            self.assertEqual(sorted(e["pid"] for e in v["editors"]), sorted([other.pid, scripted.pid]), v)
            code, v = self.gate("busy", "--project", proj, "--mine", str(other.pid), "--mine", str(scripted.pid))
            self.assertEqual(code, 0, v)
        finally:
            for p in (other, wrapper, scripted):
                p.kill()
                p.wait()

    def test_immediate_retry_needs_a_fresh_result_and_reads_only_new_log_content(self) -> None:
        out = self.tmp / "result.json"
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(out), "--", *self.ue("LogInit: done\n", 0, str(out)))
        self.assertEqual(code, 0, v)
        code, v = self.gate("run", "--timeout", "10", "--result-file", str(out), "--", *self.ue("LogInit: done\n", 0))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("not written by this run" in f for f in v["fails"]), v)
        project_log = self.tmp / "Game.log"
        first = "LogMaterial: Warning: Failed to compile Material for platform PCD3D_SM5, Default Material will be used in game.\n"
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--read-log", str(project_log), "--",
                            *self.ue(first + "SCRATCH_JOB_OK\n", 0, append=(str(project_log), first)))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("Failed to compile Material" in f for f in v["fails"]), v)
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--read-log", str(project_log), "--",
                            *self.ue("SCRATCH_JOB_OK\n", 0, append=(str(project_log), "LogInit: fresh run line\n")))
        self.assertEqual(code, 0, v)
        self.assertEqual(v["material_failures"], [], "the old material error from the previous run is not re-read")
        # F9: a longer in-place rewrite with an early error before old_len must scan the full replacement.
        rewriter = self.tmp / "rewrite_log.py"
        rewriter.write_text(
            "import pathlib, sys\n"
            "p = pathlib.Path(sys.argv[1])\n"
            "with p.open('r+b') as fh:\n"
            "    fh.seek(0)\n"
            "    fh.write(b'LogMaterial: Warning: Failed to compile Material for platform PCD3D_SM5.\\n' + b'LogInit: ok\\n' * 40)\n"
            "    fh.truncate()\n"
            "print('SCRATCH_JOB_OK', flush=True)\n",
            encoding="utf-8",
        )
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--read-log", str(project_log), "--",
                            sys.executable, "-B", str(rewriter), str(project_log))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("Failed to compile Material" in f for f in v["fails"]), v)

    def test_log_path_must_not_alias_an_evidence_path(self) -> None:
        shared = self.tmp / "shared.log"
        shared.write_text("previous\n", encoding="utf-8")
        for args in (["--log", str(shared), "--result-file", str(shared)],
                     ["--log", str(shared), "--read-log", str(shared)],
                     ["--log", str(self.tmp / "sub" / ".." / "shared.log"), "--read-log", "shared.log"]):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "SCRATCH_JOB_OK", *args, "--", *self.ue("SCRATCH_JOB_OK\n", 0)],
                        cwd=str(self.tmp))
            self.assertEqual(r.returncode, 2, (args, r.stdout + r.stderr))
            self.assertIn("aliases", r.stderr, args)
        link = self.tmp / "hard.log"
        with contextlib.suppress(OSError):
            os.link(shared, link)
        if link.exists():
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "SCRATCH_JOB_OK", "--log", str(link), "--result-file", str(shared), "--",
                                    *self.ue("SCRATCH_JOB_OK\n", 0)], cwd=str(self.tmp))
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("aliases", r.stderr)

    def test_timeout_bounds_draining_when_a_detached_child_holds_stdout(self) -> None:
        if os.name != "posix":
            self.skipTest("detached-session partial drain fixture is POSIX only")
        pids = self.tmp / "pids"
        pids.mkdir()
        script = self.tmp / "spawner.py"
        script.write_text(
            "import subprocess, sys\n"
            "subprocess.Popen([sys.executable, '-c', 'import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)', sys.argv[1]],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT, start_new_session=True)\n"
            "print('PARTIAL_UE_LINE', flush=True)\n"
            "import time; time.sleep(60)\n",
            encoding="utf-8",
        )
        log = self.tmp / "hung.log"
        start = time.monotonic()
        try:
            r = _run_py(self.GATE, ["run", "--timeout", "1", "--marker", "SCRATCH_JOB_OK", "--log", str(log), "--",
                                    sys.executable, "-B", str(script), str(pids / "child.pid")], cwd=str(self.tmp))
            self.assertLess(time.monotonic() - start, 20, "the gate waited for the inherited pipe to close")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertTrue(v["fails"][0].startswith("timeout"), v)
            self.assertIn("cleanup did not finish", v["fails"][0], v)
            self.assertFalse(v["output_complete"])
            self.assertIn("PARTIAL_UE_LINE", log.read_text(encoding="utf-8"))
        finally:
            for pidfile in sorted(pids.glob("*.pid")):
                pid = int(pidfile.read_text(encoding="utf-8") or 0)
                if pid:
                    with contextlib.suppress(OSError):
                        os.kill(pid, 9)

    def test_successful_wrapper_with_incomplete_output_fails_and_cleans_up(self) -> None:
        pids = self.tmp / "wrap-pids"
        pids.mkdir()
        script = self.tmp / "wrapper_exit0.py"
        script.write_text(
            "import subprocess, sys\n"
            "subprocess.Popen([sys.executable, '-c', 'import os, pathlib, sys, time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)', sys.argv[1]],\n"
            "                 stdout=sys.stdout, stderr=subprocess.STDOUT)\n"
            "print('SCRATCH_JOB_OK', flush=True)\n",
            encoding="utf-8",
        )
        try:
            r = _run_py(self.GATE, ["run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--",
                                    sys.executable, "-B", str(script), str(pids / "child.pid")], cwd=str(self.tmp))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            v = json.loads(r.stdout)
            self.assertFalse(v["output_complete"], v)
            self.assertTrue(any("incomplete" in f or "closed its output" in f for f in v["fails"]), v)
        finally:
            for pidfile in sorted(pids.glob("*.pid")):
                pid = int(pidfile.read_text(encoding="utf-8") or 0)
                if pid:
                    if os.name == "posix":
                        with contextlib.suppress(OSError):
                            os.kill(pid, 9)
                    else:
                        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, check=False)

    def test_windows_process_tree_timeout_reaches_eof_after_cleanup(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("unreal_gate_win_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        r_fd, w_fd = os.pipe()
        os.write(w_fd, b"PARTIAL_UE_LINE\n")

        class FakeProc:
            pid = 8001
            _handle = 555
            stdout = os.fdopen(r_fd, "rb")

            def wait(proc_self, timeout=None):
                if timeout == 1.0:
                    raise subprocess.TimeoutExpired(["UnrealEditor"], timeout)
                return 1

            def kill(proc_self):
                pass

        kills = []

        def fake_kill(proc, job=None):
            kills.append((proc.pid, job))
            with contextlib.suppress(OSError):
                os.close(w_fd)

        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod, "DRAIN_TIMEOUT", 0.5),
                  mock.patch.object(mod.subprocess, "Popen", return_value=FakeProc()),
                  mock.patch.object(mod, "_win_attach_job", return_value=7777),
                  mock.patch.object(mod, "_win_resume"),
                  mock.patch.object(mod, "_win_close_job"),
                  mock.patch.object(mod, "_kill_tree", side_effect=fake_kill)):
                code, out, complete = mod.run_bounded(["UnrealEditor"], 1.0)
            self.assertIsNone(code)
            self.assertIn("PARTIAL_UE_LINE", out)
            self.assertTrue(complete, "Windows process tree cleanup should close the pipe and reach EOF")
            self.assertEqual(kills, [(8001, 7777)])
        finally:
            with contextlib.suppress(OSError):
                os.close(w_fd)

    def test_earlier_nonzero_uat_and_test_exit_records_are_not_hidden(self) -> None:
        for log, says in (
            ("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=10 (Error_SDKNotFound)\nAutomationTool exiting with ExitCode=0 (Success)\n", "ExitCode=10"),
            ("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=0 (Success)\nAutomationTool exiting with ExitCode=10 (Error_SDKNotFound)\n", "ExitCode=10"),
            ("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=25 (Error_Unknown)\nAutomationTool exiting with ExitCode=10 (Error_SDKNotFound)\nAutomationTool exiting with ExitCode=25 (Error_Unknown)\n", "ExitCode=25"),
        ):
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(log, 0))
            self.assertEqual(code, 1, log)
            self.assertTrue(any(says in f for f in v["fails"]), (says, v))
        mixed = "SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=25 (Error_Unknown)\nAutomationTool exiting with ExitCode=10 (Error_SDKNotFound)\n"
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(mixed, 0))
        joined = " ".join(v["fails"])
        self.assertIn("ExitCode=25", joined)
        self.assertIn("ExitCode=10", joined)
        for log in ("findings\nTEST COMPLETE. EXIT CODE: 2 ****\nTEST COMPLETE. EXIT CODE: 0 ****\n",
                    "findings\nTEST COMPLETE. EXIT CODE: 0 ****\nTEST COMPLETE. EXIT CODE: 2 ****\n"):
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue("SCRATCH_JOB_OK\n" + log, 0))
            self.assertEqual(code, 1, log)
            self.assertTrue(any("TEST COMPLETE. EXIT CODE: 2" in f for f in v["fails"]), v)

    def test_quit_fallback_counts_completed_paths_not_discovered_tests(self) -> None:
        echoed = ("Found 5 automation tests based on 'Game.*'\n"
                  "LogAutomationController: Display: Test Completed. Result={Success} Name={A} Path={Game.A}\n"
                  "LogAutomationController: Display: Test Completed. Result={Success} Name={B} Path={Game.B}\n")
        duplicate_echo = ("[2026.12.21-07.19.01:446][591]LogAutomationController: Display: Test Completed. Result={Success} Name={A} Path={Game.A}\n"
                          "LogInit: Display: LogAutomationController: Display: Test Completed. Result={Success} Name={B} Path={Game.B}\n")
        quit_form = echoed + "**** TEST COMPLETE. EXIT CODE: 0 ****\n"
        full = self.tmp / "Quit.log"
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "4", "--read-log", str(full), "--",
                            *self.ue(quit_form, 0, append=(str(full), duplicate_echo)))
        self.assertEqual(code, 1, v)
        self.assertEqual(v["tests_performed"], 2, "discovery said 5, two distinct tests completed")
        self.assertTrue(any("2 automation test(s) ran, expected at least 4" in f for f in v["fails"]), v)
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "2", "--", *self.ue(quit_form.replace("EXIT CODE: 0", "EXIT CODE: 0"), 0))
        self.assertEqual((code, v["tests_performed"]), (0, 2), v)
        partial = self.tmp / "Partial.log"
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(echoed, 0))
        self.assertEqual(code, 1, v)
        self.assertIsNone(v["tests_performed"])
        self.assertTrue(any("no completion evidence" in f for f in v["fails"]), v)
        # F13: skipped / not-run tests must not count as executed.
        skipped_only = (
            "Found 2 automation tests based on 'Game.*'\n"
            "LogAutomationController: Display: Test Completed. Result={Skipped} Name={A} Path={Game.A}\n"
            "LogAutomationController: Display: Test Completed. Result={NotRun} Name={B} Path={Game.B}\n"
            "**** TEST COMPLETE. EXIT CODE: 0 ****\n"
        )
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(skipped_only, 0))
        self.assertEqual((code, v["tests_performed"]), (1, 0), v)
        mixed_skip = (
            "Found 5 automation tests based on 'Game.*'\n"
            "LogAutomationController: Display: Test Completed. Result={Success} Name={A} Path={Game.A}\n"
            "LogAutomationController: Display: Test Completed. Result={Success} Name={B} Path={Game.B}\n"
            "LogAutomationController: Display: Test Completed. Result={Skipped} Name={C} Path={Game.C}\n"
            "LogAutomationController: Display: Test Completed. Result={NotRun} Name={D} Path={Game.D}\n"
            "LogAutomationController: Display: Test Completed. Result={Skipped} Name={E} Path={Game.E}\n"
            "**** TEST COMPLETE. EXIT CODE: 0 ****\n"
        )
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "3", "--", *self.ue(mixed_skip, 0))
        self.assertEqual((code, v["tests_performed"]), (1, 2), v)
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "2", "--", *self.ue(mixed_skip, 0))
        self.assertEqual((code, v["tests_performed"]), (0, 2), v)

    def test_non_positive_min_tests_is_bad_input(self) -> None:
        for value in ("0", "-3"):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--min-tests", value, "--", *self.ue("LogInit: done\n", 0)])
            self.assertEqual(r.returncode, 2, (value, r.stdout + r.stderr))
            self.assertIn("--min-tests", r.stderr)

    def test_busy_distinguishes_editors_on_another_checkout(self) -> None:
        proj = self.project()
        other_dir = self.tmp / "OtherWorktree"
        other_dir.mkdir()
        other = other_dir / "Game.uproject"
        other.write_text("{}", encoding="utf-8")
        elsewhere = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", str(other)])
        bare = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", "Game.uproject"])
        try:
            time.sleep(0.3)
            code, v = self.gate("busy", "--project", proj)
            self.assertEqual(code, 1, v)
            self.assertEqual(sorted(e["pid"] for e in v["editors"]), [bare.pid], v)
        finally:
            for p in (elsewhere, bare):
                p.kill()
                p.wait()

    def test_busy_handles_spaces_quoted_assignments_and_relative_paths(self) -> None:
        import importlib.util

        spaced_dir = self.tmp / "My Games"
        spaced_dir.mkdir()
        spaced_proj = spaced_dir / "Game.uproject"
        spaced_proj.write_text(json.dumps({"FileVersion": 3, "EngineAssociation": "5.9"}), encoding="utf-8")
        other_dir = self.tmp / "Other Games"
        other_dir.mkdir()
        other_proj = other_dir / "Game.uproject"
        other_proj.write_text("{}", encoding="utf-8")

        p_spaced = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", str(spaced_proj)])
        p_rel_same = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", "My Games/Game.uproject"],
            cwd=str(self.tmp),
        )
        p_rel_other = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", "UnrealEditor", "Other Games/Game.uproject"],
            cwd=str(self.tmp),
        )
        try:
            time.sleep(0.3)
            code, v = self.gate("busy", "--project", str(spaced_proj))
            self.assertEqual(code, 1, v)
            found_pids = sorted(e["pid"] for e in v["editors"])
            self.assertIn(p_spaced.pid, found_pids, v)
            self.assertIn(p_rel_same.pid, found_pids, v)
            if os.name == "posix" and Path("/proc").is_dir():
                self.assertNotIn(p_rel_other.pid, found_pids, v)
        finally:
            for p in (p_spaced, p_rel_same, p_rel_other):
                p.kill()
                p.wait()

        spec = importlib.util.spec_from_file_location("unreal_gate_busy_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # Flattened ps output without quotes (spaces in path) and Windows quoted assignments
        self.assertTrue(mod.opens_project(f"UnrealEditor {spaced_proj} -log", spaced_proj))
        self.assertTrue(mod.opens_project(f'UnrealEditor -project="{spaced_proj}" -log', spaced_proj))
        self.assertTrue(mod.opens_project(f'UnrealEditor "{spaced_proj}" -log', spaced_proj))
        self.assertFalse(mod.opens_project(f'UnrealEditor -project="{other_proj}" -log', spaced_proj))
        # Relative path with unknown cwd -> conservatively busy
        self.assertTrue(mod.opens_project("UnrealEditor Sub/Game.uproject -log", spaced_proj))
        # Relative path with known cwd resolving to target vs other existing project
        self.assertTrue(mod.opens_project("UnrealEditor My Games/Game.uproject", spaced_proj,
                                          argv=["UnrealEditor", "My Games/Game.uproject"], cwd=str(self.tmp)))
        self.assertFalse(mod.opens_project("UnrealEditor Other Games/Game.uproject", spaced_proj,
                                           argv=["UnrealEditor", "Other Games/Game.uproject"], cwd=str(self.tmp)))

    def test_changed_cwd_build_tools_zero_tests_allow_before_dedup_and_log_identity(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("unreal_gate_f18_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # F12: relative path whose cwd changed after launch so cwd/tok no longer exists -> conservatively busy.
        proj = Path(self.project())
        unrelated_cwd = self.tmp / "MovedCwd"
        unrelated_cwd.mkdir()
        self.assertTrue(mod.opens_project("UnrealEditor Projects/Game.uproject", proj,
                                          argv=["UnrealEditor", "Projects/Game.uproject"], cwd=str(unrelated_cwd)))

        # F18: relative build tools resolved against cwd, and sibling engine roots not conflated by substring.
        eng_root = Path(self.engine())
        sib_root = self.tmp / "UE_copy"
        (sib_root / "Engine" / "Build" / "BatchFiles").mkdir(parents=True, exist_ok=True)
        (eng_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool").mkdir(parents=True, exist_ok=True)
        ubt_rel = "Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll"
        (eng_root / ubt_rel).write_text("", encoding="utf-8")
        sib_uat = sib_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.sh"
        sib_uat.write_text("", encoding="utf-8")

        p_rel_ubt = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", "dotnet", ubt_rel],
            cwd=str(eng_root),
        )
        p_sib_uat = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", str(sib_uat), "BuildCookRun",
             f"-project={eng_root / 'Samples' / 'Game.uproject'}"],
        )
        try:
            time.sleep(0.3)
            code, v = self.gate("busy", "--project", str(proj), "--engine", str(eng_root))
            self.assertEqual(code, 1, v)
            build_pids = [b["pid"] for b in v["builds"]]
            self.assertIn(p_rel_ubt.pid, build_pids, v)
            self.assertNotIn(p_sib_uat.pid, build_pids, "sibling engine UE_copy must not match UE by substring or project arg")
        finally:
            for p in (p_rel_ubt, p_sib_uat):
                p.kill()
                p.wait()
        # F23: flattened listing of sibling tool with project/output under selected engine must not match.
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun -project={eng_root / 'Samples' / 'Game.uproject'}", eng_root))
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun {eng_root / 'Samples' / 'Game.uproject'}", eng_root))
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun -archivedirectory {eng_root / 'RunUAT'}", eng_root))
        self.assertFalse(mod.uses_engine(
            f"{eng_root / 'Samples' / 'Game'} {sib_uat} BuildCookRun", eng_root))
        self.assertTrue(mod.uses_engine(
            f"{eng_root / 'Engine' / 'Build' / 'BatchFiles' / 'RunUAT.sh'} BuildCookRun", eng_root))

        # F19: explicit zero-test results fail even when --min-tests is omitted, a later queue is positive, or Found 0 has no footer.
        zero_with_marker = "SCRATCH_JOB_OK\n" + self.EMPTY_TESTS_LOG
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(zero_with_marker, 0))
        self.assertEqual(code, 1, v)
        self.assertEqual(v["tests_performed"], 0, v)
        self.assertTrue(any("0 automation test(s) ran" in f for f in v["fails"]), v)
        zero_then_positive = (
            "SCRATCH_JOB_OK\n"
            "LogAutomationController: Display: ...Automation Test Queue Empty 0 tests performed.\n"
            "LogAutomationController: Display: Test Completed. Result={Success} Name={A} Path={Game.A}\n"
            "LogAutomationController: Display: ...Automation Test Queue Empty 1 tests performed.\n"
        )
        code, v = self.gate("run", "--timeout", "10", "--min-tests", "1", "--", *self.ue(zero_then_positive, 0))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("0 automation test(s) ran" in f for f in v["fails"]), v)
        found_zero_no_footer = (
            "SCRATCH_JOB_OK\n"
            "LogAutomationCommandLine: Display: Found 0 automation tests based on 'Missing'\n"
        )
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(found_zero_no_footer, 0))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("0 automation test(s) ran" in f for f in v["fails"]), v)
        # Non-automation marker-only run (ran is None) still passes.
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue("SCRATCH_JOB_OK\n", 0))
        self.assertEqual((code, v["tests_performed"]), (0, None), v)

        # F20: allow-list must be evaluated before deduplication so a startup allow does not mask a later failure.
        dup_err_log = (
            "[2026.12.21-07.00.01:000][  0]LogFoo: Error: Something failed\n"
            "[2026.12.21-07.05.00:000][500]LogFoo: Error: Something failed\n"
            "SCRATCH_JOB_OK\n"
        )
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK",
                            "--allow-error", r"\[  0\]LogFoo", "--", *self.ue(dup_err_log, 0))
        self.assertEqual(code, 1, v)
        self.assertEqual(len(v["allowed"]), 1, v)
        self.assertEqual(len(v["errors"]), 1, v)

        # F21 & F24: --read-log and --result-file must not alias each other (pre- or post-launch).
        same_ev = self.tmp / "ev.log"
        same_ev.write_text("old\n", encoding="utf-8")
        r_alias = _run_py(self.GATE, ["run", "--timeout", "5", "--read-log", str(same_ev), "--result-file", str(same_ev), "--",
                                      *self.ue("LogInit: ok\n", 0)], cwd=str(self.tmp))
        self.assertEqual(r_alias.returncode, 2, r_alias.stdout + r_alias.stderr)
        self.assertIn("aliases", r_alias.stderr)
        probe_src = self.tmp / "hl_probe_src"
        probe_dst = self.tmp / "hl_probe_dst"
        probe_src.write_text("x", encoding="utf-8")
        hardlink_ok = False
        with contextlib.suppress(OSError):
            os.link(probe_src, probe_dst)
            hardlink_ok = probe_dst.exists()
        if hardlink_ok:
            post_log = self.tmp / "post_run.log"
            post_res = self.tmp / "post_result.json"
            linker = self.tmp / "link_evidence.py"
            linker.write_text(
                "import os, pathlib, sys\n"
                "p_log, p_res = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])\n"
                "p_log.write_text('LogInit: ok\\n', encoding='utf-8')\n"
                "os.link(p_log, p_res)\n",
                encoding="utf-8",
            )
            r_post = _run_py(self.GATE, ["run", "--timeout", "5", "--read-log", str(post_log), "--result-file", str(post_res), "--",
                                         sys.executable, "-B", str(linker), str(post_log), str(post_res)], cwd=str(self.tmp))
            self.assertTrue(post_log.is_file(), "child must have run before post-launch alias check")
            self.assertEqual(r_post.returncode, 2, r_post.stdout + r_post.stderr)
            self.assertIn("aliases", r_post.stderr)

        # F25: on a case-insensitive volume, saving --log Out.log must not create a missing --result-file out.log.
        ci_upper = self.tmp / "CaseOut.log"
        ci_lower = self.tmp / "caseout.log"
        import io
        out_buf, err_buf = io.StringIO(), io.StringIO()
        with (mock.patch.object(mod, "_dir_is_case_insensitive", return_value=True),
              contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf)):
            rc_ci = mod.main(["run", "--timeout", "10", "--log", str(ci_upper), "--result-file", str(ci_lower), "--",
                              *self.ue("LogInit: done\n", 0)])
        self.assertEqual(rc_ci, 2, out_buf.getvalue() + err_buf.getvalue())
        self.assertIn("aliases", err_buf.getvalue())
        self.assertFalse(ci_upper.exists(), "saving stdout must not create the aliased log file")
        self.assertFalse(ci_lower.exists(), "saving stdout must not create a missing result file")
        # Nested nonexistent parents with case-only differences must also be refused before writing.
        ci_nested_a = self.tmp / "SubDir" / "CaseOut.log"
        ci_nested_b = self.tmp / "subdir" / "caseout.log"
        out_buf2, err_buf2 = io.StringIO(), io.StringIO()
        with (mock.patch.object(mod, "_dir_is_case_insensitive", return_value=True),
              contextlib.redirect_stdout(out_buf2), contextlib.redirect_stderr(err_buf2)):
            rc_nested = mod.main(["run", "--timeout", "10", "--log", str(ci_nested_a), "--result-file", str(ci_nested_b), "--",
                                  *self.ue("LogInit: done\n", 0)])
        self.assertEqual(rc_nested, 2, out_buf2.getvalue() + err_buf2.getvalue())
        self.assertIn("aliases", err_buf2.getvalue())
        self.assertFalse(ci_nested_a.exists())
        self.assertFalse(ci_nested_b.exists())
        # Probing the real filesystem leaves no stray temp files.
        mod.same_path(str(ci_upper), str(ci_lower))
        self.assertEqual(list(self.tmp.glob(".unreal_gate_case_*")), [])

        # F22: new-inode log replacement whose prefix matches the old log must be scanned in full.
        if os.name == "posix":
            rep_log = self.tmp / "Replace.log"
            prefix = "LogInit: banner\nSCRATCH_JOB_OK\n"
            rep_log.write_text(prefix, encoding="utf-8")
            replacer = self.tmp / "replace_inode.py"
            replacer.write_text(
                "import os, pathlib, sys\n"
                "target = pathlib.Path(sys.argv[1])\n"
                "tmp = target.with_name(target.name + '.new')\n"
                "tmp.write_text('LogInit: banner\\nSCRATCH_JOB_OK\\nLogInit: fresh tail\\n', encoding='utf-8')\n"
                "os.replace(tmp, target)\n",
                encoding="utf-8",
            )
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--read-log", str(rep_log), "--",
                                sys.executable, "-B", str(replacer), str(rep_log))
            self.assertEqual(code, 0, v)

    def test_f23_f26_f27_f28_f29_regressions(self) -> None:
        import argparse
        import importlib.util

        spec = importlib.util.spec_from_file_location("unreal_gate_f26_test", self.GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # F23: quoted project paths with spaces, positional args named RunUAT, and relative tails must not match engine.
        eng_root = Path(self.engine())
        sib_root = self.tmp / "UE_copy"
        sib_uat = sib_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.sh"
        spaced_eng = self.tmp / "Epic Games" / "UE 5.9"
        self.assertFalse(mod.uses_engine(
            f'{sib_uat} BuildCookRun -project="{eng_root / "Samples" / "RunUAT Demo" / "Game.uproject"}"', eng_root))
        self.assertFalse(mod.uses_engine(
            f'{sib_uat} BuildCookRun "{eng_root / "Samples" / "RunUAT Demo" / "Game.uproject"}"', eng_root))
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun {eng_root / 'Samples' / 'RunUAT'}", eng_root))
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun {eng_root / 'Samples' / 'RunUAT'}", eng_root,
            argv=[str(sib_uat), "BuildCookRun", str(eng_root / "Samples" / "RunUAT")]))
        self.assertFalse(mod.uses_engine(
            f"{sib_uat} BuildCookRun {eng_root / 'Samples' / 'Game'} foo/RunUAT.sh", eng_root))
        self.assertTrue(mod.uses_engine(
            f'{spaced_eng / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"} BuildCookRun', spaced_eng))
        self.assertTrue(mod.uses_engine(
            f'dotnet "{spaced_eng / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll"}" -Project=Game.uproject',
            spaced_eng))
        # F30: valueless shell options (e.g. bash -x, sh -eu, --) must not hide RunUAT in argv or flattened form.
        eng_uat = eng_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.sh"
        for argv_case in (
            ["bash", "-x", str(eng_uat), "BuildCookRun"],
            ["sh", "-eu", str(eng_uat), "BuildCookRun"],
            ["bash", "--noprofile", "--norc", "--", str(eng_uat), "BuildCookRun"],
            ["bash", "-euo", "pipefail", str(eng_uat), "BuildCookRun"],
        ):
            self.assertTrue(mod.uses_engine(" ".join(argv_case), eng_root), argv_case)
            self.assertTrue(mod.uses_engine(" ".join(argv_case), eng_root, argv=argv_case), argv_case)
        for neg_argv in (
            ["bash", "-x", str(sib_uat), "BuildCookRun", "-archivedirectory", str(eng_root / "RunUAT")],
            ["bash", "-x", str(sib_uat), "BuildCookRun", str(eng_root / "Samples" / "RunUAT")],
            ["bash", "-x", str(sib_uat), "BuildCookRun", f"-project={eng_root / 'Samples' / 'Game.uproject'}"],
        ):
            self.assertFalse(mod.uses_engine(" ".join(neg_argv), eng_root), neg_argv)
            self.assertFalse(mod.uses_engine(" ".join(neg_argv), eng_root, argv=neg_argv), neg_argv)

        # F26: Windows busy check sets UTF-8 PowerShell output encoding, preserves accented paths, and fails strict decode errors.
        accented_dir = self.tmp / "Café"
        accented_dir.mkdir()
        accented_proj = accented_dir / "Game.uproject"
        accented_proj.write_text("{}", encoding="utf-8")
        seen_cmds: list[list[str]] = []

        def fake_ps_run(cmd, **kwargs):
            seen_cmds.append(list(cmd))
            self.assertFalse(kwargs.get("text", False))
            self.assertIsNone(kwargs.get("encoding"))
            line = f'4242 "C:\\UE\\UnrealEditor.exe" "{accented_proj}" -log\n'.encode("utf-8")
            return subprocess.CompletedProcess(cmd, 0, stdout=line, stderr=b"")

        with (mock.patch.object(mod, "WINDOWS", True),
              mock.patch.object(mod.subprocess, "run", side_effect=fake_ps_run)):
            verdict = mod.cmd_busy(argparse.Namespace(project=str(accented_proj), engine=None, mine=[]))
        self.assertFalse(verdict["ok"], verdict)
        self.assertEqual([e["pid"] for e in verdict["editors"]], [4242], verdict)
        self.assertTrue(seen_cmds and "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false);" in seen_cmds[0][-1], seen_cmds)
        self.assertLess(
            seen_cmds[0][-1].index("[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false);"),
            seen_cmds[0][-1].index("Get-CimInstance"),
            seen_cmds,
        )
        with (mock.patch.object(mod, "WINDOWS", True),
              mock.patch.object(mod.subprocess, "run",
                                return_value=subprocess.CompletedProcess(["powershell"], 0, stdout=b"4242 UnrealEditor Caf\xe9\\Game.uproject\n", stderr=b""))):
            with self.assertRaises(mod.BadInput):
                mod.processes()

        # F27: timestamped/prefixed Fatal error and ERROR lines fail behind exit 0, while allow-list still matches raw line.
        for bad_line in (
            "[2026.12.21-10.00.00:000][  0]Fatal error: [File:RHI.cpp] GPU hung\n",
            "[2026.12.21-10.00.00:000][  0]ERROR: Packaging failed\n",
            "[2026.12.21-10.00.00:000][  0]LogInit: Display: Fatal error: device lost\n",
        ):
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--",
                                *self.ue(bad_line + "SCRATCH_JOB_OK\n", 0))
            self.assertEqual(code, 1, (bad_line, v))
            self.assertTrue(v["errors"], (bad_line, v))
        code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK",
                            "--allow-error", r"\[  0\]Fatal error", "--",
                            *self.ue("[2026.12.21-10.00.00:000][  0]Fatal error: expected\nSCRATCH_JOB_OK\n", 0))
        self.assertEqual(code, 0, v)
        self.assertEqual(len(v["allowed"]), 1, v)

        # F28: KeyboardInterrupt kills the isolated child tree (during wait and startup), waits/drains bounded, closes job handle, and re-raises.
        r_fd, w_fd = os.pipe()
        waits: list[float | None] = []
        kills: list[tuple[int, object]] = []
        closed_jobs: list[object] = []

        class InterruptProc:
            pid = 9001
            _handle = 666
            stdout = os.fdopen(r_fd, "rb")

            def wait(proc_self, timeout=None):
                waits.append(timeout)
                if len(waits) == 1:
                    raise KeyboardInterrupt()
                return -9

        def fake_kill_ki(proc, job=None):
            kills.append((proc.pid, job))
            with contextlib.suppress(OSError):
                os.close(w_fd)

        proc1 = InterruptProc()
        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod, "DRAIN_TIMEOUT", 0.5),
                  mock.patch.object(mod.subprocess, "Popen", return_value=proc1),
                  mock.patch.object(mod, "_win_attach_job", return_value=8888),
                  mock.patch.object(mod, "_win_resume"),
                  mock.patch.object(mod, "_win_close_job", side_effect=closed_jobs.append),
                  mock.patch.object(mod, "_kill_tree", side_effect=fake_kill_ki)):
                with self.assertRaises(KeyboardInterrupt):
                    mod.run_bounded(["UnrealEditor"], 5.0)
            self.assertEqual(kills, [(9001, 8888)])
            self.assertEqual(waits, [5.0, 0.5])
            self.assertEqual(closed_jobs, [8888])
        finally:
            with contextlib.suppress(OSError):
                os.close(w_fd)
            with contextlib.suppress(OSError):
                proc1.stdout.close()

        # F28 startup window: KeyboardInterrupt during _win_resume still kills child, waits bounded, and closes job.
        r_fd2, w_fd2 = os.pipe()
        startup_kills: list[tuple[int, object]] = []
        startup_waits: list[float | None] = []
        startup_closed: list[object] = []

        class StartupInterruptProc:
            pid = 9002
            _handle = 667
            stdout = os.fdopen(r_fd2, "rb")

            def wait(proc_self, timeout=None):
                startup_waits.append(timeout)
                return -9

        proc2 = StartupInterruptProc()
        try:
            with (mock.patch.object(mod, "WINDOWS", True),
                  mock.patch.object(mod, "DRAIN_TIMEOUT", 0.5),
                  mock.patch.object(mod.subprocess, "Popen", return_value=proc2),
                  mock.patch.object(mod, "_win_attach_job", return_value=8889),
                  mock.patch.object(mod, "_win_resume", side_effect=KeyboardInterrupt),
                  mock.patch.object(mod, "_win_close_job", side_effect=startup_closed.append),
                  mock.patch.object(mod, "_kill_tree", side_effect=lambda p, j=None: startup_kills.append((p.pid, j)))):
                with self.assertRaises(KeyboardInterrupt):
                    mod.run_bounded(["UnrealEditor"], 5.0)
            self.assertEqual(startup_kills, [(9002, 8889)])
            self.assertEqual(startup_waits, [0.5])
            self.assertEqual(startup_closed, [8889])
        finally:
            with contextlib.suppress(OSError):
                os.close(w_fd2)
            with contextlib.suppress(OSError):
                proc2.stdout.close()

        # F29: negative AutomationTool ExitCode records fail behind an exit-0 wrapper.
        for neg_log, expected in (
            ("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=-1 (Error_Unknown)\n", "ExitCode=-1"),
            ("SCRATCH_JOB_OK\nAutomationTool exiting with ExitCode=-1073741819\nAutomationTool exiting with ExitCode=0 (Success)\n",
             "ExitCode=-1073741819"),
        ):
            code, v = self.gate("run", "--timeout", "10", "--marker", "SCRATCH_JOB_OK", "--", *self.ue(neg_log, 0))
            self.assertEqual(code, 1, (neg_log, v))
            self.assertTrue(any(expected in f for f in v["fails"]), (expected, v))

    def test_malformed_allow_error_pattern_is_bad_input(self) -> None:
        for pattern in ("[", "a{999999999999999999}", "", "   "):
            r = _run_py(self.GATE, ["run", "--timeout", "5", "--marker", "SCRATCH_JOB_OK", "--allow-error", pattern, "--",
                                    *self.ue("SCRATCH_JOB_OK\n", 0)])
            self.assertEqual(r.returncode, 2, (pattern, r.stdout + r.stderr))
            self.assertIn("--allow-error", r.stderr)
        for bad_t in ("inf", "nan", "-inf", "0", "-1"):
            r = _run_py(self.GATE, ["run", "--timeout", bad_t, "--marker", "SCRATCH_JOB_OK", "--", *self.ue("SCRATCH_JOB_OK\n", 0)])
            self.assertEqual(r.returncode, 2, (bad_t, r.stdout + r.stderr))
            self.assertIn("--timeout", r.stderr)

    def test_reference_labels_its_facts_and_skill_points_to_it(self) -> None:
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/unreal.md", body)
        ref = (self.SKILL / "references" / "unreal.md").read_text(encoding="utf-8")
        for needle in ("[observed", "[source", "2026-12-04", "2026-12-21", "61469031", "Failed to compile Material", "-RenderOffScreen",
                       "UnrealEditor-Cmd", "Build.version", "unreal_gate.py busy", "stale", "-TestExit=", "4294967295",
                       "LogAutomationTest: Error: Condition failed", "--read-log", "1 distinct line"):
            self.assertIn(needle, ref, needle)
        self.assertNotIn("MCP server is required", ref)
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 Chong-U Lim", notice)
        self.assertIn("a19e1c71594f2d084d0c20cc92904c7d9f8890d0", notice)
