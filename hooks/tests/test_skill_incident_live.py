"""incident-live: an open outage keeps a hash-chained append-only timeline and closes only on verified recovery."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "incident-live"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build as paw_build


def _run_py(script: Path, args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=30)


class TestIncidentLiveSkill(unittest.TestCase):
    """incident-live: an open outage keeps a hash-chained append-only timeline and closes only on verified recovery."""

    ROOT = ROOT
    SKILL = ROOT / "skills" / "incident-live"
    OMH = ("github.com/rlaope/oh-my-hermes", "9290cd318b44d8c524ce5296f5aa694ff86a38e0")

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.log = self.tmp / "inc.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_log(self, *args: str) -> subprocess.CompletedProcess[str]:
        return _run_py(self.SKILL / "scripts" / "incident_log.py", [*args, "--log", str(self.log)], cwd=str(self.tmp))

    def opened(self) -> None:
        r = self.run_log("open", "--title", "git forge returns 502", "--severity", "SEV2", "--evidence",
                         "502 on every push since 09:58", "--by", "agent", "--commander", "owner")
        self.assertEqual(r.returncode, 0, r.stderr)

    def entries(self) -> list:
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").split("\n") if line]

    def test_open_once_and_severity_changes_append(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("open", "--title", "x", "--severity", "SEV1", "--evidence", "e", "--by", "a",
                                      "--commander", "o").returncode, 2)
        first = self.log.read_text(encoding="utf-8").splitlines()[0]
        r = self.run_log("severity", "--level", "SEV1", "--evidence", "clones fail too", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.log.read_text(encoding="utf-8").splitlines()[0], first)
        levels = [e.get("level") for e in self.entries() if e["kind"] in ("open", "severity")]
        self.assertEqual(levels, ["SEV2", "SEV1"])
        self.assertEqual(self.run_log("severity", "--level", "SEV9", "--evidence", "e", "--by", "a").returncode, 2)

    def test_an_edited_entry_fails_verify_and_blocks_appends(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("add", "observation", "--text", "disk 100% on the forge host", "--by", "agent").returncode, 0)
        self.assertEqual(self.run_log("verify").returncode, 0)
        lines = self.log.read_text(encoding="utf-8").splitlines()
        lines[1] = lines[1].replace("100%", "90%")
        self.log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertEqual(self.run_log("verify").returncode, 1)
        self.assertEqual(self.run_log("add", "decision", "--text", "restart", "--by", "agent").returncode, 1)
        self.log.write_text("\n".join(lines[:1]) + "\n", encoding="utf-8")
        self.assertEqual(self.run_log("verify").returncode, 0, "a truncated tail is still a valid prefix")

    def test_temporary_mitigation_names_its_removal(self) -> None:
        self.opened()
        r = self.run_log("mitigate", "--what", "paused the mirror job", "--where", "forge host", "--kind", "temporary", "--by", "agent")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--removal", r.stderr)
        r = self.run_log("mitigate", "--what", "paused the mirror job", "--where", "forge host", "--kind", "temporary",
                         "--removal", "re-enable after the disk is expanded", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_close_needs_a_met_recovery_after_the_last_change(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("close", "--by", "owner").returncode, 2, "no recovery on record")
        self.run_log("mitigate", "--what", "freed 20 GB of old artifacts", "--where", "forge host", "--kind", "temporary",
                     "--removal", "artifact retention policy restored", "--by", "agent")
        rec_nm = self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s over 10 min", "--observed", "502s continue",
                              "--verdict", "not-met", "--by", "agent")
        self.assertEqual(rec_nm.returncode, 0, rec_nm.stderr)
        close_nm = self.run_log("close", "--by", "owner")
        self.assertEqual(close_nm.returncode, 2, "recovery not met")
        self.assertIn("not-met", close_nm.stderr)
        self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s over 10 min", "--observed", "0.8 s",
                     "--verdict", "met", "--by", "agent")
        self.run_log("add", "action", "--text", "restarted the runner", "--by", "agent")
        self.assertEqual(self.run_log("close", "--by", "owner").returncode, 2, "a change after the recovery read")
        self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s over 10 min", "--observed", "0.9 s",
                     "--verdict", "met", "--by", "agent")
        r = self.run_log("close", "--by", "owner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("artifact retention policy restored", r.stdout)
        self.assertEqual(self.run_log("add", "observation", "--text", "late note", "--by", "agent").returncode, 2)
        self.assertEqual(self.run_log("verify").returncode, 0)
        show = self.run_log("show")
        self.assertEqual(show.returncode, 0)
        self.assertIn("| SEV2 |", show.stdout.replace("`", ""))

    def test_secrets_are_refused_and_never_echoed_and_sends_need_a_result(self) -> None:
        self.opened()
        secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
        r = self.run_log("add", "observation", "--text", f"token {secret} rejected", "--by", "agent")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr + self.log.read_text(encoding="utf-8"))
        self.assertEqual(self.run_log("comms", "--channel", "status page", "--state", "observed", "--text", "Pushes fail",
                                      "--by", "agent").returncode, 2)
        self.assertEqual(self.run_log("comms", "--channel", "status page", "--state", "prepared", "--text",
                                      "Pushes fail; next update 11:00", "--by", "agent").returncode, 0)

    def test_an_append_waits_for_the_log_lock(self) -> None:
        self.opened()
        hold = (
            "import os, sys\n"
            "h = open(sys.argv[1], 'a+b')\n"
            "h.seek(0, 2)\n"
            "if h.tell() == 0:\n    h.write(b'0'); h.flush()\n"
            "if os.name == 'nt':\n"
            "    import msvcrt\n    h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)\n"
            "else:\n"
            "    import fcntl\n    fcntl.flock(h.fileno(), fcntl.LOCK_EX)\n"
            "print('held', flush=True)\n"
            "sys.stdin.readline()\n"
            "if os.name == 'nt':\n"
            "    h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_UNLCK, 1)\n"
            "else:\n"
            "    fcntl.flock(h.fileno(), fcntl.LOCK_UN)\n"
        )
        holder = subprocess.Popen([sys.executable, "-c", hold, str(self.log) + ".lock"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "held")
            writer = subprocess.Popen([sys.executable, "-B", str(SKILL / "scripts" / "incident_log.py"), "add",
                                       "observation", "--text", "waits for the lock", "--by", "agent", "--log", str(self.log)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(0.6)
            self.assertIsNone(writer.poll(), "an append must wait for the log lock")
            holder.stdin.write("\n")
            holder.stdin.flush()
            out, err = writer.communicate(timeout=30)
            self.assertEqual(writer.returncode, 0, err)
        finally:
            holder.stdin.close()
            holder.wait(timeout=30)
        self.assertEqual(self.run_log("verify").returncode, 0)
        self.assertEqual(len(self.entries()), 2)

    def test_unicode_line_separator_survives_appends_and_verify(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("add", "observation", "--text", "latency 120\u2028ms", "--by", "agent").returncode, 0)
        self.assertEqual(self.run_log("add", "action", "--text", "restarted the runner", "--by", "agent").returncode, 0)
        r = self.run_log("verify")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.entries()), 3)
        self.assertIn("\u2028", self.entries()[1]["text"])

    def test_an_unterminated_last_line_is_extended_not_concatenated(self) -> None:
        self.opened()
        raw = self.log.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        self.log.write_bytes(raw[:-1])
        self.assertEqual(self.run_log("verify").returncode, 0, "a missing final newline is still a valid prefix")
        r = self.run_log("add", "observation", "--text", "after the cut", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.run_log("verify").returncode, 0)
        self.assertEqual(len(self.entries()), 2)

    def test_a_corrected_recovery_read_does_not_close_until_read_again(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s", "--observed", "0.5 s",
                                      "--verdict", "met", "--by", "agent").returncode, 0)
        rec = len(self.entries())
        self.assertEqual(self.run_log("add", "decision", "--text", "that reading was taken on the wrong host",
                                      "--corrects", str(rec), "--by", "agent").returncode, 0)
        r = self.run_log("close", "--by", "owner")
        self.assertEqual(r.returncode, 2)
        self.assertIn("corrected", r.stderr)
        self.assertEqual(self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s", "--observed", "0.4 s",
                                      "--verdict", "met", "--by", "agent").returncode, 0)
        self.assertEqual(self.run_log("close", "--by", "owner").returncode, 0)

    def test_blank_recovery_evidence_is_refused(self) -> None:
        self.opened()
        for flag in ("--signal", "--healthy", "--observed"):
            args = {"--signal": "s", "--healthy": "<2 s", "--observed": "0.5 s"}
            args[flag] = "   "
            argv = ["recover"]
            for k, v in args.items():
                argv += [k, v]
            argv += ["--verdict", "met", "--by", "agent"]
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 2, flag)
            self.assertIn(flag.lstrip("-"), r.stderr)
        self.assertEqual(len(self.entries()), 1)

    def test_a_backward_clock_is_refused_before_writing(self) -> None:
        spec = importlib.util.spec_from_file_location("incident_log_under_test", SKILL / "scripts" / "incident_log.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        first = {"seq": 1, "ts": "2999-01-01T00:00:00Z", "by": "agent", "kind": "open", "title": "t", "level": "SEV2",
                 "evidence": "e", "commander": "owner", "prev": "0" * 64}
        first["sha"] = mod.digest(first)
        self.log.write_text(json.dumps(first) + "\n", encoding="utf-8")
        before = self.log.read_bytes()
        r = self.run_log("add", "observation", "--text", "too early", "--by", "agent")
        self.assertEqual(r.returncode, 2)
        self.assertIn("clock", r.stderr.lower())
        self.assertEqual(self.log.read_bytes(), before)
        self.assertEqual(self.run_log("verify").returncode, 0)

    def test_verify_and_show_need_a_non_empty_log(self) -> None:
        self.assertEqual(self.run_log("verify").returncode, 2, "a missing log is not a verified incident")
        self.assertEqual(self.run_log("show").returncode, 2)
        self.log.write_text("", encoding="utf-8")
        self.assertEqual(self.run_log("verify").returncode, 2)
        self.assertEqual(self.run_log("show").returncode, 2)

    def test_open_rejects_an_empty_severity(self) -> None:
        r = self.run_log("open", "--title", "t", "--severity", "", "--evidence", "e", "--commander", "o", "--by", "agent")
        self.assertEqual(r.returncode, 2)
        self.assertFalse(self.log.exists() and self.log.read_text(encoding="utf-8").strip())

    def test_blank_open_details_and_severity_evidence_are_refused(self) -> None:
        cases = [("--title", " "), ("--evidence", "   "), ("--commander", " ")]
        for flag, blank in cases:
            args = {"--title": "t", "--evidence": "e", "--commander": "o"}
            args[flag] = blank
            r = self.run_log("open", *[part for k, v in args.items() for part in (k, v)],
                             "--severity", "SEV2", "--by", "agent")
            self.assertEqual(r.returncode, 2, flag)
            self.assertFalse(self.log.exists() and self.log.read_text(encoding="utf-8").strip(), flag)
        self.opened()
        before = self.log.read_bytes()
        r = self.run_log("severity", "--level", "SEV1", "--evidence", "   ", "--by", "agent")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.log.read_bytes(), before, "a refused severity leaves the timeline unchanged")

    def test_truncated_utf8_is_a_broken_chain_not_a_crash(self) -> None:
        self.opened()
        raw = self.log.read_bytes()
        self.log.write_bytes(raw + b"\xc3")
        for argv in (("verify",), ("add", "observation", "--text", "after the cut", "--by", "agent")):
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 1, argv)
            self.assertIn("chain broken", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.log.read_bytes(), raw + b"\xc3", "a broken log is not appended to")

    def test_a_symlinked_log_shares_the_target_lock(self) -> None:
        self.opened()
        link = self.tmp / "alias.jsonl"
        try:
            link.symlink_to(self.log)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are unavailable here")
        hold = (
            "import os, sys\n"
            "h = open(sys.argv[1], 'a+b')\n"
            "h.seek(0, 2)\n"
            "if h.tell() == 0:\n    h.write(b'0'); h.flush()\n"
            "if os.name == 'nt':\n"
            "    import msvcrt\n    h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)\n"
            "else:\n"
            "    import fcntl\n    fcntl.flock(h.fileno(), fcntl.LOCK_EX)\n"
            "print('held', flush=True)\n"
            "sys.stdin.readline()\n"
            "if os.name == 'nt':\n"
            "    h.seek(0); msvcrt.locking(h.fileno(), msvcrt.LK_UNLCK, 1)\n"
            "else:\n"
            "    fcntl.flock(h.fileno(), fcntl.LOCK_UN)\n"
        )
        holder = subprocess.Popen([sys.executable, "-c", hold, str(self.log) + ".lock"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "held")
            writer = subprocess.Popen([sys.executable, "-B", str(SKILL / "scripts" / "incident_log.py"), "add",
                                       "observation", "--text", "via the symlink", "--by", "agent", "--log", str(link)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(0.6)
            self.assertIsNone(writer.poll(), "a symlinked log must wait for the target lock")
            holder.stdin.write("\n")
            holder.stdin.flush()
            _, err = writer.communicate(timeout=30)
            self.assertEqual(writer.returncode, 0, err)
        finally:
            holder.stdin.close()
            holder.wait(timeout=30)
        self.assertEqual(self.run_log("verify").returncode, 0, "the symlinked append keeps the chain valid")
        self.assertEqual(len(self.entries()), 2)

    def test_hard_linked_log_refuses_writes(self) -> None:
        self.opened()
        alias = self.tmp / "hardlink.jsonl"
        try:
            os.link(self.log, alias)
        except (OSError, NotImplementedError):
            self.skipTest("hard links are unavailable here")
        before = self.log.read_bytes()
        for target in (self.log, alias):
            r = _run_py(self.SKILL / "scripts" / "incident_log.py",
                        ["add", "observation", "--text", "concurrent write", "--by", "agent", "--log", str(target)],
                        cwd=str(self.tmp))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("hard link", r.stderr.lower())
        self.assertEqual(self.log.read_bytes(), before)
        self.assertEqual(self.run_log("verify").returncode, 0)

    def test_blank_add_mitigate_and_comms_details_are_refused(self) -> None:
        self.opened()
        before = self.log.read_bytes()
        bad_calls = [
            ("add", "observation", "--text", "   ", "--by", "agent"),
            ("add", "decision", "--text", "", "--corrects", "1", "--by", "agent"),
            ("mitigate", "--what", "   ", "--where", "forge host", "--kind", "permanent", "--by", "agent"),
            ("mitigate", "--what", "rollback", "--where", "  ", "--kind", "permanent", "--by", "agent"),
            ("comms", "--channel", "  ", "--state", "prepared", "--text", "update", "--by", "agent"),
            ("comms", "--channel", "status", "--state", "prepared", "--text", "   ", "--by", "agent"),
        ]
        for argv in bad_calls:
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 2, argv)
            self.assertEqual(self.log.read_bytes(), before, argv)

    def test_symlink_loop_is_refused_without_traceback(self) -> None:
        a = self.tmp / "loop_a.jsonl"
        b = self.tmp / "loop_b.jsonl"
        try:
            a.symlink_to(b)
            b.symlink_to(a)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are unavailable here")
        r = _run_py(self.SKILL / "scripts" / "incident_log.py", ["verify", "--log", str(a)], cwd=str(self.tmp))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_invalid_unicode_escape_in_stored_record_is_broken_chain(self) -> None:
        self.opened()
        raw = self.log.read_text(encoding="utf-8")
        bad_line = '{"seq": 2, "ts": "2099-01-01T00:00:00Z", "by": "agent", "kind": "observation", "text": "\\ud800", "prev": "0", "sha": "0"}\n'
        self.log.write_text(raw + bad_line, encoding="utf-8")
        for argv in (("verify",), ("add", "observation", "--text", "after", "--by", "agent")):
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 1, argv)
            self.assertIn("chain broken", r.stderr)
            self.assertIn("line 2", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_close_with_unicode_followups_succeeds_on_ascii_stdout(self) -> None:
        self.opened()
        r = self.run_log("mitigate", "--what", "rerouted traffic — primary", "--where", "edge",
                         "--kind", "temporary", "--removal", "restore café route", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_log("recover", "--signal", "5xx", "--healthy", "< 0.1%", "--observed", "0.0%",
                         "--verdict", "met", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        env = dict(os.environ, PYTHONIOENCODING="ascii")
        res = subprocess.run(
            [sys.executable, "-B", str(self.SKILL / "scripts" / "incident_log.py"), "close", "--by", "owner",
             "--log", str(self.log)],
            cwd=str(self.tmp), env=env, capture_output=True, text=True, encoding="ascii", errors="replace", timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertIn("closed after recovery", res.stdout)
        self.assertIn("follow-up", res.stdout)

    def test_corrected_temporary_mitigation_emits_review_required_followup(self) -> None:
        self.opened()
        self.assertEqual(self.run_log("mitigate", "--what", "raised rate limit", "--where", "edge",
                                      "--kind", "temporary", "--removal", "run old-undo-script", "--by", "agent").returncode, 0)
        mit_seq = len(self.entries())
        self.assertEqual(self.run_log("add", "decision", "--text", "old-undo-script is unsafe; use new runbook",
                                      "--corrects", str(mit_seq), "--by", "owner").returncode, 0)
        corr_seq = len(self.entries())
        self.assertEqual(self.run_log("recover", "--signal", "5xx", "--healthy", "< 0.1%", "--observed", "0.0%",
                                      "--verdict", "met", "--by", "agent").returncode, 0)
        r = self.run_log("close", "--by", "owner")
        self.assertEqual(r.returncode, 0, r.stderr)
        close_entry = self.entries()[-1]
        self.assertEqual(close_entry["kind"], "close")
        self.assertEqual(len(close_entry["follow_ups"]), 1)
        fu = close_entry["follow_ups"][0]
        self.assertIn("review required", fu.lower())
        self.assertIn(f"#{mit_seq}", fu)
        self.assertIn(f"#{corr_seq}", fu)
        self.assertNotIn("old-undo-script", fu)
        self.assertIn("review required", r.stdout.lower())
        self.assertNotIn("old-undo-script", r.stdout)

    def test_task_ids_are_not_treated_as_sk_secrets(self) -> None:
        self.opened()
        r = self.run_log("add", "observation", "--text", "tracked under task-0123456789abcdef", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        secret = "sk-" + "fedcba9876543210"
        bad = self.run_log("add", "observation", "--text", f"leaked {secret}", "--by", "agent")
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn(secret, bad.stdout + bad.stderr + self.log.read_text(encoding="utf-8"))

    def test_filesystem_root_log_path_is_refused_without_traceback(self) -> None:
        root_path = Path(self.tmp.anchor)
        r = _run_py(self.SKILL / "scripts" / "incident_log.py", ["verify", "--log", str(root_path)], cwd=str(self.tmp))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("refused", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_invalid_unicode_on_append_is_refused_without_echoing_or_writing(self) -> None:
        import io
        from unittest import mock

        self.opened()
        before = self.log.read_bytes()
        spec = importlib.util.spec_from_file_location("incident_log_under_test", self.SKILL / "scripts" / "incident_log.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        err = io.StringIO()
        with mock.patch.object(sys, "stderr", err):
            code = mod.main(["add", "observation", "--text", "bad\ud800marker", "--by", "agent", "--log", str(self.log)])
        self.assertEqual(code, 2, err.getvalue())
        self.assertIn("refused", err.getvalue())
        self.assertNotIn("bad", err.getvalue())
        self.assertNotIn("marker", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertEqual(self.log.read_bytes(), before)

    def test_secret_in_malformed_cli_args_is_refused_without_echoing(self) -> None:
        self.opened()
        secret = "ghp_" + "Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4J3i2"
        for argv in (
            ("add", "observation", "--text", "note", "--corrects", secret, "--by", "agent"),
            ("add", "observation", "--text", "token:", "supersecretvalue123", "--by", "agent", "--unknown-flag"),
            ("add", "observation", "--text", "token", ":", "exampleValue123", "--by", "agent"),
            ("add", "observation", "--text", "note", "opaqueRawSecret987654", "--by", "agent"),
            (secret,),
        ):
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 2, argv)
            self.assertNotIn(secret, r.stdout + r.stderr)
            self.assertNotIn("supersecretvalue123", r.stdout + r.stderr)
            self.assertNotIn("exampleValue123", r.stdout + r.stderr)
            self.assertNotIn("opaqueRawSecret987654", r.stdout + r.stderr)

    def test_oversized_int_in_stored_record_is_broken_chain_not_traceback(self) -> None:
        self.opened()
        raw = self.log.read_text(encoding="utf-8")
        huge = "9" * 5000
        self.log.write_text(raw + f'{{"seq": {huge}}}\n', encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONINTMAXSTRDIGITS"] = "4300"
        for argv in (("verify",), ("add", "observation", "--text", "after", "--by", "agent")):
            r = subprocess.run(
                [sys.executable, "-B", str(self.SKILL / "scripts" / "incident_log.py"), *argv, "--log", str(self.log)],
                cwd=str(self.tmp), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            self.assertEqual(r.returncode, 1, argv)
            self.assertIn("chain broken", r.stderr)
            if hasattr(sys, "set_int_max_str_digits"):
                self.assertIn("line 2 is not JSON", r.stderr)
            else:
                self.assertIn("line 2", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
        spec = importlib.util.spec_from_file_location("incident_log_read_chain_test", self.SKILL / "scripts" / "incident_log.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with mock.patch.object(mod.json, "loads", side_effect=ValueError("Exceeds the limit (4300 digits)")):
            with self.assertRaises(mod.Broken) as ctx:
                mod.read_chain(self.log)
        self.assertIn("line 1 is not JSON", str(ctx.exception))

    def test_duplicate_json_keys_fail_verify_and_block_appends(self) -> None:
        self.opened()
        raw = self.log.read_text(encoding="utf-8")
        # Construct an entry whose sha matches the last-key-wins dict, with a conflicting duplicate key.
        entry = json.loads(raw.splitlines()[0])
        dup_line = raw.splitlines()[0].replace('"title":', '"title": "fake", "title":', 1)
        self.assertEqual(json.loads(dup_line), entry)
        self.log.write_text(dup_line + "\n", encoding="utf-8")
        before = self.log.read_bytes()
        for argv in (("verify",), ("add", "observation", "--text", "after", "--by", "agent")):
            r = self.run_log(*argv)
            self.assertEqual(r.returncode, 1, argv)
            self.assertIn("chain broken", r.stderr)
            self.assertIn("line 1", r.stderr)
        self.assertEqual(self.log.read_bytes(), before)

    def test_non_regular_log_target_is_refused_without_hanging(self) -> None:
        dir_target = self.tmp / "not_a_file"
        dir_target.mkdir()
        r = _run_py(self.SKILL / "scripts" / "incident_log.py", ["verify", "--log", str(dir_target)], cwd=str(self.tmp))
        self.assertEqual(r.returncode, 2)
        self.assertIn("refused", r.stderr)
        if hasattr(os, "mkfifo"):
            fifo = self.tmp / "pipe.jsonl"
            os.mkfifo(fifo)
            r_fifo = _run_py(self.SKILL / "scripts" / "incident_log.py", ["verify", "--log", str(fifo)], cwd=str(self.tmp))
            self.assertEqual(r_fifo.returncode, 2)
            self.assertIn("refused", r_fifo.stderr)

    def test_show_normalizes_carriage_returns_in_markdown_cells(self) -> None:
        self.opened()
        r = self.run_log("add", "observation", "--text", "line1\r\nline2\rline3\nline4", "--by", "agent")
        self.assertEqual(r.returncode, 0, r.stderr)
        show = self.run_log("show")
        self.assertEqual(show.returncode, 0, show.stderr)
        self.assertNotIn("\r", show.stdout)
        self.assertIn("line1 line2 line3 line4", show.stdout)

    def test_corrected_permanent_mitigation_and_severity_flag_review_required(self) -> None:
        self.opened()
        m_perm = self.run_log("mitigate", "--what", "disabled secondary cache", "--where", "edge",
                              "--kind", "permanent", "--by", "agent")
        self.assertEqual(m_perm.returncode, 0, m_perm.stderr)
        m_uncorr = self.run_log("mitigate", "--what", "upgraded tls config", "--where", "edge",
                                "--kind", "permanent", "--by", "agent")
        self.assertEqual(m_uncorr.returncode, 0, m_uncorr.stderr)
        # Seq 2 is the first permanent mitigation; seq 4 corrects it to temporary.
        c_mit = self.run_log("add", "decision", "--text", "cache disable is temporary, re-enable after patch",
                             "--corrects", "2", "--by", "agent")
        self.assertEqual(c_mit.returncode, 0, c_mit.stderr)
        sev = self.run_log("severity", "--level", "SEV3", "--evidence", "drop in 502s", "--by", "agent")
        self.assertEqual(sev.returncode, 0, sev.stderr)
        # Seq 5 is severity SEV3; seq 6 corrects it.
        c_sev = self.run_log("add", "observation", "--text", "wrong service measured, SEV2 still applies",
                             "--corrects", "5", "--by", "agent")
        self.assertEqual(c_sev.returncode, 0, c_sev.stderr)
        show1 = self.run_log("show")
        self.assertEqual(show1.returncode, 0, show1.stderr)
        self.assertIn("Severity: SEV3 (review required: corrected by #6)", show1.stdout)
        # Logging a new structured severity clears the review-required qualifier.
        sev2 = self.run_log("severity", "--level", "SEV2", "--evidence", "verified live service", "--by", "agent")
        self.assertEqual(sev2.returncode, 0, sev2.stderr)
        show2 = self.run_log("show")
        self.assertEqual(show2.returncode, 0, show2.stderr)
        self.assertIn("Severity: SEV2. Head:", show2.stdout)
        rec = self.run_log("recover", "--signal", "502 rate", "--healthy", "0%", "--observed", "0%",
                           "--verdict", "met", "--by", "agent")
        self.assertEqual(rec.returncode, 0, rec.stderr)
        closed = self.run_log("close", "--by", "owner")
        self.assertEqual(closed.returncode, 0, closed.stderr)
        self.assertIn("disabled secondary cache", closed.stdout)
        self.assertIn("review required", closed.stdout)
        self.assertIn("#4", closed.stdout)
        self.assertNotIn("upgraded tls config", closed.stdout)
        last_entry = json.loads(self.log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(len(last_entry["follow_ups"]), 1)
        self.assertIn("disabled secondary cache", last_entry["follow_ups"][0])
        self.assertIn("review required", last_entry["follow_ups"][0])

    def test_show_releases_lock_before_rendering_output(self) -> None:
        self.opened()
        spec = importlib.util.spec_from_file_location("incident_log_lock_order", self.SKILL / "scripts" / "incident_log.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        events = []
        orig_locked = mod.locked
        orig_show = mod.cmd_show

        import contextlib

        @contextlib.contextmanager
        def tracking_locked(path):
            events.append("lock_enter")
            with orig_locked(path):
                yield
            events.append("lock_exit")

        def tracking_show(entries, head):
            events.append("show")
            return orig_show(entries, head)

        import io

        with (mock.patch.object(mod, "locked", side_effect=tracking_locked),
              mock.patch.object(mod, "cmd_show", side_effect=tracking_show),
              contextlib.redirect_stdout(io.StringIO())):
            code = mod.main(["show", "--log", str(self.log)])
        self.assertEqual(code, 0)
        self.assertEqual(events, ["lock_enter", "lock_exit", "show"])

    def test_skill_is_on_demand_within_budget_and_splits_from_ops_change(self) -> None:
        packs = paw_build.load_packs(self.ROOT)
        self.assertIn("incident-live", packs["packs"]["ops-and-platform"]["skills"])
        self.assertNotIn("incident-live", packs["manual_only"])
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        fields = paw_build.parse_frontmatter(body, "incident-live")[0]
        self.assertNotIn("pack", fields)
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(body.split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)
        self.assertIn("planned change", fields["description"])
        self.assertIn("`ops-change`", body)
        self.assertIn("scripts/incident_log.py", body)
        self.assertIn("prepared", body)
        ops = (self.ROOT / "skills" / "ops-change" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`incident-live` (ops-and-platform pack)", ops, "ops-change routes live outages to incident-live")

    def test_notice_credits_oh_my_hermes_and_ships_everywhere(self) -> None:
        text = (self.ROOT / "third_party" / "oh-my-hermes-incident.md").read_text(encoding="utf-8")
        start = text.index("```\n") + 4
        mit = text[start:text.index("```", start)]
        self.assertIn("Copyright (c) 2026 oh-my-hermes contributors", mit)
        self.assertIn(self.OMH[1], text)
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(mit, notice)
        self.assertIn(f"{self.OMH[0]} at commit {self.OMH[1]}", notice)
        for f in [*self.SKILL.rglob("*.md"), *self.SKILL.rglob("*.py")]:
            if f.name != "NOTICE.md":
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), f)
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(self.ROOT, host)
            sub = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(self.ROOT, host, "ops-and-platform")
            if "hark-skills.json" in bundle:
                payload = json.loads(bundle["hark-skills.json"].decode("utf-8"))
                content = next(s["content"] for s in payload["custom_skills"] if s["name"] == "incident-live")
                self.assertIn("oh-my-hermes contributors", content, host)
                continue
            self.assertTrue(f"{sub}/incident-live/scripts/incident_log.py" in bundle, host)
            self.assertIn("oh-my-hermes contributors", bundle[f"{sub}/incident-live/NOTICE.md"].decode("utf-8"), host)
