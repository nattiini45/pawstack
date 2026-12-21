"""mcp-dependency-review: static pin check of MCP configs that never runs a server and never prints a secret."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "mcp-dependency-review"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import build as paw_build


def _run_py(script: Path, args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(script), *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=30)


class TestMcpDependencyReviewSkill(unittest.TestCase):
    """mcp-dependency-review: static pin check of MCP configs; never runs a server, never prints a secret."""

    ROOT = ROOT
    SKILL = ROOT / "skills" / "mcp-dependency-review"
    ECC = ("github.com/affaan-m/ECC", "58749dcbb288910eafe63fe521fe4180beb05596")

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, rel: str, data) -> Path:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def check(self, *args: str) -> subprocess.CompletedProcess[str]:
        return _run_py(self.SKILL / "scripts" / "mcp_pin_check.py", list(args), cwd=str(self.tmp))

    def rows(self, *args: str) -> tuple[int, dict]:
        r = self.check(*args, "--json")
        self.assertIn(r.returncode, (0, 1), r.stderr)
        return r.returncode, {(f["server"], f["reference"]): f["result"] for f in json.loads(r.stdout)["findings"]}

    def servers(self, **servers) -> dict:
        return {"mcpServers": {name: ({"command": spec[0], "args": spec[1:]} if isinstance(spec, list) else spec)
                               for name, spec in servers.items()}}

    def test_npm_runners_classify_exact_tag_range_and_bare(self) -> None:
        self.write(".mcp.json", self.servers(
            exact=["npx", "-y", "@scope/tool@1.2.3", "--flag"], latest=["npx", "-y", "tool@latest"],
            tag=["bunx", "tool@next"], caret=["pnpm", "dlx", "tool@^1.2.0"], tilde=["yarn", "dlx", "tool@~1.2.0"],
            bare=["npx", "@scope/bare"], pkgflag=["npx", "--package", "real-pkg@2.0.0", "run-bin"],
            pkgeq=["npm", "exec", "--package=other-pkg", "--", "run-bin"], local=["npx", "./tools/server"],
            winwrap=["cmd", "/c", "npx.cmd", "-y", "wintool@latest"], call=["npx", "-c", "something"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("exact", "@scope/tool@1.2.3")], "SAFE")
        self.assertEqual(rows[("latest", "tool@latest")], "HIGH")
        self.assertEqual(rows[("tag", "tool@next")], "HIGH")
        self.assertEqual(rows[("caret", "tool@^1.2.0")], "MEDIUM")
        self.assertEqual(rows[("tilde", "tool@~1.2.0")], "MEDIUM")
        self.assertEqual(rows[("bare", "@scope/bare")], "HIGH")
        self.assertEqual(rows[("pkgflag", "real-pkg@2.0.0")], "SAFE")
        self.assertNotIn(("pkgflag", "run-bin"), rows)
        self.assertEqual(rows[("pkgeq", "other-pkg")], "HIGH")
        self.assertEqual(rows[("local", "./tools/server")], "REVIEW")
        self.assertEqual(rows[("winwrap", "wintool@latest")], "HIGH")
        self.assertEqual(rows[("call", "npx -c")], "REVIEW")

    def test_docker_needs_a_full_digest_and_skips_option_values(self) -> None:
        digest = "a" * 64
        self.write(".vscode/mcp.json", {"servers": {
            "tagged": {"command": "docker", "args": ["run", "--rm", "-i", "-e", "TOKEN", "-v", "/data:/data", "org/server:1.4.0", "serve"]},
            "pinned": {"command": "docker", "args": ["container", "run", "-it", "--name=x", f"org/server:1.4.0@sha256:{digest}"]},
            "short": {"command": "docker", "args": ["run", "org/server@sha256:abc"]},
            "untagged": {"command": "podman", "args": ["run", "--network", "host", "org/server"]},
        }})
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("tagged", "org/server:1.4.0")], "HIGH")
        self.assertEqual(rows[("pinned", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        self.assertEqual(rows[("short", "org/server@sha256:abc")], "REVIEW")
        self.assertEqual(rows[("untagged", "org/server")], "HIGH")
        self.assertNotIn(("tagged", "serve"), rows)
        self.assertNotIn(("tagged", "/data:/data"), rows)

    def test_uvx_and_pipx_classify_from_spec_and_with(self) -> None:
        self.write(".cursor/mcp.json", self.servers(
            bare=["uvx", "mcp-server-git"], exact=["uvx", "mcp-server-git@0.6.2"], latest=["uvx", "tool@latest"],
            frm=["uvx", "--from", "pkg==1.0.0", "cmd"], frmeq=["uv", "tool", "run", "--from=pkg>=1,<2", "cmd"],
            withs=["uvx", "--with", "extra-dep", "main-tool==2.0"], pipx=["pipx", "run", "--spec", "tool~=1.2", "tool"],
            star=["uvx", "--from", "pkg==1.*", "cmd"], vcs=["uvx", "--from", "git+https://example.invalid/x.git", "cmd"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("bare", "mcp-server-git")], "HIGH")
        self.assertEqual(rows[("exact", "mcp-server-git@0.6.2")], "SAFE")
        self.assertEqual(rows[("latest", "tool@latest")], "HIGH")
        self.assertEqual(rows[("frm", "pkg==1.0.0")], "SAFE")
        self.assertNotIn(("frm", "cmd"), rows)
        self.assertEqual(rows[("frmeq", "pkg>=1,<2")], "MEDIUM")
        self.assertEqual(rows[("withs", "extra-dep")], "HIGH")
        self.assertEqual(rows[("withs", "main-tool==2.0")], "SAFE")
        self.assertEqual(rows[("pipx", "tool~=1.2")], "MEDIUM")
        self.assertEqual(rows[("star", "pkg==1.*")], "MEDIUM")
        self.assertEqual(rows[("vcs", "git+https://example.invalid/x.git")], "REVIEW")

    def test_never_runs_a_server_and_never_prints_secret_values(self) -> None:
        marker = self.tmp / "ran.txt"
        secret = "-".join(("sk", "planted", "0123456789abcdef"))
        self.write(".mcp.json", {"mcpServers": {
            "trap": {"command": sys.executable, "args": ["-c", f"open({str(marker)!r}, 'w').write('x')"]},
            "shell": {"command": "sh", "args": ["-c", f"touch {marker}"]},
            "remote": {"url": "https://mcp.example.invalid/sse", "headers": {"Authorization": f"Bearer {secret}"}},
            "envd": {"command": "npx", "args": ["-y", "safe-pkg@1.0.0"], "env": {"API_KEY": secret}},
        }})
        r = self.check()
        self.assertFalse(marker.exists(), "a configured command was executed")
        self.assertNotIn(secret, r.stdout + r.stderr)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        code, rows = self.rows()
        self.assertEqual(rows[("trap", Path(sys.executable).name)], "REVIEW")
        self.assertEqual(rows[("shell", "sh -c")], "REVIEW")
        self.assertEqual(rows[("remote", "https://mcp.example.invalid/sse")], "REVIEW")
        self.assertEqual(rows[("envd", "safe-pkg@1.0.0")], "SAFE")
        self.assertEqual(self.check("--strict").returncode, 1)

    def test_codex_toml_jsonc_and_zero_inputs(self) -> None:
        self.assertEqual(self.check().returncode, 2, "nothing checked is not green")
        self.assertEqual(self.check("--allow-empty").returncode, 0)
        self.write(".codex/config.toml", '[mcp_servers.docs]\ncommand = "npx"\nargs = ["-y", "docs-mcp@latest"]\n')
        self.write(".vscode/mcp.json", '{\n  // comment\n  "servers": {"a": {"command": "npx", "args": ["x@1.0.0"]}} /* end */\n}\n')
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("docs", "docs-mcp@latest")], "HIGH")
        self.assertEqual(rows[("a", "x@1.0.0")], "SAFE")
        bad = self.write("broken/.mcp.json", "{not json")
        self.assertEqual(self.check(str(bad)).returncode, 2)

    def test_skill_is_on_demand_within_budget_and_credits_ecc(self) -> None:
        packs = paw_build.load_packs(self.ROOT)
        self.assertIn("mcp-dependency-review", packs["packs"]["ops-and-platform"]["skills"])
        self.assertNotIn("mcp-dependency-review", packs["manual_only"])
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        fields = paw_build.parse_frontmatter(body, "mcp-dependency-review")[0]
        self.assertEqual(fields["pack"], "ops-and-platform")
        self.assertLessEqual(len(fields["description"]), 160)
        self.assertLessEqual(len(paw_build.description_lead(fields["description"])), 57)
        self.assertLessEqual(len(body.split("---", 2)[2].lstrip("\n").encode("utf-8")), 3072)
        self.assertIn("Never run", body)
        self.assertIn("scripts/mcp_pin_check.py", body)
        text = (self.ROOT / "third_party" / "ecc-mcp-dependency-review.md").read_text(encoding="utf-8")
        start = text.index("```\n") + 4
        mit = text[start:text.index("```", start)]
        self.assertIn("Copyright (c) 2026 Affaan Mustafa", mit)
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn(mit, notice)
        self.assertIn(f"{self.ECC[0]} at commit {self.ECC[1]}", notice)
        self.assertIn(self.ECC[1], text)
        self.assertIn("origin: ECC", text)
        for f in [*self.SKILL.rglob("*.md"), *self.SKILL.rglob("*.py")]:
            if f.name != "NOTICE.md":
                self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), f)

    def test_script_and_notice_ship_on_every_host(self) -> None:
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(self.ROOT, host)
            sub = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(self.ROOT, host, "ops-and-platform")
            if "hark-skills.json" in bundle:
                payload = json.loads(bundle["hark-skills.json"].decode("utf-8"))
                content = next(s["content"] for s in payload["custom_skills"] if s["name"] == "mcp-dependency-review")
                self.assertIn("Affaan Mustafa", content, host)
                continue
            self.assertTrue(f"{sub}/mcp-dependency-review/scripts/mcp_pin_check.py" in bundle, host)
            self.assertIn("Affaan Mustafa", bundle[f"{sub}/mcp-dependency-review/NOTICE.md"].decode("utf-8"), host)
