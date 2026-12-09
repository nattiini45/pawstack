// Run: node --test hooks/test/hooks.test.mjs (the directory form fails on Windows)
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { CONVENTIONAL_TITLE, DEFAULT_LEAK_PATTERNS, ciNodeMajor, findLeak, parseTerms, segments, sqlWrites, stripQuotedAndHeredocs } from "../lib.mjs";
import { preToolUse, sessionContext, stopCheck } from "../claude-code/rules.mjs";
import { addedLineLeaks, forbiddenPaths, identityMismatch, lockfileMismatch, pushedRefs } from "../git/checks.mjs";

const here = dirname(fileURLToPath(import.meta.url));
// Built at runtime so this file holds no literal user path for the leak scan to find.
const WIN_USER = ["C:", "Users", "someone"].join("\\");

function ctx(over = {}) {
  let agents = 0;
  return {
    platform: "win32", terms: parseTerms("private-pack\nre:secret-ledger-\\w+"), fanoutLimit: 20,
    currentBranch: () => "feat/x", defaultBranch: () => "main", allowDefaultPush: () => false,
    prForBranch: () => null, repoChecksTitle: () => false, worktreePlace: () => null, readFile: () => null,
    profilePinsModel: () => false, bumpAgents: (n) => (agents += n),
    touchedUncommitted: () => [], unpushedCommits: () => 0,
    ...over,
  };
}
const sh = (command, c = ctx(), extra = {}) => preToolUse({ tool_name: "Bash", tool_input: { command, ...extra } }, c);
const ps = (command, c = ctx()) => preToolUse({ tool_name: "PowerShell", tool_input: { command } }, c);

test("shell parsing keeps code and drops quoted text and heredoc bodies", () => {
  assert.equal(stripQuotedAndHeredocs(`echo "Get-ChildItem" && cat <<'EOF'\nGet-ChildItem\nEOF\nls`), `echo "" && cat <<''\nls`);
  assert.deepEqual(segments(`FOO=1 git push origin feat && gh pr view | head`), [["git", "push", "origin", "feat"], ["gh", "pr", "view"], ["head"]]);
});

test("PowerShell syntax in the Bash tool is denied, but not in PowerShell or inside quotes", () => {
  assert.equal(sh("Get-ChildItem -Force | Select-Object Name")?.rule, "shell-mismatch");
  assert.equal(sh("echo $env:PATH")?.rule, "shell-mismatch");
  assert.equal(sh(`grep -n "Get-ChildItem" notes.md`), null);
  assert.equal(ps("Get-ChildItem -Force"), null);
});

test("long inline scripts are denied, short ones pass", () => {
  const long = `python - <<'EOF'\n${"print(1)\n".repeat(45)}EOF`;
  assert.equal(sh(long)?.rule, "inline-script");
  assert.equal(sh(`python - <<'EOF'\nprint(1)\nEOF`), null);
});

test("background waits need a hard stop", () => {
  assert.equal(sh("until grep -q DONE build.log; do sleep 15; done", ctx(), { run_in_background: true })?.rule, "bounded-wait");
  assert.equal(sh("tail -f build.log", ctx(), { run_in_background: true })?.rule, "bounded-wait");
  assert.equal(sh("timeout 3600 bash -c 'until test -f done; do sleep 15; done'", ctx(), { run_in_background: true }), null);
  assert.equal(sh("until grep -q DONE build.log; do sleep 15; done"), null, "foreground loops are the harness's business");
});

test("bypasses are denied: --no-verify, signing off, --admin, force-push; lease is fine", () => {
  assert.equal(sh("git commit --no-verify -m x")?.rule, "no-bypass");
  assert.equal(sh("git -c commit.gpgsign=false commit -m x")?.rule, "no-bypass");
  assert.equal(sh("gh pr merge 5 --squash --admin")?.rule, "no-bypass");
  assert.equal(sh("git push -f origin feat/x")?.rule, "no-bypass");
  assert.equal(sh("git push origin +feat/x")?.rule, "no-bypass");
  assert.equal(sh("git push --force-with-lease origin feat/x"), null);
});

test("empty commits that only rerun CI are denied", () => {
  assert.equal(sh("git commit --allow-empty -m 'retrigger review'")?.rule, "ci-spend");
  assert.equal(sh("git commit --allow-empty-message -m ''"), null);
});

test("pushes to the default branch ask, unless the repo allows them", () => {
  assert.equal(sh("git push origin main")?.decision, "ask");
  assert.equal(sh("git push origin HEAD:main")?.decision, "ask");
  assert.equal(sh("git push", ctx({ currentBranch: () => "main" }))?.rule, "no-push-default");
  assert.equal(sh("git push origin main", ctx({ allowDefaultPush: () => true })), null);
  assert.equal(sh("git push -u origin feat/x"), null);
});

test("pushes to a merged PR are denied; pushes while checks run ask", () => {
  assert.equal(sh("git push", ctx({ prForBranch: () => ({ number: 7, state: "MERGED", pending: 0 }) }))?.rule, "merged-pr");
  assert.equal(sh("git push", ctx({ prForBranch: () => ({ number: 7, state: "OPEN", pending: 2 }) }))?.decision, "ask");
  assert.equal(sh("git push", ctx({ prForBranch: () => ({ number: 7, state: "OPEN", pending: 0 }) })), null);
});

test("merges are pinned to a head; auto-merge asks", () => {
  assert.equal(sh("gh pr merge 5 --squash")?.rule, "merge-pin");
  assert.equal(sh("gh pr merge 5 --squash --match-head-commit abc123"), null);
  assert.equal(sh("gh pr merge 5 --auto --squash --match-head-commit abc123")?.decision, "ask");
});

test("repos stay private", () => {
  assert.equal(sh("gh repo create owner/x")?.rule, "repo-private");
  assert.equal(sh("gh repo create owner/x --public")?.rule, "repo-private");
  assert.equal(sh("gh repo create owner/x --private"), null);
  assert.equal(sh("gh repo edit --visibility public --accept-visibility-change-consequences")?.rule, "repo-private");
  assert.equal(sh("gh api -X PATCH repos/o/r -f private=false")?.rule, "repo-private");
});

test("private terms, user paths and personal emails in forge text are denied", () => {
  assert.equal(sh(`gh pr create --title "feat: x" --body "moves the private-pack loader"`)?.rule, "public-text");
  assert.equal(sh(`gh pr comment 3 --body "log at ${WIN_USER}\\run.log"`)?.rule, "public-text");
  assert.equal(sh(`gh pr create --title "feat: x" --body-file body.md`, ctx({ readFile: () => "ping me at someone@mail.example.net" }))?.rule, "public-text");
  assert.equal(sh(`gh pr create --title "feat: x" --body "Co-Authored-By: bot <noreply@example.com>"`), null);
  assert.equal(sh(`gh pr create --title "feat: add report table" --body "adds a table"`), null);
});

test("PR titles follow Conventional Commits where the repo checks them", () => {
  const c = ctx({ repoChecksTitle: () => true });
  assert.equal(sh(`gh pr create --title "Claude/angry raman" --body x`, c)?.rule, "pr-title");
  assert.equal(sh(`gh pr create --title "feat(plan,paywall): x" --body x`, c)?.rule, "pr-title");
  assert.equal(sh(`gh pr create --title "feat(paywall): add trial" --body x`, c), null);
  assert.equal(sh(`gh pr create --title "Anything" --body x`), null, "no title check in this repo");
  assert.ok(CONVENTIONAL_TITLE.test("fix!: drop legacy keys"));
});

test("worktree placement and node_modules links", () => {
  assert.equal(sh("git worktree add D:/wt-x -b x", ctx({ worktreePlace: () => "Worktree at a drive root" }))?.rule, "worktree-place");
  assert.equal(ps(`New-Item -ItemType Junction -Path wt\\node_modules -Target ..\\app\\node_modules`)?.rule, "worktree-place");
  assert.equal(sh(`cmd //c mklink /J wt\\node_modules app\\node_modules`)?.rule, "worktree-place");
});

test("hosted database changes: connector migrations denied, writes and CLI pushes ask", () => {
  assert.equal(preToolUse({ tool_name: "mcp__db__apply_migration", tool_input: { query: "create table t()" } }, ctx())?.decision, "deny");
  assert.equal(preToolUse({ tool_name: "mcp__db__execute_sql", tool_input: { query: "select * from t -- drop table t" } }, ctx()), null);
  assert.equal(preToolUse({ tool_name: "mcp__db__execute_sql", tool_input: { query: "select 'drop table t'" } }, ctx()), null);
  assert.equal(preToolUse({ tool_name: "mcp__db__execute_sql", tool_input: { query: "/* fix */ INSERT INTO entitlements VALUES (1)" } }, ctx())?.decision, "ask");
  assert.equal(sqlWrites("with x as (select 1) select * from x"), null);
  assert.equal(sqlWrites("select 1; grant select on t to anon"), "GRANT");
  assert.equal(sh("supabase db push")?.decision, "ask");
  assert.equal(sh("supabase migration repair --status reverted 2026")?.decision, "ask");
  assert.equal(sh("supabase migration list"), null);
});

test("subagents need a model unless forked or pinned by profile; fan-out asks at the limit", () => {
  assert.equal(preToolUse({ tool_name: "Agent", tool_input: { prompt: "x" } }, ctx())?.rule, "subagent-model");
  assert.equal(preToolUse({ tool_name: "Agent", tool_input: { prompt: "x", model: "sonnet" } }, ctx()), null);
  assert.equal(preToolUse({ tool_name: "Agent", tool_input: { prompt: "x", subagent_type: "fork" } }, ctx()), null);
  assert.equal(preToolUse({ tool_name: "Agent", tool_input: { prompt: "x", subagent_type: "sfa-chore" } }, ctx({ profilePinsModel: () => true })), null);
  const c = ctx({ fanoutLimit: 3 });
  const call = () => preToolUse({ tool_name: "Agent", tool_input: { prompt: "x", model: "haiku" } }, c);
  assert.equal(call(), null); assert.equal(call(), null);
  assert.equal(call()?.rule, "fan-out");
  assert.equal(preToolUse({ tool_name: "Workflow", tool_input: { script: "await agent('a'); await agent('b')" } }, ctx())?.rule, "subagent-model");
  assert.equal(preToolUse({ tool_name: "Workflow", tool_input: { script: "await agent('a', {model: 'sonnet'})" } }, ctx()), null);
});

test("Windows /tmp paths in file tools are denied", () => {
  assert.equal(preToolUse({ tool_name: "Read", tool_input: { file_path: "/tmp/shot.png" } }, ctx())?.rule, "windows-tmp");
  assert.equal(preToolUse({ tool_name: "Write", tool_input: { file_path: "C:\\tmp\\x.json" } }, ctx()), null, "C:\\tmp is unambiguous");
  assert.equal(preToolUse({ tool_name: "Read", tool_input: { file_path: "/tmp/shot.png" } }, ctx({ platform: "linux" })), null);
});

test("stop check blocks once for running tasks, uncommitted edits and unpushed commits", () => {
  assert.equal(stopCheck({}, ctx()), null);
  const r = stopCheck({ background_tasks: [{ description: "merge watcher", status: "running" }] }, ctx({ touchedUncommitted: () => ["src/a.ts"], unpushedCommits: () => 2 }));
  assert.match(r, /merge watcher/); assert.match(r, /src\/a\.ts/); assert.match(r, /2 commit/);
  assert.equal(stopCheck({ stop_hook_active: true, background_tasks: [{ description: "x" }] }, ctx()), null);
  assert.equal(stopCheck({ background_tasks: [{ description: "x", status: "completed" }] }, ctx()), null);
});

test("session context names stale and diverged bases, and the compaction gap", () => {
  const t = sessionContext({ source: "startup" }, { repo: true, fetched: true, branch: "feat/x", behind: 3, upstreamGone: true, defaultBranch: "main", defaultAhead: 2, defaultBehind: 5, dirty: 0 });
  assert.match(t, /3 commit\(s\) behind/); assert.match(t, /upstream is gone/); assert.match(t, /diverged/);
  assert.equal(sessionContext({ source: "startup" }, { repo: false }), null);
  assert.match(sessionContext({ source: "compact" }, { repo: false }), /compacted/);
});

test("git checks: env files, identity, lockfile Node, added-line leaks, pushed refs", () => {
  assert.deepEqual(forbiddenPaths([".env", "app/.env.local", ".env.example", "src/env.ts", ".claude/settings.local.json"]), [".env", "app/.env.local", ".claude/settings.local.json"]);
  assert.equal(identityMismatch("Agent Bot <bot@x.dev> 1700000000 +0100", "owner <1+owner@users.noreply.github.com>")?.includes("not the allowed"), true);
  assert.equal(identityMismatch("owner <1+owner@users.noreply.github.com> 1700000000 +0100", "owner <1+owner@users.noreply.github.com>"), null);
  assert.equal(ciNodeMajor([{ name: "ci.yml", text: "with:\n  node-version: [20, 22]\n" }, { name: ".nvmrc", text: "v22\n" }]), 20);
  assert.match(lockfileMismatch(20, 24), /Node 20/);
  assert.equal(lockfileMismatch(20, 20), null);
  assert.equal(lockfileMismatch([20, 22], 22), null, "a matrix major CI tests is fine");
  const diff = `+++ b/docs/run.md\n+see ${WIN_USER}\\logs\n+fine line\n`;
  assert.deepEqual(addedLineLeaks(diff, DEFAULT_LEAK_PATTERNS).map((h) => h.file), ["docs/run.md"]);
  assert.equal(pushedRefs("refs/heads/x aaa refs/heads/main bbb\n").at(0).remoteRef, "refs/heads/main");
  assert.equal(findLeak("server at 192.168.1.20", DEFAULT_LEAK_PATTERNS)?.name, "private IP address");
});

// End to end: the real entry script, and the real git hooks in a throwaway repo.
test("entry script prints a PreToolUse denial as JSON", () => {
  const res = spawnSync(process.execPath, [join(here, "..", "claude-code", "pawstack-hook.mjs")], {
    input: JSON.stringify({ hook_event_name: "PreToolUse", session_id: "test", cwd: tmpdir(), tool_name: "Bash", tool_input: { command: "Get-ChildItem" } }),
    encoding: "utf8",
  });
  assert.equal(res.status, 0);
  const out = JSON.parse(res.stdout);
  assert.equal(out.hookSpecificOutput.permissionDecision, "deny");
});

test("git pre-commit blocks a staged .env in a real repo", () => {
  const dir = mkdtempSync(join(tmpdir(), "pawstack-git-"));
  const g = (...a) => spawnSync("git", a, { cwd: dir, encoding: "utf8" });
  try {
    g("init", "-q"); g("config", "user.name", "t"); g("config", "user.email", "t@users.noreply.github.com");
    g("config", "core.hooksPath", join(here, "..", "git").replace(/\\/g, "/"));
    writeFileSync(join(dir, ".env"), "KEY=1\n"); g("add", ".env");
    const bad = g("commit", "-qm", "add env");
    assert.notEqual(bad.status, 0); assert.match(bad.stderr, /never belong in a commit/);
    g("rm", "-q", "--cached", ".env"); writeFileSync(join(dir, "ok.txt"), "fine\n"); g("add", "ok.txt");
    assert.equal(g("commit", "-qm", "ok").status, 0);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

// Cases from the review of this change: each was a wrong verdict before.
test("review regressions: shell parsing", () => {
  assert.equal(sh(`git commit -m "fix: don't crash" && grep -n 'Remove-Item' x.ps1`), null, "apostrophe inside double quotes");
  assert.equal(sh(`cat <<< "foo"\nGet-ChildItem`)?.rule, "shell-mismatch", "here-string is not a heredoc");
  assert.equal(sh(`cat > gen.py <<'EOF'\n${"print(1)\n".repeat(45)}EOF`), null, "writing the script file is the remedy");
  assert.equal(sh(`cat > release.sh <<'EOF'\ngit push --force origin release\nEOF`), null, "heredoc body is not run");
  assert.equal(sh("git push origin feat/x # not main"), null, "comment");
});

test("review regressions: bypasses inside control flow and variants", () => {
  for (const c of [
    "for b in a b; do git push -f origin $b; done",
    "(cd sub && git push --force origin x)",
    "git --no-pager commit --no-verify -m x",
    "gh -R o/r pr merge 5 --admin",
    "git commit -n -m x",
    "git commit --no-gpg-sign -m x",
    "git -c core.hooksPath=/dev/null commit -m x",
    "PAWSTACK_SKIP_CI_LOCAL=1 git push origin feat/x",
  ]) assert.equal(sh(c)?.rule, "no-bypass", c);
  assert.equal(sh("if git push origin main; then echo ok; fi")?.rule, "no-push-default");
  assert.equal(sh("git --no-pager commit --allow-empty -m x")?.rule, "ci-spend");
  assert.equal(sh("gh pr merge 5 --disable-auto"), null);
  assert.equal(sh("gh repo create o/x --internal"), null);
});

test("review regressions: push targets", () => {
  const onMain = ctx({ currentBranch: () => "main" });
  assert.equal(sh("git push origin HEAD", onMain)?.rule, "no-push-default");
  assert.equal(sh("git push -o ci.skip origin", onMain)?.rule, "no-push-default");
  assert.equal(sh("git push --all origin")?.rule, "no-push-default");
  const merged = ctx({ prForBranch: (b) => (b === "feat/x" ? { number: 7, state: "MERGED", pending: 0 } : null) });
  assert.equal(sh("git push origin feat/b", merged), null, "another branch");
  assert.equal(sh("git push origin v1.2.0", merged), null, "a tag");
  assert.equal(sh("git push origin :feat/a", merged), null, "a deletion");
  assert.equal(sh("git push origin feat/x", merged)?.rule, "merged-pr");
});

test("review regressions: background waits", () => {
  const bg = (c) => sh(c, ctx(), { run_in_background: true });
  assert.equal(bg("while :; do sleep 5; done")?.rule, "bounded-wait");
  assert.equal(bg("while ! grep -q DONE log; do sleep 5; done")?.rule, "bounded-wait");
  assert.equal(bg("bash -c 'until test -f done; do sleep 15; done'")?.rule, "bounded-wait", "quoted loop is still a loop");
  assert.equal(bg("n=0; until [ $n -ge 30 ] || test -f done; do n=$((n+1)); sleep 10; done"), null, "counted attempts");
  assert.equal(bg("timeout 600 tail -f build.log"), null);
});

test("review regressions: forge text", () => {
  assert.equal(sh(`gh pr create --title "feat: x" --body "Co-Authored-By: Claude <noreply@anthropic.com>"`), null);
  assert.equal(sh(`gh pr create --title "feat: x" --body "clone git@github.com:o/r.git"`), null);
  assert.equal(sh(`gh release create v1 --notes-file notes.md`, ctx({ readFile: () => "moves the private-pack loader" }))?.rule, "public-text");
  assert.equal(sh(`gh pr create --title "feat: x" --body-file - <<'EOF'\nthe private-pack loader\nEOF`)?.rule, "public-text");
  assert.equal(sh(`gh api 'search/commits?q=author-email:dev@corp.io'`), null, "a read is not public text");
  assert.equal(ps(`gh pr comment 3 --body ${WIN_USER}\\x.log`)?.rule, "public-text", "PowerShell keeps backslashes");
});

test("review regressions: SQL writes and leak patterns", () => {
  for (const q of ["WITH x AS (select 1) DELETE FROM t", "EXPLAIN ANALYZE DELETE FROM t", "DO $$ BEGIN DELETE FROM t; END $$", "SELECT * INTO newt FROM t", "select '--'; delete from t"]) {
    assert.ok(sqlWrites(q), q);
  }
  assert.equal(findLeak("cache at /home/runner/.cache", DEFAULT_LEAK_PATTERNS), null);
  assert.equal(findLeak("C:\\Users\\<you>\\repo", DEFAULT_LEAK_PATTERNS), null);
  assert.equal(findLeak(`${WIN_USER}\\repo`, DEFAULT_LEAK_PATTERNS)?.name, "Windows user path");
});

test("review regressions: worktree path after -b", () => {
  let seen;
  sh("git worktree add -b feat/x .worktrees/feat-x", ctx({ worktreePlace: (p) => { seen = p; return null; } }));
  assert.equal(seen, ".worktrees/feat-x");
});

test("review regressions: git pre-push checks only new commits, honours an empty allow file", () => {
  const root = mkdtempSync(join(tmpdir(), "pawstack-push-"));
  const remote = join(root, "remote.git"), dir = join(root, "work");
  const g = (cwd, ...a) => spawnSync("git", a, { cwd, encoding: "utf8" });
  try {
    g(root, "init", "-q", "--bare", "-b", "main", remote);
    g(root, "clone", "-q", remote, dir);
    g(dir, "config", "user.name", "someone else"); g(dir, "config", "user.email", "else@users.noreply.github.com");
    writeFileSync(join(dir, "a.txt"), "a\n"); g(dir, "add", "a.txt"); g(dir, "commit", "-qm", "a"); g(dir, "push", "-q", "origin", "main");
    g(dir, "config", "core.hooksPath", join(here, "..", "git").replace(/\\/g, "/"));
    mkdirSync(join(dir, ".pawstack"));
    writeFileSync(join(dir, ".pawstack", "identity"), "owner <1+owner@users.noreply.github.com>\n");
    g(dir, "config", "user.name", "owner"); g(dir, "config", "user.email", "1+owner@users.noreply.github.com");
    g(dir, "switch", "-qc", "feat");
    writeFileSync(join(dir, "b.txt"), "b\n"); g(dir, "add", "b.txt"); g(dir, "commit", "-qm", "b");
    const ok = g(dir, "push", "-q", "origin", "feat");
    assert.equal(ok.status, 0, ok.stderr); // the other author's commit is already on the remote
    g(dir, "switch", "-q", "main");
    writeFileSync(join(dir, "c.txt"), "c\n"); g(dir, "add", "c.txt"); g(dir, "commit", "-qm", "c");
    assert.notEqual(g(dir, "push", "-q", "origin", "main").status, 0, "default branch blocked");
    writeFileSync(join(dir, ".pawstack", "allow-default-push"), "");
    const allowed = g(dir, "push", "-q", "origin", "main");
    assert.equal(allowed.status, 0, allowed.stderr);
  } finally { rmSync(root, { recursive: true, force: true }); }
});
