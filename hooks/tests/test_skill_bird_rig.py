"""bird-rig's pipeline reference carries the Rigify crash checklist on demand, credited in its notice."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestBirdRigRigifyChecklist(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "bird-rig" / "SKILL.md").read_text(encoding="utf-8")

    def test_bird_rig_carries_the_rigify_crash_checklist_on_demand(self) -> None:
        text = (ROOT / "skills" / "bird-rig" / "references" / "pipeline.md").read_text(encoding="utf-8")
        for fact in ("Rigify", "slight bend", "hidden meta-rig", "automatic weights"):
            self.assertIn(fact, text, fact)
        self.assertNotIn("Rigify", self.body(), "the checklist stays out of the skill body")

    def test_notice_and_credit_file_name_their_pin(self) -> None:
        notice = (ROOT / "skills" / "bird-rig" / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("2645d610e79411a781776fbceaf35cd7d9cb9ea6", notice)
        self.assertIn("none copied", notice.lower().replace("nothing copied", "none copied"))
        text = (ROOT / "third_party" / "generator-assets.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# generator-assets (MIT)")
        self.assertIn("github.com/laurentvv/generator-assets", text)
        self.assertIn("2645d610e79411a781776fbceaf35cd7d9cb9ea6", text)
        self.assertIn("bird-rig", text)

