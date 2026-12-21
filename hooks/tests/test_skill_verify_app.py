"""verify-app points to e2e as an optional upstream for agent-driven web and mobile tests, with spend and install both the owner's call."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestVerifyAppPointer(unittest.TestCase):
    POINTER = "github.com/e2e-inc/e2e@ef4aa3a254ea4db9373f9946fc4aa293722d3496"

    def body(self) -> str:
        return (ROOT / "skills" / "verify-app" / "SKILL.md").read_text(encoding="utf-8")

    def test_pointer_is_pinned_and_left_to_the_owner(self) -> None:
        text = self.body()
        self.assertIn(self.POINTER, text)
        line = next(l for l in text.splitlines() if self.POINTER in l)
        for fact in ("owner's call", "paid-spend", "ops-and-platform pack"):
            self.assertIn(fact, line, fact)

    def test_credit_file_is_pinned_and_names_the_licence(self) -> None:
        text = (ROOT / "third_party" / "e2e.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# e2e (Apache-2.0)")
        self.assertIn(self.POINTER.split("@")[0], text)
        self.assertIn(self.POINTER.split("@")[1], text)
        self.assertIn("verify-app", text)
