"""architect points to simplify-codebase as an optional upstream for shrinking existing code."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestArchitectPointer(unittest.TestCase):
    POINTER = "github.com/tt-a1i/simplify-codebase@f8f7084801272f46e35531dcca29bff20f1935f6"

    def body(self) -> str:
        return (ROOT / "skills" / "architect" / "SKILL.md").read_text(encoding="utf-8")

    def test_pointer_is_pinned_and_left_to_the_owner(self) -> None:
        text = self.body()
        self.assertIn(self.POINTER, text)
        line = next(l for l in text.splitlines() if self.POINTER in l)
        for fact in ("owner's call", "evidence-backed deletion"):
            self.assertIn(fact, line, fact)

    def test_credit_file_is_pinned_and_names_the_licence(self) -> None:
        text = (ROOT / "third_party" / "simplify-codebase.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# simplify-codebase (MIT)")
        self.assertIn(self.POINTER.split("@")[0], text)
        self.assertIn(self.POINTER.split("@")[1], text)
        self.assertIn("architect", text)
