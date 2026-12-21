"""session-learn mines past PR review threads, with a quoted comment and a check that what it names still exists."""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestSessionLearnReviewThreads(unittest.TestCase):
    def body(self) -> str:
        return (ROOT / "skills" / "session-learn" / "SKILL.md").read_text(encoding="utf-8")

    def test_session_learn_mines_review_threads_with_quoted_live_evidence(self) -> None:
        text = self.body()
        self.assertIn("PR review threads", text)
        self.assertIn("quote the comment", text)
        self.assertIn("still exist at HEAD", text)

    def test_credit_file_names_its_pin(self) -> None:
        text = (ROOT / "third_party" / "mex.md").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[0], "# mex (MIT)")
        self.assertIn("github.com/mex-memory/mex", text)
        self.assertIn("774cb9189cd89d7aae841df404597de5268cfd87", text)
        self.assertIn("session-learn", text)

