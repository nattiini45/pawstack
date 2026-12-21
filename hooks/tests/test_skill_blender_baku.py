"""blender-baku measures a generated replacement by bounds fit and measures the reference first; GPL and BSD sources contribute numbers and method only."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestBlenderBakuBoundsFit(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "blender-baku" / "SKILL.md").read_text(encoding="utf-8")

    def ref(self, rel: str) -> str:
        return (ROOT / "skills" / "blender-baku" / rel).read_text(encoding="utf-8")

    def test_blender_baku_carries_the_bounds_fit_numbers_and_measures_the_reference_first(self) -> None:
        text = self.ref("references/asset-checks.md")
        for fact in ("5%", "2%", "10%", "both ways", "uniform scale and offset", "never a rotation",
                     "bounding-box diagonal", "20,000", "face interiors, not vertices alone"):
            self.assertIn(fact, text, fact)
        self.assertIn("proportions only", text)
        self.assertIn("Only such verified hidden contact or cap samples are exempt", text)
        self.assertIn("source-to-result check stays complete", text)
        body = self.body()
        self.assertIn("references/asset-checks.md", body)
        self.assertIn("bounds fit", body)
        self.assertLessEqual(len(body.encode("utf-8")), 8192)

    def test_gpl_and_mixed_licence_sources_contribute_numbers_and_method_only(self) -> None:
        for filename, heading, repo, sha, lic in (
            ("scenario-blender-plugin.md", "# scenario-blender-plugin (GPL-3.0-or-later)",
             "github.com/scenario-labs/blender-plugin", "18875b6b91d595aac491f9f1cc2556b7c8501e9e", "GPL-3.0-or-later"),
            ("dsh-blender-plugin.md", None,
             "github.com/sixtysevenlf/dsh-blender-plugin", "c8d2475ddd301deaa9a3ec14a40f4b26d1f0069a", "BSD-3-Clause"),
        ):
            text = (ROOT / "third_party" / filename).read_text(encoding="utf-8")
            if heading:
                self.assertEqual(text.splitlines()[0], heading)
            self.assertIn(repo, text)
            self.assertIn(sha, text)
            self.assertIn(lic, text)
            self.assertIn("nothing copied" if "nothing copied" in text.lower() else "no text", text.lower())
        notice = self.ref("NOTICE.md")
        self.assertIn("nothing copied", notice)
        for f in (ROOT / "skills" / "blender-baku").rglob("*.md"):
            self.assertNotIn("GNU GENERAL PUBLIC LICENSE", f.read_text(encoding="utf-8"), f.relative_to(ROOT))

