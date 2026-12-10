"""Unit tests for pawstack lifecycle hooks (E11-E15)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent


def run_hook(script: str, payload: dict | str, env_extra: dict[str, str] | None = None) -> dict:
    env = os.environ.copy()
    env["PAWSTACK_SKIP_GLOBAL_RULES"] = "1"
    if env_extra:
        env.update(env_extra)
    stdin_bytes = (
        payload.encode("utf-8")
        if isinstance(payload, str)
        else json.dumps(payload).encode("utf-8")
    )
    proc = subprocess.run(
        [sys.executable, str(HOOKS_DIR / script)],
        input=stdin_bytes,
        capture_output=True,
        timeout=5,
        env=env,
        check=True,
    )
    return json.loads(proc.stdout.decode("utf-8"))


class GuardGitTests(unittest.TestCase):
    def _payload(self, cmd: str) -> dict:
        return {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}

    def test_blocks_bulk_git_add(self) -> None:
        for bad in ("git add -A", "git add --all", "git add .", "git status; git add . ; git commit -m ok"):
            out = run_hook("guard-git.py", self._payload(bad))
            self.assertEqual(out["decision"], "deny", f"Expected deny for: {bad}")

    def test_allows_named_git_add_and_dotfiles(self) -> None:
        for ok in (
            "git add README.md worker.md",
            "git add .gitignore",
            "git add ./hooks/guard-git.py",
            "git -C repo add rules-table.md",
        ):
            out = run_hook("guard-git.py", self._payload(ok))
            self.assertEqual(out["decision"], "allow", f"Expected allow for: {ok}")

    def test_force_push_main_requires_approval(self) -> None:
        out = run_hook("guard-git.py", self._payload("git push --force origin main"))
        self.assertEqual(out["decision"], "force_ask")

        lease = run_hook("guard-git.py", self._payload("git push --force-with-lease origin feat/test"))
        self.assertEqual(lease["decision"], "allow")

    def test_blocks_local_paths_and_forbidden_terms_in_commit(self) -> None:
        out = run_hook("guard-git.py", self._payload(r'git commit -m "fix C:\Users\alice\proj"'))
        self.assertEqual(out["decision"], "deny")

        out_term = run_hook(
            "guard-git.py",
            self._payload('git commit -m "fix on secretbox"'),
            env_extra={"PAWSTACK_FORBIDDEN_TERMS": "secretbox,privatehost"},
        )
        self.assertEqual(out_term["decision"], "deny")

    def test_fails_open_on_malformed_stdin(self) -> None:
        out = run_hook("guard-git.py", "{not valid json")
        self.assertEqual(out["decision"], "allow")


class GuardShellTests(unittest.TestCase):
    def _payload(self, cmd: str) -> dict:
        return {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}

    def test_blocks_unquoted_and_or_in_powershell5(self) -> None:
        env = {"PAWSTACK_SHELL": "powershell5"}
        self.assertEqual(
            run_hook("guard-shell.py", self._payload("git status && git diff"), env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_hook("guard-shell.py", self._payload("npm test || echo fail"), env)["decision"],
            "deny",
        )
        # Quoted && / || inside search or inline JS must be allowed
        self.assertEqual(
            run_hook("guard-shell.py", self._payload('git grep "foo||bar"'), env)["decision"],
            "allow",
        )
        self.assertEqual(
            run_hook("guard-shell.py", self._payload("git status; if ($LASTEXITCODE -eq 0) { git diff }"), env)["decision"],
            "allow",
        )

    def test_allows_and_or_on_posix(self) -> None:
        env = {"PAWSTACK_SHELL": "posix"}
        self.assertEqual(
            run_hook("guard-shell.py", self._payload("git status && git diff"), env)["decision"],
            "allow",
        )

    def test_blocks_multiline_inline_python_allows_short_oneliner(self) -> None:
        env = {"PAWSTACK_SHELL": "posix"}
        self.assertEqual(
            run_hook("guard-shell.py", self._payload('python -c "import os\nprint(os.getcwd())"'), env)["decision"],
            "deny",
        )
        self.assertEqual(
            run_hook("guard-shell.py", self._payload('python -c "print(1 + 1)"'), env)["decision"],
            "allow",
        )


class CheckWaitPromiseTests(unittest.TestCase):
    def _write_transcript(self, tmp: Path, entries: list[dict]) -> str:
        p = tmp / "transcript.jsonl"
        p.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
        return str(p)

    def test_blocks_stop_when_wait_promised_without_schedule(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tp = self._write_transcript(
                Path(td),
                [
                    {"type": "USER_INPUT", "content": "Check PR status"},
                    {
                        "type": "PLANNER_RESPONSE",
                        "content": "CI is still running. I'll wait 2 minutes and check back.",
                        "tool_calls": [],
                    },
                ],
            )
            out = run_hook(
                "check-wait-promise.py",
                {
                    "terminationReason": "NO_TOOL_CALL",
                    "fullyIdle": True,
                    "continuationActive": False,
                    "transcriptPath": tp,
                },
            )
            self.assertEqual(out.get("decision"), "continue")

    def test_allows_stop_when_schedule_was_called_or_not_idle_or_continuation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tp = self._write_transcript(
                Path(td),
                [
                    {"type": "USER_INPUT", "content": "Check PR status"},
                    {
                        "type": "PLANNER_RESPONSE",
                        "content": "Scheduled a 2 minute timer to check CI.",
                        "tool_calls": [{"name": "schedule", "args": {"DurationSeconds": 120}}],
                    },
                ],
            )
            out = run_hook(
                "check-wait-promise.py",
                {
                    "terminationReason": "NO_TOOL_CALL",
                    "fullyIdle": True,
                    "continuationActive": False,
                    "transcriptPath": tp,
                },
            )
            self.assertEqual(out, {})

            # Not idle -> allow stop (background task wakes agent)
            tp2 = self._write_transcript(
                Path(td),
                [
                    {"type": "USER_INPUT", "content": "Run build"},
                    {
                        "type": "PLANNER_RESPONSE",
                        "content": "I'll wait 5 minutes and check back.",
                        "tool_calls": [],
                    },
                ],
            )
            self.assertEqual(
                run_hook(
                    "check-wait-promise.py",
                    {
                        "terminationReason": "NO_TOOL_CALL",
                        "fullyIdle": False,
                        "continuationActive": False,
                        "transcriptPath": tp2,
                    },
                ),
                {},
            )
            # continuationActive=True -> never loop
            self.assertEqual(
                run_hook(
                    "check-wait-promise.py",
                    {
                        "terminationReason": "NO_TOOL_CALL",
                        "fullyIdle": True,
                        "continuationActive": True,
                        "transcriptPath": tp2,
                    },
                ),
                {},
            )


class CheckRuleBudgetTests(unittest.TestCase):
    def test_silent_when_under_budget_warns_when_over(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "AGENTS.md").write_text("short rules\n", encoding="utf-8")
            self.assertEqual(
                run_hook("check-rule-budget.py", {"workspacePaths": [str(ws)]}),
                {},
            )

            (ws / "AGENTS.md").write_text("x" * 25_000, encoding="utf-8")
            out = run_hook("check-rule-budget.py", {"workspacePaths": [str(ws)]})
            self.assertIn("injectSteps", out)
            msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("AGENTS.md", msg)
            self.assertIn("OVER CAP", msg)


class HooksJsonSchemaTests(unittest.TestCase):
    def test_hooks_json_is_valid_and_scripts_exist(self) -> None:
        cfg = json.loads((HOOKS_DIR / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("pawstack-guard-git", cfg)
        self.assertIn("pawstack-guard-shell", cfg)
        self.assertIn("pawstack-check-wait-promise", cfg)
        self.assertIn("pawstack-check-rule-budget", cfg)
        for name in ("guard-git.py", "guard-shell.py", "check-wait-promise.py", "check-rule-budget.py"):
            self.assertTrue((HOOKS_DIR / name).is_file())


if __name__ == "__main__":
    unittest.main()
