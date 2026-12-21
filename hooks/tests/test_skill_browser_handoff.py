"""browser-handoff never resends a write after a timeout or an unclear result."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestBrowserHandoffTimeout(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "browser-handoff" / "SKILL.md").read_text(encoding="utf-8")

    def test_browser_handoff_never_resends_a_write_after_a_timeout(self) -> None:
        text = self.body()
        self.assertIn("timed out", text)
        self.assertIn("never resend it blindly", text)

    def test_credit_file_names_its_pin(self) -> None:
        text = (ROOT / "third_party" / "browserskill.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# BrowserSkill (MIT)")
        self.assertIn("github.com/Tencent/BrowserSkill", text)
        self.assertIn("e311bc6d8d057e08551ef2efde761b9c17e96968", text)
        self.assertIn("browser-handoff", text)

