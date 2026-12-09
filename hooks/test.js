#!/usr/bin/env node
// node hooks/test.js — every hook must be shown able to fire and able to stay quiet.
const { spawnSync, execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "pawstack-test-"));
const g = (...a) => execFileSync("git", a, { cwd: tmp, stdio: "ignore" });
g("init", "-q");
g("remote", "add", "origin", "https://github.com/owner/fork.git");
g("remote", "add", "upstream", "https://github.com/canon/project.git");
fs.writeFileSync(path.join(tmp, "dirty.txt"), "x");

const sid = "test-" + process.pid;
const run = (hook, payload) => {
  const r = spawnSync(process.execPath, [path.join(__dirname, hook)], {
    input: JSON.stringify({ session_id: sid, cwd: tmp, ...payload }), encoding: "utf8",
  });
  return { code: r.status, out: r.stdout, err: r.stderr };
};
const bash = (command) => ({ hook_event_name: "PreToolUse", tool_name: "Bash", tool_input: { command } });

let fail = 0;
const expect = (name, r, code, re) => {
  const ok = r.code === code && (!re || re.test(r.err + r.out));
  if (!ok) fail++;
  console.log(`${ok ? "ok  " : "FAIL"} ${name} (exit ${r.code})`);
  if (!ok) console.log("     ", (r.err + r.out).slice(0, 300));
};

expect("stage: git add -A blocks", run("stage-by-name.js", bash("git add -A")), 2, /E12.*dirty\.txt/s);
expect("stage: git add . blocks", run("stage-by-name.js", bash("git add . && git commit -m x")), 2, /E12/);
expect("stage: commit -am blocks", run("stage-by-name.js", bash('git commit -am "x"')), 2, /E12/);
expect("stage: add by name passes", run("stage-by-name.js", bash("git add src/a.ts ./b.ts")), 0);
expect("stage: commit --amend passes", run("stage-by-name.js", bash("git commit --amend -m x")), 0);

expect("fork: pr without --repo blocks", run("fork-pr-target.js", bash("gh pr create --title t")), 2, /E13.*owner\/fork/s);
expect("fork: pr to upstream blocks", run("fork-pr-target.js", bash("gh pr create -R canon/project")), 2, /E13/);
expect("fork: push upstream blocks", run("fork-pr-target.js", bash("git push upstream main")), 2, /E13/);
expect("fork: pr to fork passes", run("fork-pr-target.js", bash("gh pr create --repo owner/fork")), 0);
expect("fork: unrelated passes", run("fork-pr-target.js", bash("git status")), 0);

const f = { file_path: "src/x.ts" };
expect("reread: first edit passes", run("edit-reread.js", { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: f }), 0);
run("edit-reread.js", { hook_event_name: "PostToolUseFailure", tool_name: "Edit", tool_input: f, error: "Failed to edit, 0 occurrences found for old_string" });
expect("reread: retry after failure blocks", run("edit-reread.js", { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: f }), 2, /E14/);
run("edit-reread.js", { hook_event_name: "PostToolUse", tool_name: "Read", tool_input: f });
expect("reread: edit after Read passes", run("edit-reread.js", { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: f }), 0);
run("edit-reread.js", { hook_event_name: "PostToolUseFailure", tool_name: "Edit", tool_input: f, error: "permission denied" });
expect("reread: unrelated failure ignored", run("edit-reread.js", { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: f }), 0);

const p = (prompt) => run("prompt-context.js", { hook_event_name: "UserPromptSubmit", prompt });
expect("prompt: question gets context", p("Why does the build take so long?"), 0, /E15.*question/);
expect("prompt: request is quiet", p("Please fix the build so it is faster?"), 0, /^$/);
expect("prompt: retry gets context", p("Please fix the build so it is faster?"), 0, /E15.*Retry/);
expect("prompt: plain go is quiet", p("go ahead with option B"), 0, /^$/);

const s = (msg, active = false) => run("stop-prose-question.js", { hook_event_name: "Stop", last_assistant_message: msg, stop_hook_active: active });
expect("stop: prose question blocks", s("Done with A. Should I also migrate B?"), 2, /E16/);
expect("stop: plain report passes", s("Merged #12; read back state MERGED."), 0);
expect("stop: active flag never loops", s("Should I continue?", true), 0);

fs.rmSync(tmp, { recursive: true, force: true });
for (const f of fs.readdirSync(path.join(os.tmpdir(), "pawstack-hooks"))) if (f.includes(sid)) fs.rmSync(path.join(os.tmpdir(), "pawstack-hooks", f));
console.log(fail ? `${fail} failed` : "all passed");
process.exit(fail ? 1 : 0);
