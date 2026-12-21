"""content-cold-start points to trailer-kit as an optional tool for frame-exact web game footage."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestContentColdStartPointer(unittest.TestCase):
    POINTER = "github.com/IFAKA/trailer-kit@ca529e136f82a477a08ef623afa7243d38060d62"

    def body(self) -> str:
        return (ROOT / "skills" / "content-cold-start" / "SKILL.md").read_text(encoding="utf-8")

    def test_pointer_is_pinned_and_left_to_the_owner(self) -> None:
        text = self.body()
        self.assertIn(self.POINTER, text)
        line = next(l for l in text.splitlines() if self.POINTER in l)
        for fact in ("owner's call", "60 fps", "Docker", "config-named shell commands"):
            self.assertIn(fact, line, fact)

    def test_credit_file_is_pinned_and_names_the_licence(self) -> None:
        text = (ROOT / "third_party" / "trailer-kit.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# trailer-kit (MIT)")
        self.assertIn(self.POINTER.split("@")[0], text)
        self.assertIn(self.POINTER.split("@")[1], text)
        self.assertIn("content-cold-start", text)
