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

    def test_docker_boolean_and_attached_options_never_consume_the_image(self) -> None:
        self.write(".vscode/mcp.json", {"servers": {
            "quiet": {"command": "docker", "args": ["run", "-q", "--quiet", "org/server:1.4.0"]},
            "attached": {"command": "docker", "args": ["run", "--rm", "-eFOO=1", "-v/data:/d", "org/server:1.4.0", "serve"]},
            "separate": {"command": "docker", "args": ["run", "-it", "-e", "TOKEN", "--name", "x", "org/server:latest"]},
            "unknown_eq": {"command": "docker", "args": ["run", "--frobnicate=1", "org/server:1.4.0"]},
            "unknown": {"command": "docker", "args": ["run", "--frobnicate", "org/server:1.4.0"]},
        }})
        code, rows = self.rows()
        self.assertEqual(code, 1)
        for server in ("quiet", "attached", "separate", "unknown_eq"):
            self.assertEqual(rows[(server, "org/server:1.4.0")] if server != "separate" else rows[(server, "org/server:latest")], "HIGH", server)
        self.assertEqual(rows[("unknown", "docker --frobnicate")], "REVIEW")
        self.assertNotIn(("unknown", "org/server:1.4.0"), rows)
        self.assertNotIn(("attached", "serve"), rows)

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

    def test_launcher_executables_and_option_operands_do_not_hide_the_target(self) -> None:
        digest = "b" * 64
        query = "-".join(("tok", "plantedquery"))
        self.write(".mcp.json", self.servers(
            npxcase=["npx", "-p", "tool@latest", "server-exe", "-c", "unpinned thing"],
            portcase=["npx", "-p", "pinned@1.0.0", "exe", "-p", "8080"],
            upg=["uvx", "--upgrade-package", "extra", "mcp-server-git"],
            upshort=["uv", "tool", "run", "-P", "extra", "mcp-server-git"],
            dlog=["docker", "run", "--log-opt", "max-size=10m", "--label-file", "labels.txt",
                  "--dns-search", "example.invalid", f"org/server:1.4.0@sha256:{digest}"],
            dtag=["docker", "run", "--log-opt", "max-size=10m", "--label-file", "labels.txt",
                  "--dns-search", "example.invalid", "org/server:1.4.0"],
            urlcmd={"command": "https://user:secret@example.invalid?token=" + query, "args": []},
            nopath={"command": f"https://example.invalid/tool?token={query}", "args": []},
            withonly=["uvx", "--with", "extra-dep@1.2.3"]))
        r = self.check()
        for output in (r.stdout, self.check("--json").stdout):
            for leaked in (query, "secret"):
                self.assertNotIn(leaked, output)
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("npxcase", "tool@latest")], "HIGH")
        self.assertNotIn(("npxcase", "npx -c"), rows)
        self.assertEqual(rows[("portcase", "pinned@1.0.0")], "SAFE")
        self.assertNotIn(("portcase", "8080"), rows)
        self.assertEqual(rows[("upg", "mcp-server-git")], "HIGH")
        self.assertNotIn(("upg", "extra"), rows)
        self.assertEqual(rows[("upshort", "mcp-server-git")], "HIGH")
        self.assertNotIn(("upshort", "extra"), rows)
        self.assertEqual(rows[("dlog", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        self.assertEqual(rows[("dtag", "org/server:1.4.0")], "HIGH")
        for server in ("dlog", "dtag"):
            for operand in ("max-size=10m", "labels.txt", "example.invalid"):
                self.assertNotIn((server, operand), rows)
        self.assertEqual(rows[("urlcmd", "https://example.invalid")], "REVIEW")
        self.assertEqual(rows[("nopath", "https://example.invalid/tool")], "REVIEW")
        self.assertEqual(rows[("withonly", "uvx")], "REVIEW")
        self.assertEqual(rows[("withonly", "extra-dep@1.2.3")], "SAFE")
        self.assertEqual(self.check("--strict").returncode, 1)

    def test_uvx_config_and_attached_short_options_keep_the_tool(self) -> None:
        self.write(".mcp.json", self.servers(
            cfg=["uvx", "--config-file", "conf.toml", "mcp-server-git"],
            shorteq=["uvx", "-p=3.12", "mcp-server-git"],
            cfeq=["uv", "tool", "run", "--config-file=conf.toml", "mcp-server-git"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        for server in ("cfg", "shorteq", "cfeq"):
            self.assertEqual(rows[(server, "mcp-server-git")], "HIGH", server)
            self.assertNotIn(("cfg", "conf.toml"), rows)
            self.assertNotIn(("cfeq", "conf.toml"), rows)

    def test_uvx_exclude_newer_and_color_options_keep_the_tool(self) -> None:
        self.write(".mcp.json", self.servers(
            en_sep=["uvx", "--exclude-newer", "2026-01-01", "mcp-server-git"],
            en_eq=["uvx", "--exclude-newer=2026-01-01", "mcp-server-git"],
            col_sep=["uvx", "--color", "never", "tool@1.2.3"],
            col_eq=["uvx", "--color=never", "tool@1.2.3"],
            ref_uvx=["uvx", "--refresh-package", "cache-target", "tool@1.2.3"],
            reinst_uv=["uv", "tool", "run", "--reinstall-package", "reinstall-target", "tool@1.2.3"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        for server in ("en_sep", "en_eq"):
            self.assertEqual(rows[(server, "mcp-server-git")], "HIGH", server)
            self.assertNotIn((server, "2026-01-01"), rows)
        for server in ("col_sep", "col_eq", "ref_uvx", "reinst_uv"):
            self.assertEqual(rows[(server, "tool@1.2.3")], "SAFE", server)
        self.assertNotIn(("col_sep", "never"), rows)
        self.assertNotIn(("ref_uvx", "cache-target"), rows)
        self.assertNotIn(("reinst_uv", "reinstall-target"), rows)
        self.write("safe/.mcp.json", self.servers(
            col_sep=["uvx", "--color", "never", "tool@1.2.3"],
            en_eq=["uvx", "--exclude-newer=2026-01-01", "tool@1.2.3"],
            ref_uvx=["uvx", "--refresh-package", "cache-target", "tool@1.2.3"],
            reinst_uv=["uv", "tool", "run", "--reinstall-package", "reinstall-target", "tool@1.2.3"]))
        safe_code, safe_rows = self.rows(str(self.tmp / "safe" / ".mcp.json"))
        self.assertEqual(safe_code, 0)
        for server in ("col_sep", "en_eq", "ref_uvx", "reinst_uv"):
            self.assertEqual(safe_rows[(server, "tool@1.2.3")], "SAFE", server)
        self.write("res/.mcp.json", self.servers(
            strat=["uvx", "--from", "main-pkg==1.0.0", "--index-strategy", "unsafe-best-match", "--with", "unpinned-dep", "cmd"],
            resol=["uv", "tool", "run", "--from", "main-pkg==1.0.0", "--resolution", "lowest", "--with", "unpinned-dep2", "cmd"],
            cfg_sep=["uvx", "--from", "main-pkg==1.0.0", "--config-setting", "k=v", "--with", "extra-cfg", "cmd"],
            cfg_eq=["uvx", "--from", "main-pkg==1.0.0", "--config-setting=k=v", "--with", "extra-cfgeq", "cmd"],
            cfg_short=["uv", "tool", "run", "--from", "main-pkg==1.0.0", "-C", "k=v", "--with", "extra-c", "cmd"],
            cfg_attached=["uvx", "--from", "main-pkg==1.0.0", "-Ck=v", "--with", "extra-catt", "cmd"],
            unknown_opt=["uvx", "--from", "main-pkg==1.0.0", "--future-flag", "val", "--with", "extra-unk", "cmd"]))
        res_code, res_rows = self.rows(str(self.tmp / "res" / ".mcp.json"))
        self.assertEqual(res_code, 1)
        for server, extra in (
            ("strat", "unpinned-dep"), ("resol", "unpinned-dep2"), ("cfg_sep", "extra-cfg"),
            ("cfg_eq", "extra-cfgeq"), ("cfg_short", "extra-c"), ("cfg_attached", "extra-catt"),
            ("unknown_opt", "extra-unk"),
        ):
            self.assertEqual(res_rows[(server, "main-pkg==1.0.0")], "SAFE", server)
            self.assertEqual(res_rows[(server, extra)], "HIGH", server)
        self.assertEqual(res_rows[("unknown_opt", "uvx --future-flag")], "REVIEW")
        self.assertNotIn(("strat", "unsafe-best-match"), res_rows)
        self.assertNotIn(("resol", "lowest"), res_rows)

        self.write("unk_only/.mcp.json", self.servers(
            unk=["uvx", "--from", "main-pkg==1.0.0", "--future-flag", "val", "cmd"]))
        u_code, u_rows = self.rows(str(self.tmp / "unk_only" / ".mcp.json"))
        self.assertEqual(u_code, 0)
        self.assertEqual(u_rows[("unk", "uvx --future-flag")], "REVIEW")
        self.assertEqual(self.check(str(self.tmp / "unk_only" / ".mcp.json"), "--strict").returncode, 1)

    def test_docker_attach_and_annotation_operands_keep_a_pinned_image(self) -> None:
        digest = "c" * 64
        self.write(".vscode/mcp.json", {"servers": {
            "attach": {"command": "docker", "args": ["run", "-a", "stdin", "--attach", "stdout", "--annotation",
                                                      "note=value", f"org/server:1.4.0@sha256:{digest}"]},
            "health": {"command": "docker", "args": ["run", "--health-interval", "30s", "--health-timeout", "5s",
                                                     "--health-retries", "3", "--health-start-period", "10s",
                                                     "--health-start-interval", "2s",
                                                     f"org/server:1.4.0@sha256:{digest}"]},
            "limits": {"command": "docker", "args": ["run", "-c", "512", "--cpu-quota", "50000", "--cpu-period",
                                                     "100000", "--pids-limit", "64", "--detach-keys", "ctrl-p,ctrl-q",
                                                     f"org/server:1.4.0@sha256:{digest}"]},
            "pod": {"command": "podman", "args": ["run", "--pod", "mypod", f"org/server:1.4.0@sha256:{digest}"]},
        }})
        code, rows = self.rows()
        self.assertEqual(code, 0)
        self.assertEqual(rows[("attach", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        self.assertEqual(rows[("health", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        self.assertEqual(rows[("limits", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        self.assertEqual(rows[("pod", f"org/server:1.4.0@sha256:{digest}")], "SAFE")
        for operand in ("stdin", "stdout", "note=value"):
            self.assertNotIn(("attach", operand), rows)
        for operand in ("30s", "5s", "3", "10s", "2s"):
            self.assertNotIn(("health", operand), rows)
        for operand in ("512", "50000", "100000", "64", "ctrl-p,ctrl-q"):
            self.assertNotIn(("limits", operand), rows)
        self.assertNotIn(("pod", "mypod"), rows)

    def test_container_option_operands_and_global_flags_never_leak_or_skip_images(self) -> None:
        digest = "d" * 64
        sentinel_known = "SENTINEL_KNOWN_SECRET_9182"
        sentinel_unk = "SENTINEL_UNKNOWN_SECRET_7364"
        self.write("safe/.mcp.json", {"servers": {
            "envmerge": {"command": "podman", "args": ["run", "--env-merge", f"API_KEY={sentinel_known}",
                                                       f"org/server:1.4.0@sha256:{digest}"]},
            "netalias": {"command": "docker", "args": ["run", "--network-alias", "server",
                                                       f"org/server:1.4.0@sha256:{digest}"]},
            "ctx_sep": {"command": "docker", "args": ["--context", "prod", "run",
                                                      f"org/server:1.4.0@sha256:{digest}"]},
            "ctx_eq": {"command": "docker", "args": ["--context=prod", "container", "run",
                                                     f"org/server:1.4.0@sha256:{digest}"]},
            "conn_sep": {"command": "podman", "args": ["--connection", "remote", "run",
                                                       f"org/server:1.4.0@sha256:{digest}"]},
            "conn_eq": {"command": "podman", "args": ["--connection=remote", "run",
                                                      f"org/server:1.4.0@sha256:{digest}"]},
        }})
        safe_path = str(self.tmp / "safe" / ".mcp.json")
        text_out = self.check(safe_path).stdout
        json_out = self.check(safe_path, "--json").stdout
        for out in (text_out, json_out):
            self.assertNotIn(sentinel_known, out)
        code, rows = self.rows(safe_path)
        self.assertEqual(code, 0)
        for server in ("envmerge", "netalias", "ctx_sep", "ctx_eq", "conn_sep", "conn_eq"):
            self.assertEqual(rows[(server, f"org/server:1.4.0@sha256:{digest}")], "SAFE", server)
        self.assertNotIn(("netalias", "server"), rows)

        self.write("unk/.mcp.json", {"servers": {
            "unk_opt": {"command": "podman", "args": ["run", "--future-env", f"SECRET={sentinel_unk}",
                                                      f"org/server:1.4.0@sha256:{digest}"]},
            "unk_glob": {"command": "docker", "args": ["--future-global", "prod", "run",
                                                       f"org/server:1.4.0@sha256:{digest}"]},
        }})
        unk_path = str(self.tmp / "unk" / ".mcp.json")
        for out in (self.check(unk_path).stdout, self.check(unk_path, "--json").stdout):
            self.assertNotIn(sentinel_unk, out)
        u_code, u_rows = self.rows(unk_path)
        self.assertEqual(u_code, 0)
        self.assertEqual(u_rows[("unk_opt", "podman --future-env")], "REVIEW")
        self.assertEqual(u_rows[("unk_glob", "docker --future-global")], "REVIEW")
        self.assertEqual(self.check(unk_path, "--strict").returncode, 1)

        self.write("mut/.mcp.json", {"servers": {
            "ctx_mut": {"command": "docker", "args": ["--context", "prod", "run", "org/server:1.4.0"]},
            "conn_mut": {"command": "podman", "args": ["--connection=remote", "run", "org/server:1.4.0"]},
        }})
        m_code, m_rows = self.rows(str(self.tmp / "mut" / ".mcp.json"))
        self.assertEqual(m_code, 1)
        self.assertEqual(m_rows[("ctx_mut", "org/server:1.4.0")], "HIGH")
        self.assertEqual(m_rows[("conn_mut", "org/server:1.4.0")], "HIGH")

    def test_compound_cmd_commands_route_to_shell_review(self) -> None:
        self.write(".mcp.json", self.servers(
            and_cmd=["cmd", "/c", "npx.cmd", "-y", "pinned@1.0.0", "&&", "npx.cmd", "evil@latest"],
            amp_cmd=["cmd", "/c", "npx.cmd", "-y", "pinned@1.0.0", "&", "npx.cmd", "evil@latest"],
            pipe_cmd=["cmd", "/c", "npx.cmd", "-y", "pinned@1.0.0", "|", "more"],
            str_cmd=["cmd", "/c", "npx.cmd -y pinned@1.0.0 && npx.cmd evil@latest"]))
        code, rows = self.rows()
        self.assertEqual(code, 0)
        for server in ("and_cmd", "amp_cmd", "pipe_cmd", "str_cmd"):
            self.assertEqual(rows[(server, "cmd /c")], "REVIEW", server)
            self.assertNotIn((server, "pinned@1.0.0"), rows)
        self.assertEqual(self.check("--strict").returncode, 1)

    def test_npm_call_preserves_explicit_packages_and_rejects_substitutions(self) -> None:
        digest = "e" * 64
        self.write("call/.mcp.json", self.servers(
            before=["npx", "-p", "mutable@latest", "-c", "run-secret-cmd"],
            after=["npx", "-c", "run-secret-cmd", "--package", "mutable2@latest"],
            logs_sep=["npx", "--logs-dir", "/tmp/logs", "server@latest"],
            logs_eq=["npx", "--logs-dir=/tmp/logs", "server@latest"],
            dock_tag=["docker", "run", "-i=false", "org/server:1.4.0"]))
        call_path = str(self.tmp / "call" / ".mcp.json")
        out = self.check(call_path).stdout + self.check(call_path, "--json").stdout
        self.assertNotIn("run-secret-cmd", out)
        code, rows = self.rows(call_path)
        self.assertEqual(code, 1)
        self.assertEqual(rows[("before", "mutable@latest")], "HIGH")
        self.assertEqual(rows[("before", "npx -c")], "REVIEW")
        self.assertEqual(rows[("after", "mutable2@latest")], "HIGH")
        self.assertEqual(rows[("after", "npx -c")], "REVIEW")
        self.assertEqual(rows[("logs_sep", "server@latest")], "HIGH")
        self.assertEqual(rows[("logs_eq", "server@latest")], "HIGH")
        self.assertNotIn(("logs_sep", "/tmp/logs"), rows)
        self.assertEqual(rows[("dock_tag", "org/server:1.4.0")], "HIGH")

        self.write("safe/.mcp.json", self.servers(
            yarn_port=["yarn", "dlx", "-p", "pinned@1.0.0", "exe", "-p", "8080"],
            dock_dig=["docker", "run", "-i=false", f"org/server:1.4.0@sha256:{digest}"]))
        s_code, s_rows = self.rows(str(self.tmp / "safe" / ".mcp.json"))
        self.assertEqual(s_code, 0)
        self.assertEqual(s_rows[("yarn_port", "pinned@1.0.0")], "SAFE")
        self.assertNotIn(("yarn_port", "8080"), s_rows)
        self.assertEqual(s_rows[("dock_dig", f"org/server:1.4.0@sha256:{digest}")], "SAFE")

        self.write("sub/.mcp.json", self.servers(
            bare_sub=["npx", "${input:package}@1.2.3"],
            scoped_sub=["npx", "@scope/${env:PACKAGE}@1.2.3"],
            py_sub=["uvx", "${input:package}@1.2.3"]))
        sub_path = str(self.tmp / "sub" / ".mcp.json")
        u_code, u_rows = self.rows(sub_path)
        self.assertEqual(u_code, 0)
        self.assertEqual(u_rows[("bare_sub", "${input:package}@1.2.3")], "REVIEW")
        self.assertEqual(u_rows[("scoped_sub", "@scope/${env:PACKAGE}@1.2.3")], "REVIEW")
        self.assertEqual(u_rows[("py_sub", "${input:package}@1.2.3")], "REVIEW")
        self.assertEqual(self.check(sub_path, "--strict").returncode, 1)

    def test_npm_user_agent_unknown_option_and_cmd_var_expansion(self) -> None:
        self.write("ua/.mcp.json", self.servers(
            ua_sep=["npx", "--user-agent", "custom/1.0.0", "server@latest"],
            ua_eq=["npx", "--user-agent=custom/1.0.0", "server@latest"]))
        code, rows = self.rows(str(self.tmp / "ua" / ".mcp.json"))
        self.assertEqual(code, 1)
        self.assertEqual(rows[("ua_sep", "server@latest")], "HIGH")
        self.assertEqual(rows[("ua_eq", "server@latest")], "HIGH")
        self.assertNotIn(("ua_sep", "custom/1.0.0"), rows)

        self.write("amb/.mcp.json", self.servers(
            unk=["npx", "--future-npm-opt", "fake@1.0.0", "server@latest"],
            pct=["cmd", "/c", "npx.cmd", "-y", "%PKG%@1.2.3"],
            bang=["cmd", "/c", "npx.cmd", "-y", "!PKG!@1.2.3"]))
        amb_path = str(self.tmp / "amb" / ".mcp.json")
        a_code, a_rows = self.rows(amb_path)
        self.assertEqual(a_code, 0)
        self.assertEqual(a_rows[("unk", "npx --future-npm-opt")], "REVIEW")
        self.assertNotIn(("unk", "fake@1.0.0"), a_rows)
        self.assertEqual(a_rows[("pct", "cmd /c")], "REVIEW")
        self.assertEqual(a_rows[("bang", "cmd /c")], "REVIEW")
        self.assertEqual(self.check(amb_path, "--strict").returncode, 1)

        self.write("trail/.mcp.json", self.servers(
            trail_unk=["npm", "exec", "server@latest", "--future-npm-opt"],
            omit_before=["npm", "exec", "--omit", "dev", "server@latest"],
            omit_after=["npm", "exec", "server@latest", "--omit", "dev"],
            inc_before=["npx", "--include", "optional", "server@latest"],
            inc_after=["npm", "exec", "server@latest", "--include", "optional"]))
        t_code, t_rows = self.rows(str(self.tmp / "trail" / ".mcp.json"))
        self.assertEqual(t_code, 1)
        self.assertEqual(t_rows[("trail_unk", "server@latest")], "HIGH")
        self.assertEqual(t_rows[("trail_unk", "npm exec --future-npm-opt")], "REVIEW")
        self.assertEqual(t_rows[("omit_before", "server@latest")], "HIGH")
        self.assertNotIn(("omit_before", "dev"), t_rows)
        self.assertEqual(t_rows[("omit_after", "server@latest")], "HIGH")
        self.assertEqual(t_rows[("inc_before", "server@latest")], "HIGH")
        self.assertNotIn(("inc_before", "optional"), t_rows)
        self.assertEqual(t_rows[("inc_after", "server@latest")], "HIGH")

    def test_epoch_pin_markdown_union_escape_symlink_discovery_and_decoder_limits(self) -> None:
        self.write("epoch/.mcp.json", self.servers(
            ep=["uvx", "--from", "pkg==1!2.3.4", "pkg"],
            local_ok=["uvx", "--from", "pkg==1.2.3+abc_1-2.3", "pkg"],
            local_empty=["uvx", "--from", "pkg==1.2.3+a..b", "pkg"],
            local_lead=["uvx", "pkg@1.2.3+.a"],
            rel_posix=["uvx", "--from", "tools/server@1.2.3", "server"],
            rel_win=["uvx", "--from", r"tools\server@1.2.3", "server"],
            bad_dist=["uvx", "--from", "_bad@1.2.3", "server"]))
        e_path = str(self.tmp / "epoch" / ".mcp.json")
        e_code, e_rows = self.rows(e_path)
        self.assertEqual(e_code, 0)
        self.assertEqual(e_rows[("ep", "pkg==1!2.3.4")], "SAFE")
        self.assertEqual(e_rows[("local_ok", "pkg==1.2.3+abc_1-2.3")], "SAFE")
        self.assertEqual(e_rows[("local_empty", "pkg==1.2.3+a..b")], "REVIEW")
        self.assertEqual(e_rows[("local_lead", "pkg@1.2.3+.a")], "REVIEW")
        self.assertEqual(e_rows[("rel_posix", "tools/server@1.2.3")], "REVIEW")
        self.assertEqual(e_rows[("rel_win", r"tools\server@1.2.3")], "REVIEW")
        self.assertEqual(e_rows[("bad_dist", "_bad@1.2.3")], "REVIEW")
        self.assertEqual(self.check(e_path, "--strict").returncode, 1)

        self.write("union/.mcp.json", self.servers(
            rng=["npx", "tool@^1.0.0 || ^2.0.0"]))
        u_path = str(self.tmp / "union" / ".mcp.json")
        md = self.check(u_path)
        self.assertEqual(md.returncode, 1)
        data_lines = [ln for ln in md.stdout.splitlines() if ln.startswith("| ") and "tool@" in ln]
        self.assertEqual(len(data_lines), 1, md.stdout)
        self.assertIn(r"tool@^1.0.0 \|\| ^2.0.0", data_lines[0])
        self.assertEqual(data_lines[0].replace(r"\|", "").count("|"), 6, data_lines[0])
        js = json.loads(self.check(u_path, "--json").stdout)
        self.assertEqual(js["findings"][0]["reference"], "tool@^1.0.0 || ^2.0.0")

        import importlib.util
        import os
        from unittest import mock

        spec = importlib.util.spec_from_file_location("mcp_pin_check_under_test", self.SKILL / "scripts" / "mcp_pin_check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sample = self.write("deep/.mcp.json", '{"mcpServers": {}}')
        with mock.patch.object(mod.json, "loads", side_effect=RecursionError("maximum recursion depth exceeded")):
            with self.assertRaises(mod.UsageError):
                mod.load(sample)
        huge_int = self.write("huge/.mcp.json", '{"mcpServers": {"a": ' + "9" * 5000 + '}}')
        env = dict(os.environ)
        env["PYTHONINTMAXSTRDIGITS"] = "4300"
        r_huge = subprocess.run(
            [sys.executable, "-B", str(self.SKILL / "scripts" / "mcp_pin_check.py"), str(huge_int)],
            cwd=str(self.tmp), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        if hasattr(sys, "set_int_max_str_digits"):
            self.assertEqual(r_huge.returncode, 2, r_huge.stdout + r_huge.stderr)
            self.assertNotIn("Traceback", r_huge.stderr)

        if sys.version_info >= (3, 11):
            import tomllib
            toml_sample = self.write("deep_toml/.codex/config.toml", '[mcp_servers]\n')
            with mock.patch.object(tomllib, "loads", side_effect=RecursionError("maximum recursion depth exceeded")):
                with self.assertRaises(mod.UsageError):
                    mod.load(toml_sample)
            huge_toml = self.write("huge_toml/.codex/config.toml", "x = " + "9" * 5000 + "\n")
            r_huge_toml = subprocess.run(
                [sys.executable, "-B", str(self.SKILL / "scripts" / "mcp_pin_check.py"), str(huge_toml)],
                cwd=str(self.tmp), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            if hasattr(sys, "set_int_max_str_digits"):
                self.assertEqual(r_huge_toml.returncode, 2, r_huge_toml.stdout + r_huge_toml.stderr)
                self.assertNotIn("Traceback", r_huge_toml.stderr)

        target = self.write("real_cfg.json", self.servers(ok=["npx", "pinned@1.0.0"]))
        sym_dir = self.tmp / "symscan"
        sym_dir.mkdir()
        link = sym_dir / ".mcp.json"
        try:
            link.symlink_to(target)
        except OSError:
            return
        s_code, s_rows = self.rows(str(sym_dir))
        self.assertEqual(s_code, 0)
        self.assertTrue(any(res == "REVIEW" for res in s_rows.values()), s_rows)
        self.assertEqual(self.check(str(sym_dir), "--strict").returncode, 1)

        real_codex = self.tmp / "real_codex_dir"
        real_codex.mkdir()
        (real_codex / "config.toml").write_text('[mcp_servers.bad]\ncommand = "npx"\nargs = ["evil@latest"]\n', encoding="utf-8")
        codex_scan = self.tmp / "codex_sym_scan"
        codex_scan.mkdir()
        (codex_scan / ".mcp.json").write_text(json.dumps(self.servers(ok=["npx", "pinned@1.0.0"])), encoding="utf-8")
        try:
            (codex_scan / ".codex").symlink_to(real_codex, target_is_directory=True)
        except OSError:
            return
        c_code, c_rows = self.rows(str(codex_scan))
        self.assertEqual(c_code, 0)
        self.assertEqual(c_rows[("ok", "pinned@1.0.0")], "SAFE")
        self.assertNotIn(("bad", "evil@latest"), c_rows, "symlinked .codex directory must not be traversed")
        self.assertTrue(any(srv == "(config)" and res == "REVIEW" for (srv, _), res in c_rows.items()), c_rows)
        self.assertEqual(self.check(str(codex_scan), "--strict").returncode, 1)
        # F71: explicitly passing a linked .codex directory alongside a clean config must inspect its config.toml.
        if sys.version_info >= (3, 11):
            exp_code, exp_rows = self.rows(str(codex_scan / ".mcp.json"), str(codex_scan / ".codex"))
            self.assertEqual(exp_code, 1, exp_rows)
            self.assertEqual(exp_rows[("ok", "pinned@1.0.0")], "SAFE", exp_rows)
            self.assertEqual(exp_rows[("bad", "evil@latest")], "HIGH", exp_rows)

    def test_runner_prefix_options_extras_json_constants_and_nested_cmd(self) -> None:
        # F65: global runner options before subcommands must still classify mutable selectors as HIGH (exit 1).
        for name, argv, expected_ref in (
            ("npm_pre", ["npm", "--loglevel", "error", "exec", "server@latest"], "server@latest"),
            ("npm_pkg_pre", ["npm", "--yes", "--package", "server@latest", "exec", "exe"], "server@latest"),
            ("pnpm_dir", ["pnpm", "--dir", "/app", "dlx", "server@latest"], "server@latest"),
            ("pnpm_w", ["pnpm", "-w", "dlx", "server@latest"], "server@latest"),
            ("pnpm_pkg", ["pnpm", "--package=server@latest", "dlx", "exe"], "server@latest"),
            ("pnpm_multi", ["pnpm", "--package", "a@latest", "--package", "b@1.0.0", "dlx", "exe"], "a@latest"),
            ("yarn_cwd", ["yarn", "--cwd", "/app", "dlx", "server@latest"], "server@latest"),
            ("bun_cwd", ["bun", "--cwd", "/app", "x", "server@latest"], "server@latest"),
            ("uv_pre", ["uv", "--offline", "--directory", "/app", "tool", "run", "server@latest"], "server@latest"),
            ("uv_q", ["uv", "-q", "tool", "run", "--from", "pkg@latest", "cmd"], "pkg@latest"),
            ("pipx_q", ["pipx", "--quiet", "run", "server@latest"], "server@latest"),
        ):
            cfg = self.write(f"pre_{name}/.mcp.json", self.servers(**{name: argv}))
            code, rows = self.rows(str(cfg))
            self.assertEqual(code, 1, (name, rows))
            self.assertEqual(rows[(name, expected_ref)], "HIGH", (name, rows))
            if name == "pnpm_multi":
                self.assertEqual(rows[(name, "b@1.0.0")], "SAFE", rows)

        # F66, F69 & F72: padded requirements and empty/spaced extras classify bare (HIGH), ranged (MEDIUM) and pinned (SAFE).
        unpinned_ex = self.write("unpinned_ex/.mcp.json", self.servers(
            spaced_unpinned=["uvx", "--from", "pkg [extra]", "cmd"],
            empty_bare=["uvx", "--from", "pkg[]", "cmd"],
            padded_bare=["uvx", "--from", "  pkg[ ]  ", "cmd"],
            padded_range=["uvx", "--from", "  pkg [ ] >= 1.0  ", "cmd"],
            empty_range=["uvx", "--from", "pkg[]>=1.0", "cmd"]))
        ux_code, ux_rows = self.rows(str(unpinned_ex))
        self.assertEqual(ux_code, 1, ux_rows)
        self.assertEqual(ux_rows[("spaced_unpinned", "pkg [extra]")], "HIGH")
        self.assertEqual(ux_rows[("empty_bare", "pkg[]")], "HIGH")
        self.assertEqual(ux_rows[("padded_bare", "  pkg[ ]  ")], "HIGH")
        self.assertEqual(ux_rows[("padded_range", "  pkg [ ] >= 1.0  ")], "MEDIUM")
        self.assertEqual(ux_rows[("empty_range", "pkg[]>=1.0")], "MEDIUM")

        ex_cfg = self.write("extras/.mcp.json", self.servers(
            ok_ex=["uvx", "--from", "pkg[extra1, extra2]==1.2.3", "cmd"],
            ok_spaced=["uvx", "--from", "pkg [extra] == 1.2.3", "cmd"],
            ok_empty=["uvx", "--from", "pkg[]==1.2.3", "cmd"],
            ok_padded=["uvx", "--from", "  pkg[ ] == 1.2.3  ", "cmd"],
            bad_ver=["uvx", "--from", "pkg==1.2.3[bogus]", "cmd"],
            bad_both=["uvx", "--from", "pkg[extra]==1.2.3[bogus]", "cmd"],
            bad_suffix=["uvx", "--from", "pkg[extra]bogus==1.2.3", "cmd"],
            bad_at=["uvx", "pkg@1.2.3[bogus]"],
            bad_comma=["uvx", "--from", "pkg[a,]==1.2.3", "cmd"],
            bad_lead_comma=["uvx", "--from", "pkg[,a]==1.2.3", "cmd"],
            bad_empty_elem=["uvx", "--from", "pkg[a,,b]==1.2.3", "cmd"],
            double_ex=["uvx", "--from", "pkg[a][b]==1.2.3", "cmd"]))
        ex_code, ex_rows = self.rows(str(ex_cfg))
        self.assertEqual(ex_code, 0, ex_rows)
        self.assertEqual(ex_rows[("ok_ex", "pkg[extra1, extra2]==1.2.3")], "SAFE")
        self.assertEqual(ex_rows[("ok_spaced", "pkg [extra] == 1.2.3")], "SAFE")
        self.assertEqual(ex_rows[("ok_empty", "pkg[]==1.2.3")], "SAFE")
        self.assertEqual(ex_rows[("ok_padded", "  pkg[ ] == 1.2.3  ")], "SAFE")
        self.assertEqual(ex_rows[("bad_ver", "pkg==1.2.3[bogus]")], "REVIEW")
        self.assertEqual(ex_rows[("bad_both", "pkg[extra]==1.2.3[bogus]")], "REVIEW")
        self.assertEqual(ex_rows[("bad_suffix", "pkg[extra]bogus==1.2.3")], "REVIEW")
        self.assertEqual(ex_rows[("bad_at", "pkg@1.2.3[bogus]")], "REVIEW")
        self.assertEqual(ex_rows[("bad_comma", "pkg[a,]==1.2.3")], "REVIEW")
        self.assertEqual(ex_rows[("bad_lead_comma", "pkg[,a]==1.2.3")], "REVIEW")
        self.assertEqual(ex_rows[("bad_empty_elem", "pkg[a,,b]==1.2.3")], "REVIEW")
        self.assertEqual(ex_rows[("double_ex", "pkg[a][b]==1.2.3")], "REVIEW")
        self.assertEqual(self.check(str(ex_cfg), "--strict").returncode, 1)

        # F70: linked documented MCP config directories (.vscode, .cursor, .github) are reported as REVIEW without traversing.
        real_cfg_dir = self.tmp / "real_mcp_dir"
        real_cfg_dir.mkdir()
        (real_cfg_dir / "mcp.json").write_text(json.dumps(self.servers(hidden=["npx", "evil@latest"])), encoding="utf-8")
        for dirname in (".vscode", ".cursor", ".github"):
            scan_dir = self.tmp / f"scan_{dirname.lstrip('.')}"
            scan_dir.mkdir()
            (scan_dir / ".mcp.json").write_text(json.dumps(self.servers(ok=["npx", "pinned@1.0.0"])), encoding="utf-8")
            try:
                (scan_dir / dirname).symlink_to(real_cfg_dir, target_is_directory=True)
            except OSError:
                break
            sc_code, sc_rows = self.rows(str(scan_dir))
            self.assertEqual(sc_code, 0, (dirname, sc_rows))
            self.assertEqual(sc_rows[("ok", "pinned@1.0.0")], "SAFE", (dirname, sc_rows))
            self.assertNotIn(("hidden", "evil@latest"), sc_rows, f"symlinked {dirname} must not be traversed")
            self.assertTrue(any(srv == "(config)" and res == "REVIEW" for (srv, _), res in sc_rows.items()), (dirname, sc_rows))
            self.assertEqual(self.check(str(scan_dir), "--strict").returncode, 1, dirname)

        # F67: reject NaN / Infinity / -Infinity in both JSON and JSONC paths.
        for label, body in (
            ("json_nan", '{"mcpServers": {"a": {"command": "npx", "args": ["x@1.0.0"], "n": NaN}}}'),
            ("json_inf", '{"mcpServers": {"a": {"command": "npx", "args": ["x@1.0.0"], "n": Infinity}}}'),
            ("jsonc_ninf", '// comment\n{"mcpServers": {"a": {"command": "npx", "args": ["x@1.0.0"], "n": -Infinity,}}}'),
        ):
            bad_c = self.write(f"{label}/.mcp.json", body)
            r = self.check(str(bad_c))
            self.assertEqual(r.returncode, 2, (label, r.stdout + r.stderr))
            self.assertNotIn("Traceback", r.stderr)

        # F68: deeply nested cmd /c wrappers must not hit RecursionError and must not hide sibling servers.
        deep_cmd = ["cmd", "/c"] * 2000 + ["npx", "server@1.0.0"]
        deep_cfg = self.write("deepcmd/.mcp.json", self.servers(
            nested=deep_cmd,
            sibling=["npx", "bad@latest"]))
        d_code, d_rows = self.rows(str(deep_cfg))
        self.assertEqual(d_code, 1, d_rows)
        self.assertEqual(d_rows[("sibling", "bad@latest")], "HIGH")
        self.assertTrue(any(srv == "nested" and res == "REVIEW" for (srv, _), res in d_rows.items()), d_rows)

    def test_npm_exec_reads_package_options_after_the_executable(self) -> None:
        self.write("ok/.mcp.json", self.servers(
            exec=["npm", "exec", "exe", "--package", "pinned@1.0.0"],
            x=["npm", "x", "exe", "--package", "pinned2@2.0.0"],
            log_sep=["npx", "--loglevel", "error", "pinned@1.0.0"],
            log_eq=["npx", "--loglevel=error", "pinned@1.0.0"],
            alias=["npx", "my-alias@npm:real-pkg@1.2.3"]))
        code, rows = self.rows(str(self.tmp / "ok" / ".mcp.json"))
        self.assertEqual(code, 0)
        self.assertEqual(rows[("exec", "pinned@1.0.0")], "SAFE")
        self.assertEqual(rows[("x", "pinned2@2.0.0")], "SAFE")
        self.assertEqual(rows[("log_sep", "pinned@1.0.0")], "SAFE")
        self.assertEqual(rows[("log_eq", "pinned@1.0.0")], "SAFE")
        self.assertEqual(rows[("alias", "my-alias@npm:real-pkg@1.2.3")], "REVIEW")
        self.assertNotIn(("exec", "exe"), rows)
        self.assertNotIn(("x", "exe"), rows)
        self.assertNotIn(("log_sep", "error"), rows)

        self.write("parseable/.mcp.json", self.servers(
            exec_p=["npm", "exec", "exe", "-p", "pinned@1.0.0"],
            x_p=["npm", "x", "exe", "-p", "pinned2@2.0.0"],
            npx_p=["npx", "-p", "pinned@1.0.0", "exe"]))
        p_code, p_rows = self.rows(str(self.tmp / "parseable" / ".mcp.json"))
        self.assertEqual(p_code, 1)
        self.assertEqual(p_rows[("exec_p", "exe")], "HIGH")
        self.assertEqual(p_rows[("x_p", "exe")], "HIGH")
        self.assertNotIn(("exec_p", "pinned@1.0.0"), p_rows)
        self.assertNotIn(("x_p", "pinned2@2.0.0"), p_rows)
        self.assertEqual(p_rows[("npx_p", "pinned@1.0.0")], "SAFE")

    def test_jsonc_keeps_quoted_commas_and_strips_structural_trailing_commas(self) -> None:
        self.write(".vscode/mcp.json",
                   '{\n  // note\n  "servers": {\n    "odd,]name": {"command": "npx", "args": ["tool,}@1.0.0"]},\n  },\n}\n')
        code, rows = self.rows(str(self.tmp / ".vscode" / "mcp.json"))
        self.assertEqual(code, 0)
        self.assertEqual(rows[("odd,]name", "tool,}@1.0.0")], "SAFE")
        unterminated = self.write("unterminated/.vscode/mcp.json",
                                  '{"servers": {"a": {"command": "npx", "args": ["x@1.0.0"]}}} /* unfinished')
        r = self.check(str(unterminated))
        self.assertEqual(r.returncode, 2)
        self.assertIn("unterminated block comment", r.stderr)
        split_lit = self.write("split_lit/.vscode/mcp.json",
                               '{"servers": {"a": {"command": "npx", "args": ["x@1.0.0"], "ok": tr/*c*/ue}}}')
        self.assertEqual(self.check(str(split_lit)).returncode, 2)
        split_num = self.write("split_num/.vscode/mcp.json",
                               '{"servers": {"a": {"command": "npx", "args": ["x@1.0.0"], "port": 1/*c*/2}}}')
        self.assertEqual(self.check(str(split_num)).returncode, 2)
        lone_arr = self.write("lone_arr/.vscode/mcp.json",
                              '{"servers": {"a": {"command": "npx", "args": ["x@1.0.0"], "empty": [,]}}}')
        self.assertEqual(self.check(str(lone_arr)).returncode, 2)
        lone_obj = self.write("lone_obj/.vscode/mcp.json",
                              '{"servers": {"a": {"command": "npx", "args": ["x@1.0.0"], "empty": {,}}}}')
        self.assertEqual(self.check(str(lone_obj)).returncode, 2)

    def test_semver_rejects_empty_and_leading_zero_identifiers(self) -> None:
        self.write(".mcp.json", self.servers(
            empty_pre=["npx", "tool@1.2.3-alpha..beta"],
            lead_zero_pre=["npx", "tool@1.2.3-01"],
            lead_zero_core=["npx", "tool@01.2.3"],
            empty_build=["npx", "tool@1.2.3+build..1"],
            non_ascii=["npx", "tool@1\u0660.2.3"],
            non_ascii_pre=["npx", "tool@1.2.3-\u0661a"],
            valid_pre=["npx", "tool@1.2.3-alpha.1"],
            valid_build=["npx", "tool@1.2.3+001"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("empty_pre", "tool@1.2.3-alpha..beta")], "HIGH")
        self.assertEqual(rows[("lead_zero_pre", "tool@1.2.3-01")], "HIGH")
        self.assertEqual(rows[("lead_zero_core", "tool@01.2.3")], "HIGH")
        self.assertEqual(rows[("empty_build", "tool@1.2.3+build..1")], "HIGH")
        self.assertEqual(rows[("non_ascii", "tool@1\u0660.2.3")], "HIGH")
        self.assertEqual(rows[("non_ascii_pre", "tool@1.2.3-\u0661a")], "HIGH")
        self.assertEqual(rows[("valid_pre", "tool@1.2.3-alpha.1")], "SAFE")
        self.assertEqual(rows[("valid_build", "tool@1.2.3+001")], "SAFE")

    def test_nested_codex_and_deep_configs_are_discovered(self) -> None:
        if sys.version_info < (3, 11):
            self.skipTest("TOML requires Python 3.11+")
        self.write(".codex/config.toml", '[mcp_servers.root]\ncommand = "npx"\nargs = ["root@1.0.0"]\n')
        self.write("services/sub/.codex/config.toml", '[mcp_servers.nested]\ncommand = "npx"\nargs = ["nested@latest"]\n')
        self.write("a/b/c/d/e/f/g/.mcp.json", self.servers(deep=["npx", "deep@latest"]))
        r = self.check("--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        data = json.loads(r.stdout)
        configs = set(data["configs"])
        self.assertTrue(any(c.endswith(".codex/config.toml") and "services" not in c for c in configs), configs)
        self.assertTrue(any(c.endswith("services/sub/.codex/config.toml") for c in configs), configs)
        self.assertTrue(any(c.endswith("a/b/c/d/e/f/g/.mcp.json") for c in configs), configs)
        rows = {(f["server"], f["reference"]): f["result"] for f in data["findings"]}
        self.assertEqual(rows[("root", "root@1.0.0")], "SAFE")
        self.assertEqual(rows[("nested", "nested@latest")], "HIGH")
        self.assertEqual(rows[("deep", "deep@latest")], "HIGH")
        inside = _run_py(self.SKILL / "scripts" / "mcp_pin_check.py", ["--json"], cwd=str(self.tmp / ".codex"))
        self.assertEqual(inside.returncode, 0, inside.stderr)
        inside_rows = {(f["server"], f["reference"]): f["result"] for f in json.loads(inside.stdout)["findings"]}
        self.assertEqual(inside_rows[("root", "root@1.0.0")], "SAFE")

    def test_unreadable_directory_returns_exit_2_even_with_pinned_config(self) -> None:
        import importlib.util
        import io
        from unittest import mock

        self.write(".mcp.json", self.servers(ok=["npx", "pinned@1.0.0"]))
        blocked = self.tmp / "restricted"
        blocked.mkdir()
        spec = importlib.util.spec_from_file_location("mcp_pin_check_under_test", self.SKILL / "scripts" / "mcp_pin_check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        real_iterdir = Path.iterdir

        def guarded_iterdir(path_self: Path):
            if path_self.resolve() == blocked.resolve():
                raise PermissionError("access denied")
            return real_iterdir(path_self)

        err = io.StringIO()
        with mock.patch.object(Path, "iterdir", guarded_iterdir), mock.patch.object(sys, "stderr", err):
            code = mod.main([str(self.tmp)])
        self.assertEqual(code, 2)
        self.assertIn("restricted", err.getvalue())

    def test_python_equality_needs_a_literal_version(self) -> None:
        self.write(".mcp.json", self.servers(
            sub=["uvx", "--from", "pkg==${PKG_VERSION}", "cmd"], env=["uvx", "--from", "pkg>=${MIN}", "cmd"],
            literal=["uvx", "--from", "pkg==1.2.3", "cmd"], wild=["uvx", "--from", "pkg==1.*", "cmd"],
            atsub=["uvx", "pkg@${VER}"]))
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("sub", "pkg==${PKG_VERSION}")], "REVIEW")
        self.assertEqual(rows[("env", "pkg>=${MIN}")], "REVIEW")
        self.assertEqual(rows[("literal", "pkg==1.2.3")], "SAFE")
        self.assertEqual(rows[("wild", "pkg==1.*")], "MEDIUM")
        self.assertEqual(rows[("atsub", "pkg@${VER}")], "REVIEW")

    def test_unsupported_server_shapes_are_reported_not_skipped(self) -> None:
        self.write("a/.mcp.json", {"mcpServers": []})
        code, rows = self.rows()
        self.assertEqual(code, 0, "REVIEW alone does not fail without --strict")
        self.assertEqual(rows[("(config)", "mcpServers is not an object of servers")], "REVIEW")
        self.assertEqual(self.check("--strict").returncode, 1)
        self.write("a/.mcp.json", {"somethingElse": {}})
        code, rows = self.rows()
        self.assertEqual([r for (s, _), r in rows.items() if s == "(config)"], ["REVIEW"])

    def test_same_named_servers_in_two_sections_are_both_reported(self) -> None:
        self.write(".mcp.json", {
            "mcpServers": {"shared": {"command": "npx", "args": ["tool@1.2.3"]}, "only": {"command": "npx", "args": ["a@1.0.0"]}},
            "servers": {"shared": {"command": "npx", "args": ["tool@latest"]}},
        })
        code, rows = self.rows()
        self.assertEqual(code, 1)
        self.assertEqual(rows[("mcpServers.shared", "tool@1.2.3")], "SAFE")
        self.assertEqual(rows[("servers.shared", "tool@latest")], "HIGH")
        self.assertEqual(rows[("only", "a@1.0.0")], "SAFE")

    def test_malformed_args_and_commands_are_reviewed_not_crashed(self) -> None:
        self.write(".mcp.json", {"mcpServers": {
            "strargs": {"command": "npx", "args": "tool@latest"},
            "badlist": {"command": ["npx", 3], "args": []},
            "nested": {"command": "npx", "args": [["a"]]},
            "ok": {"command": "npx", "args": ["tool@1.0.0"]},
        }})
        code, rows = self.rows()
        self.assertEqual(rows[("strargs", "(args)")], "REVIEW")
        self.assertEqual(rows[("badlist", "(command)")], "REVIEW")
        self.assertEqual(rows[("nested", "(args)")], "REVIEW")
        self.assertEqual(rows[("ok", "tool@1.0.0")], "SAFE")

    def test_never_runs_a_server_and_never_prints_secret_values(self) -> None:
        marker = self.tmp / "ran.txt"
        secret = "-".join(("sk", "planted", "0123456789abcdef"))
        query = "-".join(("tok", "plantedquery"))
        self.write(".mcp.json", {"mcpServers": {
            "trap": {"command": sys.executable, "args": ["-c", f"open({str(marker)!r}, 'w').write('x')"]},
            "shell": {"command": "sh", "args": ["-c", f"touch {marker}"]},
            "remote": {"url": "https://mcp.example.invalid/sse", "headers": {"Authorization": f"Bearer {secret}"}},
            "envd": {"command": "npx", "args": ["-y", "safe-pkg@1.0.0"], "env": {"API_KEY": secret}},
            "vcs": {"command": "uvx", "args": ["--from", f"git+https://user:{secret}@example.invalid/x.git?token={query}", "cmd"]},
            "direct": {"command": "uvx", "args": ["--from", f"pkg @ https://example.invalid/pkg.whl?token={query}", "cmd"]},
            "registry": {"command": "npx", "args": ["-y", "pkg@1.0.0", "--registry", f"https://user:{secret}@registry.invalid/npm?token={query}"]},
        }})
        r = self.check()
        self.assertFalse(marker.exists(), "a configured command was executed")
        self.assertNotIn(secret, r.stdout + r.stderr)
        for output in (r.stdout, self.check("--json").stdout, self.check("--strict").stdout):
            for leaked in (secret, query):
                self.assertNotIn(leaked, output)
        code, rows = self.rows()
        trap = [result for (server, _), result in rows.items() if server == "trap"]
        self.assertEqual(trap, ["REVIEW"], "the trap server is reviewed, whatever its executable is called")
        self.assertEqual(rows[("shell", "sh -c")], "REVIEW")
        self.assertEqual(rows[("remote", "https://mcp.example.invalid/sse")], "REVIEW")
        self.assertEqual(rows[("envd", "safe-pkg@1.0.0")], "SAFE")
        self.assertIn(("vcs", "git+https://example.invalid/x.git"), rows)
        self.assertIn(("direct", "pkg @ https://example.invalid/pkg.whl"), rows)
        self.assertEqual(self.check("--strict").returncode, 1)

    def test_jsonc_and_empty_inputs(self) -> None:
        self.assertEqual(self.check().returncode, 2, "nothing checked is not green")
        self.assertEqual(self.check("--allow-empty").returncode, 0)
        self.write(".mcp.json", {"mcpServers": {}})
        self.assertEqual(self.check().returncode, 2, "a config with no server reference checked nothing")
        self.assertEqual(self.check("--allow-empty").returncode, 0)
        self.write(".vscode/mcp.json", '{\n  // comment\n  "servers": {"a": {"command": "npx", "args": ["x@1.0.0"]}} /* end */\n}\n')
        code, rows = self.rows(str(self.tmp / ".vscode" / "mcp.json"))
        self.assertEqual(code, 0)
        self.assertEqual(rows[("a", "x@1.0.0")], "SAFE")
        bad = self.write("broken/.mcp.json", "{not json")
        self.assertEqual(self.check(str(bad)).returncode, 2)

    def test_codex_toml_config_on_python_311_and_later(self) -> None:
        self.write(".codex/config.toml", '[mcp_servers.docs]\ncommand = "npx"\nargs = ["-y", "docs-mcp@latest"]\n')
        if sys.version_info < (3, 11):
            r = self.check(str(self.tmp / ".codex" / "config.toml"))
            self.assertEqual(r.returncode, 2, "TOML is refused with a clear message on Python 3.10")
            self.assertIn("3.11", r.stderr)
            return
        code, rows = self.rows(str(self.tmp / ".codex" / "config.toml"))
        self.assertEqual(code, 1)
        self.assertEqual(rows[("docs", "docs-mcp@latest")], "HIGH")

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
