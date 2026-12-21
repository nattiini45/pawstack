"""harness-audit: four evidence checklists for an adapter or hook change, on demand, crediting mcode-stack."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "harness-audit"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build as paw_build


class TestHarnessAuditSkill(unittest.TestCase):
    """harness-audit: four evidence checklists for an adapter or hook change, on demand, crediting mcode-stack."""

    ROOT = ROOT
    SKILL = ROOT / "skills" / "harness-audit"
    MCODE = ("github.com/MiniMax-AI/mcode-stack", "0db1b4fb3b6270e173080d87b72c28516b299ddd")
    AREAS = {"Long commands": 8, "Compaction and long sessions": 8, "Context cost": 8, "Orphan cleanup": 6}

    def test_on_demand_within_budget_and_names_pawstack_gates(self) -> None:
        packs = paw_build.load_packs(self.ROOT)
        self.assertIn("harness-audit", packs["packs"]["meta-and-specialized"]["skills"])
        self.assertNotIn("harness-audit", packs["packs"]["core"]["skills"])
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        fields = paw_build.parse_frontmatter(body, "harness-audit")[0]
        self.assertEqual(fields["pack"], "meta-and-specialized")
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(body.split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)
        for gate in ("scripts/check_budgets.py", "scripts/build.py", "install.py", "manifest.json", "references/checklists.md"):
            self.assertIn(gate, body)
        self.assertIn("`unknown`", body)
        self.assertIn("empty scratch target", body)
        self.assertIn("idempotence", body)

    def test_four_checklists_with_numbered_items_and_evidence_column(self) -> None:
        import re

        ref = (self.SKILL / "references" / "checklists.md").read_text(encoding="utf-8")
        for area, minimum in self.AREAS.items():
            self.assertIn(f"## {area}", ref)
            section = ref.split(f"## {area}", 1)[1].split("\n## ", 1)[0]
            items = re.findall(r"^\| \d+ \|", section, re.M)
            self.assertGreaterEqual(len(items), minimum, area)
        self.assertIn("cache", ref)
        self.assertIn("same process", ref)
        self.assertIn("--uninstall", ref)
        self.assertIn("idempotence", ref)
        self.assertNotIn("--allow-removed-skills", ref)

    def test_notice_credits_mcode_stack_mit_only(self) -> None:
        text = (self.ROOT / "third_party" / "mcode-stack-ronny.md").read_text(encoding="utf-8")
        start = text.index("```\n") + 4
        mit = text[start:text.index("```", start)]
        self.assertIn("Copyright (c) 2026 MiniMax Code", mit)
        self.assertIn(self.MCODE[1], text)
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(mit, notice)
        self.assertIn(f"{self.MCODE[0]} at commit {self.MCODE[1]}", notice)
        self.assertIn("CC-BY", notice, "the notice says which mcode-stack parts were not taken")
        for f in self.SKILL.rglob("*.md"):
            if f.name != "NOTICE.md":
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), f)
                self.assertNotIn("eng-practices", f.read_text(encoding="utf-8"), f)

    def test_ships_with_reference_and_notice_on_every_host(self) -> None:
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(self.ROOT, host)
            sub = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(self.ROOT, host, "meta-and-specialized")
            if "hark-skills.json" in bundle:
                payload = json.loads(bundle["hark-skills.json"].decode("utf-8"))
                content = next(s["content"] for s in payload["custom_skills"] if s["name"] == "harness-audit")
                self.assertIn("MiniMax Code", content, host)
                continue
            self.assertTrue(f"{sub}/harness-audit/references/checklists.md" in bundle, host)
            self.assertIn("MiniMax Code", bundle[f"{sub}/harness-audit/NOTICE.md"].decode("utf-8"), host)
