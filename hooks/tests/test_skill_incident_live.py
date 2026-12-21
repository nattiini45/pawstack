"""incident-live: an open outage keeps a hash-chained append-only timeline and closes only on verified recovery."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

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
        self.run_log("recover", "--signal", "push p95", "--healthy", "< 2 s over 10 min", "--observed", "502s continue",
                     "--verdict", "not-met", "--by", "agent")
        self.assertEqual(self.run_log("close", "--by", "owner").returncode, 2, "recovery not met")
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

    def test_skill_is_on_demand_within_budget_and_splits_from_ops_change(self) -> None:
        packs = paw_build.load_packs(self.ROOT)
        self.assertIn("incident-live", packs["packs"]["ops-and-platform"]["skills"])
        self.assertNotIn("incident-live", packs["manual_only"])
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        fields = paw_build.parse_frontmatter(body, "incident-live")[0]
        self.assertEqual(fields["pack"], "ops-and-platform")
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(body.split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)
        self.assertIn("planned change", fields["description"])
        self.assertIn("`ops-change`", body)
        self.assertIn("scripts/incident_log.py", body)
        self.assertIn("prepared", body)
        ops = (self.ROOT / "skills" / "ops-change" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("incident-live", ops, "ops-change stays as it is")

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
