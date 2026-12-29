"""game-loop-lens skill: manual-only frontmatter, game-3d opt-in pack, genre filter and anti-dark-pattern rules."""
from __future__ import annotations

import unittest

from test_hooks import _HOOKS_ROOT, _paw_build

ROOT = _HOOKS_ROOT.parent
SKILL = ROOT / "skills" / "game-loop-lens"


class TestGameLoopLensSkill(unittest.TestCase):
    def test_frontmatter_pack_and_manual_only(self) -> None:
        packs = _paw_build().load_packs(ROOT)
        self.assertIn("game-loop-lens", packs["packs"]["game-3d"]["skills"])
        self.assertFalse(packs["packs"]["game-3d"]["default"], "game-loop-lens must stay opt-in, never always-on")
        self.assertIn("game-loop-lens", packs["manual_only"])
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("---", 2)[1]
        self.assertNotIn("pack:", front)
        self.assertIn("manual_only: true", front)

    def test_ships_across_every_compiled_host_bundle(self) -> None:
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "all")
            self.assertIn(f"{subdir}/game-loop-lens/SKILL.md", bundle, host)

    def test_genre_filter_evidence_and_anti_dark_pattern_rules(self) -> None:
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        for required in (
            "Genre and ethics filter",
            "HAVE",
            "PARTIAL",
            "MISSING",
            "N/A",
            "file:line",
            "so close",
            "1 s",
            "ghost",
            "never faked",
            "never sold for real money",
            "Read-only until the owner asks",
        ):
            self.assertIn(required, body, required)


if __name__ == "__main__":
    unittest.main()
