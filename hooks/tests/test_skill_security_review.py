"""security-review: routes to the pinned Cloudflare audit without bundling it, with a fallback and a before-ship threat model."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "security-review"
for path in (ROOT / "scripts",):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import build as paw_build
import upstream_refs


class TestSecurityReviewSkill(unittest.TestCase):
    PIN = {"url": "https://github.com/cloudflare/security-audit-skill", "rev": "ff8913ca900023b4b50b7d0db54fb9c321d7d29f",
           "root": "skills/security-audit", "tree": "bf3bd9717224b862e74f370be9d34b163c6e3d67", "licence": "MIT"}
    OMH = ("github.com/rlaope/oh-my-hermes", "9290cd318b44d8c524ce5296f5aa694ff86a38e0")

    def body(self) -> str:
        return (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_on_demand_in_verify_and_qa_and_within_budget(self) -> None:
        data = paw_build.load_packs(ROOT)
        self.assertIn("security-review", data["packs"]["verify-and-qa"]["skills"])
        self.assertNotIn("security-review", data["packs"]["core"]["skills"])
        self.assertNotIn("security-review", data["manual_only"])
        fields = paw_build.parse_frontmatter(self.body(), "security-review")[0]
        self.assertEqual(fields["pack"], "verify-and-qa")
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(self.body().split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)

    def test_upstream_is_pinned_markdown_only_and_never_vendored(self) -> None:
        self.assertEqual(upstream_refs.PINS["security-audit"], self.PIN)
        self.assertFalse(list(SKILL.rglob("*.cjs")))
        size = sum(f.stat().st_size for f in SKILL.rglob("*") if f.is_file())
        self.assertLess(size, 12_000, "the 40 KB upstream skill is linked, not vendored")
        body = self.body()
        coord = self.PIN["url"].removeprefix("https://")
        self.assertIn(f"{coord}@{self.PIN['rev']}", body)
        for f in ("DIFF-REVIEW.md", "ATTACK-CLASSES.md", "THREAT-MODEL.md", "UNIT-REVIEW.md"):
            self.assertIn(f"`{f}`", body)
        self.assertIn("never served or run by pawstack", body)
        self.assertIn("{{UPSTREAM_REFS}} status", body)
        self.assertIn("fallback", body)
        for banned in ("@latest", "npx ", "curl ", "pip install", "npm install"):
            self.assertNotIn(banned, body)
        credit = (ROOT / "third_party" / "cloudflare-security-audit.md").read_text(encoding="utf-8")
        self.assertIn(self.PIN["rev"], credit)
        self.assertIn(f"`{self.PIN['root']}`", credit)

    def test_modes_route_by_request_and_full_audit_needs_an_owner_go(self) -> None:
        body = self.body()
        for mode in ("Diff review", "Guidance", "Before ship", "Full audit"):
            self.assertIn(f"| {mode} |", body)
        self.assertIn("owner go", body)
        self.assertIn("{{TOOL:ask}}", body)
        self.assertIn("`paid-spend`", body)
        self.assertIn("boundary", body)
        self.assertIn("fails without it", body)
        self.assertIn("Guidance answers from the question and relevant existing code without a diff", body)
        self.assertIn("Full audit stops without upstream", body)

    def test_threat_model_names_assets_boundaries_paths_and_the_proving_test(self) -> None:
        ref = (SKILL / "references" / "threat-model.md").read_text(encoding="utf-8")
        for phrase in ("**Assets:**", "**Trust boundaries:**", "**Attack paths:**", "fails when the control is removed",
                       "`unverified`", "never replaced", "No exploit code",
                       "sandbox test results separately", "target-specific deployment evidence"):
            self.assertIn(phrase, ref)
        self.assertIn("references/threat-model.md", self.body())

    def test_notice_carries_both_mit_texts_and_full_pins(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        cloudflare = (ROOT / "third_party" / "cloudflare-security-audit.md").read_text(encoding="utf-8")
        omh = (ROOT / "third_party" / "oh-my-hermes-threat-model.md").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2025-2026 Cloudflare, Inc.", cloudflare)
        self.assertIn("Copyright (c) 2026 oh-my-hermes contributors", omh)
        for text in (cloudflare, omh):
            self.assertIn("Permission is hereby granted", text)
            block = text[text.index("```\n") + 4:text.rindex("```")]
            self.assertIn(block, notice)
        self.assertIn(f"github.com/cloudflare/security-audit-skill at commit {self.PIN['rev']}", notice)
        self.assertIn(f"{self.OMH[0]} at commit {self.OMH[1]}", notice)
        self.assertIn(self.OMH[1], omh)
        for f in SKILL.rglob("*.md"):
            if f.name != "NOTICE.md":
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), f)

    def test_credit_files_ship_beside_the_notices(self) -> None:
        for host in paw_build.HARNESS_IDS:
            if not paw_build.build_host_bundle(ROOT, host, "core").get("THIRD_PARTY.md"):
                continue
            bundle = paw_build.build_host_bundle(ROOT, host, "verify-and-qa")
            for name in ("cloudflare-security-audit.md", "oh-my-hermes-threat-model.md"):
                self.assertEqual(bundle[f"third_party/{name}"], (ROOT / "third_party" / name).read_bytes(), host)

    def test_notice_and_reference_ship_on_every_host(self) -> None:
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            sub = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "verify-and-qa")
            self.assertTrue("scripts/upstream_refs.py" in bundle, host)
            if "hark-skills.json" in bundle:
                payload = json.loads(bundle["hark-skills.json"].decode("utf-8"))
                content = next(s["content"] for s in payload["custom_skills"] if s["name"] == "security-review")
                self.assertIn("Cloudflare, Inc.", content, host)
                self.assertNotRegex(content, r"\{\{[^{}]+\}\}", host)
                continue
            text = bundle[f"{sub}/security-review/SKILL.md"].decode("utf-8")
            self.assertNotRegex(text, r"\{\{[^{}]+\}\}", host)
            self.assertIn("scripts/upstream_refs.py\" status", text, host)
            self.assertIn("Cloudflare, Inc.", bundle[f"{sub}/security-review/NOTICE.md"].decode("utf-8"), host)
            self.assertTrue(f"{sub}/security-review/references/threat-model.md" in bundle, host)
