"""device-pass names the expected screen change before each input."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestDevicePassExpectedChange(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "device-pass" / "SKILL.md").read_text(encoding="utf-8")

    def test_device_pass_names_the_expected_screen_change_before_each_input(self) -> None:
        self.assertIn("name the screen change it should cause", self.body())

    def test_credit_file_names_its_pin(self) -> None:
        text = (ROOT / "third_party" / "phone-harness.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# phone-harness (MIT)")
        self.assertIn("github.com/phone-harness/phone-harness", text)
        self.assertIn("8f1e0ffb6adbceab5c869fb0e8922cbfbf7319a0", text)
        self.assertIn("device-pass", text)

