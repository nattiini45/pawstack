"""first-principles skill: its sorrycc/skills notice and credit, pack frontmatter, and the ask-ladder token on every host."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from test_hooks import _HOOKS_ROOT, _paw_build

ROOT = _HOOKS_ROOT.parent
SKILL = ROOT / "skills" / "first-principles"
COMMIT = "46dcafce7ec7a8a0ba3524a4647b370661a09465"
CREDIT = "third_party/sorrycc-skills.md"


def canonical() -> str:
    text = (ROOT / CREDIT).read_text(encoding="utf-8")
    start = text.index("```\n") + 4
    return text[start:text.index("```", start)]


class TestFirstPrinciplesSkill(unittest.TestCase):
    def test_frontmatter_names_the_pack_and_the_skill_is_not_manual_only(self) -> None:
        packs = _paw_build().load_packs(ROOT)
        self.assertIn("first-principles", packs["packs"]["design-and-plan"]["skills"])
        self.assertNotIn("first-principles", packs["manual_only"])
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("---", 2)[1]
        self.assertIn("pack: design-and-plan", front)
        self.assertNotIn("manual_only", front)

    def test_notice_matches_the_credit_file(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(canonical(), notice)
        self.assertIn(f"github.com/sorrycc/skills at commit {COMMIT}", notice)
        self.assertIn("skills/first-principles", notice)
        head = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("sorrycc/skills (MIT)", head)
        self.assertIn("NOTICE.md in this skill's folder", head)
        for f in SKILL.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".py") and f.name != "NOTICE.md" and "sorrycc" in f.read_text(encoding="utf-8"):
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), str(f))

    def test_credit_file_lists_the_adaptation_not_the_repo_third_party(self) -> None:
        credit = (ROOT / CREDIT).read_text(encoding="utf-8")
        self.assertIn("| `skills/first-principles`", credit)
        self.assertIn("| `skills/first-principles` (SKILL.md) | `skills/first-principles` |", credit)
        self.assertNotIn("sorrycc", (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"))

    def test_notice_ships_in_every_bundle_and_hark_export(self) -> None:
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "all")
            self.assertEqual(bundle.get(f"{subdir}/first-principles/NOTICE.md"), (SKILL / "NOTICE.md").read_bytes(), host)
            if "hark-skills.json" in bundle:
                payload = {s["name"]: s["content"] for s in json.loads(bundle["hark-skills.json"])["custom_skills"]}
                self.assertIn((SKILL / "NOTICE.md").read_text(encoding="utf-8"), payload["first-principles"])

    def test_asks_through_the_ask_ladder_on_every_host(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("{{TOOL:ask}}", text)
        for label in ("`observed`", "`tool-reported`", "`inferred`", "`unverified`"):
            self.assertIn(label, text)
        self.assertIn("stays `tool-reported` (not a confirmed fact) until verified by a read or measurement", text)
        self.assertIn("test the best option's key assumption", text.split("---", 2)[1])
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            body = paw_build.build_host_bundle(ROOT, host, "design-and-plan")[f"{subdir}/first-principles/SKILL.md"].decode("utf-8")
            self.assertIn(manifest["tokens"]["TOOL:ask"], body, host)
            self.assertNotIn("{{", body, host)


if __name__ == "__main__":
    unittest.main()
