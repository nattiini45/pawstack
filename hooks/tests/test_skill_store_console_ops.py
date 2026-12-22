"""store-console-ops: Steam and App Store Connect references, on demand, credited to their MIT sources."""
from __future__ import annotations

import json
from pathlib import Path
import re
import shlex
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestStoreConsoleReferences(unittest.TestCase):
    SKILL = ROOT / "skills" / "store-console-ops"
    REFS = ("references/steam.md", "references/app-store-connect.md")
    SOURCES = {
        "steamworks-mcp": ("github.com/wazzapsenk/steamworks-mcp", "da6fb5183ec98df3bf296d1f28954ef20e2630ba",
                           "Copyright (c) 2026 Burak Kaan Sahin", "steamworks-mcp.md"),
        "App-Store-Connect-CLI": ("github.com/rorkai/App-Store-Connect-CLI", "dc0c340b4b4fc88bb71c7cd152a97e1deab2cff2",
                                  "Copyright (c) 2026 Rudrank Riyam", "app-store-connect-cli.md"),
        "godot-asset-ledger": ("github.com/sik8h/godot-asset-ledger", "ab76df5002147016907fc2334602772c37148545",
                               "Copyright (c) 2026 sik8h", "godot-asset-ledger.md"),
    }

    def read(self, rel: str) -> str:
        return (self.SKILL / rel).read_text(encoding="utf-8")

    def test_skill_names_each_store_reference_and_stays_on_demand(self) -> None:
        body = self.read("SKILL.md")
        head = body.split("---")[1]
        self.assertNotIn("pack:", head)
        self.assertIn("manual_only: true", head)
        packs = json.loads((ROOT / "packs.json").read_text(encoding="utf-8"))
        self.assertIn("store-console-ops", packs["packs"]["mobile-and-store"]["skills"])
        self.assertFalse(packs["packs"]["mobile-and-store"]["default"], "store work is opt-in, never always-on")
        for rel in self.REFS:
            self.assertIn(f"`{rel}`", body)
            self.assertLessEqual(len((self.SKILL / rel).read_bytes()), 3072, rel)
            self.assertNotRegex(self.read(rel), r"\{\{[^{}]+\}\}", f"{rel}: layout tokens break byte-identical shipping")

    def test_steam_release_prep_never_publishes_or_leaks_the_login(self) -> None:
        text = self.read("references/steam.md")
        for fact in ('"Preview" "1"', "beta branch", "default branch", "config.vdf", "ssfn", "Steam Guard",
                     "Edit App Metadata", "Publish App Changes to Steam", "store tags", "packages"):
            self.assertIn(fact, text, fact)
        self.assertIn("by hand", text)
        self.assertNotRegex(text, r"\+login\s+\S+\s+\S+\s+\+", "a password on the steamcmd command line leaks the login")
        self.assertNotRegex(text, r'"setlive"\s+"default"', "the default branch goes live by the owner's hand")
        login = next(l for l in text.splitlines() if "+login" in l)
        span = next(s for s in login.split("`")[1::2] if "+login" in s)
        self.assertIn('"${BUILDER_ACCOUNT:?}"', span, "a bare <placeholder> is shell redirection")
        self.assertIn('"${APP_SCRIPT:?}"', span)
        self.assertNotIn("<", span)
        args = shlex.split(span)
        idx = args.index("+login")
        self.assertEqual(
            args[idx + 1 : idx + 3],
            ["${BUILDER_ACCOUNT:?}", "+run_app_build"],
            "no password on the steamcmd command line",
        )

    def test_beta_setlive_bullet_states_the_activation_rule(self) -> None:
        text = self.read("references/steam.md")
        bullet = next(l for l in text.splitlines() if l.startswith("- A beta `setlive`"))
        for fact in ("at once", "without a Publish click", "limits its audience but stages nothing",
                     "go first", "build id back"):
            self.assertIn(fact, bullet, fact)

    def test_publish_guarantee_is_limited_to_staged_changes(self) -> None:
        text = self.read("references/steam.md")
        bullet = next(l for l in text.splitlines() if l.startswith("- Confirming Set Live on the default branch"))
        for fact in ("at once", "eligible accounts", "no separate Publish click",
                     "unreleased app", "separate release action", "by hand", "after their go"):
            self.assertIn(fact, bullet, fact)
        staged = next(l for l in text.splitlines() if l.startswith("- Only changes Steamworks marks pending publication"))
        self.assertIn("wait for its Publish click", staged)
        self.assertNotIn("Everything else waits", text)

    def test_ai_disclosure_draft_comes_from_asset_provenance_records(self) -> None:
        text = self.read("references/steam.md")
        for fact in ("pre-generated", "live-generated", "guardrails", "provenance", "tool", "model", "licence",
                     "current survey wording"):
            self.assertIn(fact, text, fact)
        self.assertIn("never from memory", text)
        self.assertIn("owner", text.split("AI disclosure", 1)[1])

    def test_app_store_connect_cli_always_runs_with_telemetry_off(self) -> None:
        text = self.read("references/app-store-connect.md")
        self.assertIn("ASC_TELEMETRY_DISABLED=1", text)
        self.assertIn("on by default", text)
        self.assertIn("asc telemetry status", text)
        commands = [line.strip() for block in text.split("```")[1::2] for line in block.splitlines()[1:]]
        asc = [c for c in commands if re.search(r"(^|\s)asc\s", c)]
        self.assertTrue(asc, "no asc command shown")
        for c in asc:
            self.assertTrue(c.startswith("ASC_TELEMETRY_DISABLED=1 asc "), c)
            self.assertNotIn("<", c, f"bare <placeholder> is shell redirection: {c}")
        self.assertIn('--app "${APP_ID:?', text)
        blocks = [[l.strip() for l in b.splitlines()[1:] if l.strip()] for b in text.split("```")[1::2] if b.startswith("sh")]
        self.assertGreaterEqual(len(blocks), 2, "status and the first API call go in separate blocks")
        self.assertEqual(blocks[0], ["ASC_TELEMETRY_DISABLED=1 asc telemetry status"],
                         "the first block stands alone: no API call before the status is read")
        self.assertTrue(any("asc builds list" in line for block in blocks[1:] for line in block),
                        "the builds call comes in a later block")
        self.assertIn("reports telemetry off", text)
        for banned in ("curl ", "| bash", "@latest", "brew install"):
            self.assertNotIn(banned, text, banned)
        for fact in (".p8", "keychain", "secret-handling", "pinned release"):
            self.assertIn(fact, text, fact)

    def test_notice_and_credit_files_carry_each_mit_licence_with_its_pin(self) -> None:
        notice = self.read("NOTICE.md")
        self.assertEqual(notice.count("Permission is hereby granted"), len(self.SOURCES))
        for name, (coord, sha, copyright_line, credit) in self.SOURCES.items():
            self.assertRegex(notice, rf"{name}, {coord} at commit {sha}", name)
            self.assertIn(copyright_line, notice, name)
            path = ROOT / "third_party" / credit
            self.assertTrue(path.is_file(), credit)
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.splitlines()[0], f"# {name} (MIT)", credit)
            self.assertIn(coord, text, credit)
            self.assertIn(sha, text, credit)
            self.assertIn(copyright_line, text, credit)
            self.assertIn("Permission is hereby granted", text, credit)
        for rel in self.REFS:
            self.assertIn("NOTICE.md in this skill's folder", self.read(rel).splitlines()[0], rel)
        for f in self.SKILL.rglob("*.md"):
            self.assertNotIn("mcpServers", f.read_text(encoding="utf-8"), f"{f}: pawstack configures no MCP server")
