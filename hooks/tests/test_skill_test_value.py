"""test-value: judges whether a test earns its place, keeps red-first, credits both sources in every package."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "test-value"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build as paw_build


class TestTestValueSkill(unittest.TestCase):
    PINS = {"github.com/tt-a1i/archify": ("fdca69ddb12499a0f1c9264f1857a8410bf3df49", "archify-test-value.md"),
            "github.com/e2e-inc/e2e": ("ef4aa3a254ea4db9373f9946fc4aa293722d3496", "e2e.md")}

    def body(self) -> str:
        return (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def credit(self, name: str) -> str:
        return (ROOT / "third_party" / name).read_text(encoding="utf-8")

    def mit_text(self) -> str:
        text = self.credit("archify-test-value.md")
        start = text.index("```\n") + 4
        return text[start:text.index("```", start)]

    def test_on_demand_in_verify_and_qa_and_within_budget(self) -> None:
        data = paw_build.load_packs(ROOT)
        self.assertIn("test-value", data["packs"]["verify-and-qa"]["skills"])
        self.assertNotIn("test-value", data["packs"]["core"]["skills"])
        self.assertNotIn("test-value", data["manual_only"])
        fields = paw_build.parse_frontmatter(self.body(), "test-value")[0]
        self.assertEqual(fields["pack"], "verify-and-qa")
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(self.body().split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)

    def test_three_questions_four_moves_protected_classes_and_determinism(self) -> None:
        _, _, body = paw_build.parse_frontmatter(self.body(), "test-value")
        for phrase in ("Which mistake fails it", "Would a valid refactor fail it", "What already catches it"):
            self.assertIn(phrase, body)
        for move in ("**Add**", "**Reuse**", "**Consolidate**", "**Retire**", "**Keep**"):
            self.assertIn(move, body)
        for cls in ("data loss", "auth", "compatibility", "accessibility", "leaks", "recovery"):
            self.assertIn(cls, body)
        self.assertIn("20 times in a row", body)
        self.assertIn("never a fixed sleep", body)
        self.assertIn("Zero selected is not green", body)
        self.assertIn("print only safe error fields", body)
        self.assertIn("contractual rate under controlled load", body)

    def test_agrees_with_red_first_and_tdd(self) -> None:
        body = self.body()
        self.assertIn("fails on the old code", body)
        self.assertIn("`tdd`", body)
        for contradiction in ("no need to fail first", "skip the failing run", "red-first is optional"):
            self.assertNotIn(contradiction, body.lower())
        worker = (ROOT / "core" / "worker.md").read_text(encoding="utf-8")
        self.assertIn("new tests count only after failing first", worker)

    def test_notice_credits_both_sources_at_full_commits(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        mit = self.mit_text()
        self.assertIn("Copyright (c) 2026 tt-a1i", mit)
        self.assertIn("Permission is hereby granted", mit)
        self.assertIn(mit, notice)
        self.assertIn("Copyright 2026 TesterArmy, Inc.", notice)
        self.assertIn("Apache License, Version 2.0", notice)
        for coord, (rev, name) in self.PINS.items():
            self.assertIn(f"{coord} at commit {rev}", notice)
            source = next(line for line in self.credit(name).splitlines() if line.startswith("Source:"))
            self.assertIn(f"`{coord}` at `{rev}`", source, f"{name}: Source line must pair {coord} with {rev}")
        self.assertIn("Apache-2.0", self.credit("e2e.md"))
        for f in SKILL.rglob("*.md"):
            if f.name != "NOTICE.md":
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), f)

    def test_credit_files_ship_beside_the_notices(self) -> None:
        for host in paw_build.HARNESS_IDS:
            if not paw_build.build_host_bundle(ROOT, host, "core").get("THIRD_PARTY.md"):
                continue
            bundle = paw_build.build_host_bundle(ROOT, host, "verify-and-qa")
            for name in ("archify-test-value.md", "e2e.md"):
                self.assertEqual(bundle[f"third_party/{name}"], (ROOT / "third_party" / name).read_bytes(), host)

    def test_notice_ships_with_the_skill_on_every_host(self) -> None:
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            sub = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "verify-and-qa")
            notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
            export = manifest.get("skill_export")
            if export:
                payload = json.loads(bundle[export["file"]].decode("utf-8"))
                entry = next(s for s in payload["custom_skills"] if s["name"] == "test-value")
                self.assertIn(notice, entry["content"], host)
                self.assertIn("references/audit.md", entry["files"], host)
            self.assertTrue(f"{sub}/test-value/SKILL.md" in bundle, host)
            self.assertEqual(bundle[f"{sub}/test-value/NOTICE.md"].decode("utf-8"), notice, host)
            self.assertTrue(f"{sub}/test-value/references/audit.md" in bundle, host)
