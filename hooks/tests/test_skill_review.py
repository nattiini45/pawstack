"""review skill: finder-angles reference, its idea credit (no upstream text, no notice) and Core shipping on every host."""
from __future__ import annotations

import unittest

from test_hooks import _HOOKS_ROOT, _paw_build

ROOT = _HOOKS_ROOT.parent
SKILL = ROOT / "skills" / "review"


class TestReviewFinderAngles(unittest.TestCase):
    def test_skill_points_to_finder_angles_and_keeps_the_run_rule(self) -> None:
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("A finding counts only with a run that shows it", skill)
        self.assertIn("references/finder-angles.md", skill)

    def test_finder_angles_keep_the_angles_verify_step_and_gap_sweep(self) -> None:
        ref = (SKILL / "references" / "finder-angles.md").read_text(encoding="utf-8")
        for part in ("## Angles", "**Confirmed:**", "**Plausible:**", "**Refuted:**", "## Gap sweep", "default branch", "never as a finding"):
            self.assertIn(part, ref)
        self.assertIn("none of its text or recipe files is used", ref)
        self.assertIn("third_party/sorrycc-skills.md", ref)
        self.assertNotIn("THIRD_PARTY.md", ref)
        self.assertIn("public contract", ref)
        self.assertIn("transparent pass-through", ref)

    def test_own_wording_no_notice_and_a_credit_row_in_its_own_file(self) -> None:
        self.assertFalse((SKILL / "NOTICE.md").exists(), "pawstack's own text: no upstream notice")
        credit = (ROOT / "third_party" / "sorrycc-skills.md").read_text(encoding="utf-8")
        self.assertIn("| `skills/review/references/finder-angles.md`", credit)
        self.assertIn("`skills/review-like-cc` (ideas only)", credit)
        self.assertNotIn("sorrycc", (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"))

    def test_core_bundles_ship_the_reference_on_every_host(self) -> None:
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            core = paw_build.build_host_bundle(ROOT, host, "core")
            self.assertIn(f"{subdir}/review/references/finder-angles.md", core, host)


if __name__ == "__main__":
    unittest.main()
