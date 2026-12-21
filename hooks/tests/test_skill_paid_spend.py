"""paid-spend keeps a provenance sidecar per generated asset, out of public asset folders."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestPaidSpendProvenance(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "paid-spend" / "SKILL.md").read_text(encoding="utf-8")

    def test_paid_spend_leaves_a_provenance_sidecar_beside_each_asset(self) -> None:
        text = self.body()
        self.assertIn("provenance sidecar", text)
        line = text.split("provenance sidecar", 1)[1].split("\n", 1)[0]
        for field in ("job id", "model", "prompt", "cost"):
            self.assertIn(field, line, field)
        for fact in ("private store", "outside served and packaged folders", "asset path or hash",
                     "never in a public or shipped asset folder"):
            self.assertIn(fact, line, fact)

    def test_changelog_names_private_storage_not_a_sidecar_beside_the_asset(self) -> None:
        fragment = ROOT / "changelog.d" / "starred-repo-lessons.md"
        if fragment.is_file():
            text = fragment.read_text(encoding="utf-8")
        else:
            changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
            found = [l for l in changelog.splitlines() if l.startswith("- **One-line lessons from starred repos**")]
            self.assertEqual(len(found), 1, "the fragment was folded: one matching bullet must be in CHANGELOG.md")
            text = found[0]
        self.assertIn("private storage outside served and packaged folders", text)
        self.assertNotIn("sidecar beside", text)

    def test_credit_file_names_its_pin(self) -> None:
        text = (ROOT / "third_party" / "scenario-godot-plugin.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# scenario-godot-plugin (MIT)")
        self.assertIn("github.com/scenario-labs/godot-plugin", text)
        self.assertIn("3a260e5823fa9f3c6ef45c6d902e75891da25085", text)
        self.assertIn("paid-spend", text)

