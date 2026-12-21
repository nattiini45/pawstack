"""hillclimb skill: its sorrycc/skills perf-targets reference, licence notice, credit row and bundle files."""
from __future__ import annotations

import json
import re
import unittest

from test_hooks import _HOOKS_ROOT, _paw_build

ROOT = _HOOKS_ROOT.parent
SKILL = ROOT / "skills" / "hillclimb"
COMMIT = "46dcafce7ec7a8a0ba3524a4647b370661a09465"
CREDIT = "third_party/sorrycc-skills.md"


def canonical() -> str:
    text = (ROOT / CREDIT).read_text(encoding="utf-8")
    start = text.index("```\n") + 4
    return text[start:text.index("```", start)]


class TestHillclimbSkill(unittest.TestCase):
    def test_notice_matches_the_credit_file(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(canonical(), notice)
        self.assertIn(f"github.com/sorrycc/skills at commit {COMMIT}", notice)
        self.assertIn("skills/go-faster", notice)
        head = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("sorrycc/skills (MIT)", head)
        self.assertIn("NOTICE.md in this skill's folder", head)
        for f in SKILL.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".py") and f.name != "NOTICE.md" and "sorrycc" in f.read_text(encoding="utf-8"):
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), str(f))

    def test_credit_file_lists_the_reference(self) -> None:
        credit = (ROOT / CREDIT).read_text(encoding="utf-8")
        self.assertIn("| `skills/hillclimb/references/perf-targets.md`", credit)
        self.assertIn("`skills/go-faster`", credit)
        self.assertNotIn("sorrycc", (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"))

    def test_notice_and_reference_ship_in_every_bundle_and_hark_export(self) -> None:
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "all")
            self.assertEqual(bundle.get(f"{subdir}/hillclimb/NOTICE.md"),
                             (SKILL / "NOTICE.md").read_text(encoding="utf-8-sig").encode("utf-8"), host)
            self.assertEqual(bundle.get(f"{subdir}/hillclimb/references/perf-targets.md"),
                             (SKILL / "references" / "perf-targets.md").read_text(encoding="utf-8-sig").encode("utf-8"), host)
            if "hark-skills.json" in bundle:
                payload = {s["name"]: s for s in json.loads(bundle["hark-skills.json"])["custom_skills"]}
                self.assertIn((SKILL / "NOTICE.md").read_text(encoding="utf-8"), payload["hillclimb"]["content"])
                self.assertIn("references/perf-targets.md", payload["hillclimb"]["files"])
        ref = (SKILL / "references" / "perf-targets.md").read_text(encoding="utf-8")
        skill_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for doc in (ref, skill_text):
            self.assertIn("p99 over combined representative observations per workload", doc)
            self.assertIn("median and spread of run-level p99s for repeatability", doc)

    def test_points_to_perf_targets_without_a_fixed_multiple(self) -> None:
        raw = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        skill = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        self.assertRegex(skill, r"(?m)^\d+\. .*`references/perf-targets\.md`", "a numbered instruction points to the targets")
        ref = (SKILL / "references" / "perf-targets.md").read_text(encoding="utf-8")
        for target in ("p99", "100 ms", "16.7 ms", "CLS < 0.1", "Idle"):
            self.assertIn(target, ref)
        for name, body in (("SKILL.md", skill), ("perf-targets.md", ref)):
            self.assertIsNone(re.search(r"\b\d+(?:\s*[-–]\s*\d+)?\s*[xX×](?!\w)", body), f"{name}: no fixed speed-up multiple; the brief sets the bar")


if __name__ == "__main__":
    unittest.main()
