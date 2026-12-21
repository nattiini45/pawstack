"""prune skill: its sorrycc/skills notice and credit, manual-only frontmatter, the three modes and the owner gate."""
from __future__ import annotations

import json
import re
import unittest

from test_hooks import _HOOKS_ROOT, _paw_build

ROOT = _HOOKS_ROOT.parent
SKILL = ROOT / "skills" / "prune"
COMMIT = "46dcafce7ec7a8a0ba3524a4647b370661a09465"
CREDIT = "third_party/sorrycc-skills.md"


def canonical() -> str:
    text = (ROOT / CREDIT).read_text(encoding="utf-8")
    start = text.index("```\n") + 4
    return text[start:text.index("```", start)]


class TestPruneSkill(unittest.TestCase):
    def test_frontmatter_pack_and_manual_only(self) -> None:
        packs = _paw_build().load_packs(ROOT)
        self.assertIn("prune", packs["packs"]["verify-and-qa"]["skills"])
        self.assertIn("prune", packs["manual_only"])
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("---", 2)[1]
        self.assertIn("pack: verify-and-qa", front)
        self.assertIn("manual_only: true", front)

    def test_notice_matches_the_credit_file(self) -> None:
        notice = (SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(canonical(), notice)
        self.assertIn(f"github.com/sorrycc/skills at commit {COMMIT}", notice)
        for folder in ("skills/prune-dead", "skills/prune-complexity", "skills/prune-tests"):
            self.assertIn(folder, notice)
        head = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("sorrycc/skills (MIT)", head)
        self.assertIn("NOTICE.md in this skill's folder", head)
        for f in SKILL.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".py") and f.name != "NOTICE.md" and "sorrycc" in f.read_text(encoding="utf-8"):
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), str(f))

    def test_credit_file_lists_the_three_upstream_folders(self) -> None:
        credit = (ROOT / CREDIT).read_text(encoding="utf-8")
        self.assertIn("| `skills/prune`", credit)
        for name in ("skills/prune-dead", "skills/prune-complexity", "skills/prune-tests"):
            self.assertIn(name, credit)
        self.assertNotIn("sorrycc", (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"))

    def test_notice_ships_in_every_bundle_and_hark_export(self) -> None:
        paw_build = _paw_build()
        expected_notice_text = (SKILL / "NOTICE.md").read_text(encoding="utf-8-sig")
        expected_notice_bytes = expected_notice_text.encode("utf-8")
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(ROOT, host, "all")
            self.assertEqual(bundle.get(f"{subdir}/prune/NOTICE.md"), expected_notice_bytes, host)
            if "hark-skills.json" in bundle:
                payload = {s["name"]: s["content"] for s in json.loads(bundle["hark-skills.json"])["custom_skills"]}
                self.assertIn(expected_notice_text, payload["prune"])

    def test_three_modes_owner_gate_and_no_fixed_target(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        body = text.split("-->", 1)[1]
        for mode in ("**dead**", "**complexity**", "**tests**"):
            self.assertIn(mode, body)
        tests_mode = body[body.index("**tests**"):]
        self.assertIn("owner go per run through {{TOOL:ask}} before any test is deleted", tests_mode)
        self.assertIn("a product exception or crash", tests_mode, "a crash the mutant causes is a kill")
        self.assertIn("runner or infrastructure errors never count", tests_mode)
        self.assertIn("identify retained tests covering its input cases and behavioural assertions", tests_mode)
        self.assertIn("keep it when any coverage is unique or uncertain", tests_mode)
        self.assertIn("Record the stable baseline killed mutant IDs", tests_mode)
        self.assertIn("revert if any baseline killed mutant ID is missing", tests_mode)
        self.assertIn("record intended size, runtime and count changes separately", body)
        self.assertIn("new branch", body)
        self.assertIn("before/after table", body)
        self.assertIsNone(re.search(r"\d+\s*%|\b\d+(?:\s*[-–]\s*\d+)?\s*[xX×](?!\w)", body), "no fixed cut targets")


if __name__ == "__main__":
    unittest.main()
