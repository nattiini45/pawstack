#!/usr/bin/env node
// Claude Code hook entry: `node pawstack-hook.mjs` for PreToolUse, PostToolUse, Stop and SessionStart.
// Reads the event JSON on stdin, prints one JSON object or nothing, always exits 0.
// Any internal error lets the call through: a broken guard must not stop work.
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { isAbsolute, join, parse, relative, resolve, basename } from "node:path";
import { defaultBranch, git, loadTerms, readRepoFile, run } from "../lib.mjs";
import { preToolUse, sessionContext, stopCheck } from "./rules.mjs";

const out = (obj) => process.stdout.write(JSON.stringify(obj));

function stateFile(sessionId) {
  const dir = join(tmpdir(), "pawstack-hooks");
  mkdirSync(dir, { recursive: true });
  return join(dir, `${String(sessionId || "unknown").replace(/[^A-Za-z0-9_-]/g, "")}.json`);
}
function loadState(f) { try { return JSON.parse(readFileSync(f, "utf8")); } catch { return { agents: 0, touched: [] }; } }

// Read, change and write back in one step, through a rename, so a parallel hook never reads half a file.
// Two hooks racing can still lose one update; the counts are a guard, not a ledger.
function updateState(f, change) {
  const state = loadState(f);
  change(state);
  const tmp = `${f}.${process.pid}.tmp`;
  writeFileSync(tmp, JSON.stringify(state));
  renameSync(tmp, f);
  return state;
}

// Git Bash paths on Windows: `/c/x` is C:\x and `/tmp/x` is the temp folder; Node would read both under C:\.
function hostPath(p) {
  if (process.platform !== "win32") return p;
  const drive = p.match(/^\/([A-Za-z])(\/.*)?$/);
  if (drive) return `${drive[1].toUpperCase()}:${drive[2] || "/"}`;
  if (/^\/tmp(\/|$)/.test(p)) return join(tmpdir(), p.slice(4));
  return p;
}

function makeCtx(payload) {
  const cwd = payload.cwd || process.cwd();
  const sf = stateFile(payload.session_id);
  const top = git(cwd, "rev-parse", "--show-toplevel");
  let branchCache;
  return {
    cwd,
    platform: process.platform,
    terms: loadTerms(top || cwd),
    fanoutLimit: Number(process.env.PAWSTACK_FANOUT_LIMIT) || 10,
    currentBranch: () => (branchCache ??= git(cwd, "branch", "--show-current") || null),
    defaultBranch: () => defaultBranch(cwd),
    allowDefaultPush: () => !!top && existsSync(join(top, ".pawstack", "allow-default-push")),
    prForBranch: (branch) => {
      const raw = run("gh", ["pr", "view", branch, "--json", "number,state,statusCheckRollup"], cwd, 10000);
      if (!raw) return null;
      try {
        const pr = JSON.parse(raw);
        const pending = (pr.statusCheckRollup || []).filter((c) => (c.status && c.status !== "COMPLETED") || c.state === "PENDING").length;
        return { number: pr.number, state: pr.state, pending };
      } catch { return null; }
    },
    repoChecksTitle: () => {
      if (!top) return false;
      const names = run("git", ["ls-files", ".github/workflows"], top) || "";
      return names.split("\n").some((n) => /title/i.test(n) || /semantic-pull-request|pr-title/i.test(readRepoFile(top, n) || ""));
    },
    worktreePlace: (p) => {
      const abs = resolve(cwd, hostPath(p));
      const root = parse(abs).root;
      const rel = relative(root, abs).split(/[\\/]/).filter(Boolean);
      if (rel.length <= 1) return `Worktree at a drive or filesystem root (${abs}). Use the repo's worktree folder.`;
      const fixed = top && readRepoFile(top, ".pawstack/worktree-root");
      if (fixed) {
        const want = resolve(top, fixed.trim());
        const r = relative(want, abs);
        if (r.startsWith("..") || isAbsolute(r)) return `This repo keeps worktrees under ${fixed.trim()}. Add it there.`;
      }
      return null;
    },
    readFile: (p) => { try { return readFileSync(resolve(cwd, hostPath(p)), "utf8"); } catch { return null; } },
    profilePinsModel: (type) => {
      for (const dir of [join(top || cwd, ".claude", "agents"), join(homedir(), ".claude", "agents")]) {
        const text = (() => { try { return readFileSync(join(dir, `${type}.md`), "utf8"); } catch { return null; } })();
        if (text) return /^model:\s*\S+/m.test(text.split(/^---\s*$/m)[1] || "");
      }
      return false;
    },
    bumpAgents: (n) => updateState(sf, (s) => { s.agents = (s.agents || 0) + n; }).agents,
    recordTouched: (p) => { if (p) updateState(sf, (s) => { s.touched = s.touched || []; if (!s.touched.includes(p)) s.touched.push(p); }); },
    touchedUncommitted: () => {
      const state = loadState(sf);
      if (!top || !state.touched?.length) return [];
      // -z: paths unquoted, nothing trimmed; a rename's old path follows as its own entry and is skipped.
      const entries = (git(top, "status", "--porcelain", "-z", "--untracked-files=all") || "").split("\0");
      const dirty = new Set(entries.filter((e) => e.length > 3 && e[2] === " ").map((e) => resolve(top, e.slice(3))));
      return state.touched.filter((p) => dirty.has(resolve(p))).map((p) => relative(top, p) || basename(p));
    },
    unpushedCommits: () => {
      if (!top) return 0;
      const n = git(top, "rev-list", "--count", "@{upstream}..HEAD");
      if (n !== null) return Number(n);
      const b = git(top, "branch", "--show-current");
      const d = defaultBranch(top);
      if (!b || !d || b === d) return 0;
      return Number(git(top, "rev-list", "--count", `origin/${d}..HEAD`) || 0);
    },
  };
}

function sessionInfo(cwd) {
  const top = git(cwd, "rev-parse", "--show-toplevel");
  if (!top) return { repo: false };
  const fetched = run("git", ["fetch", "--prune", "--quiet"], top, 15000) !== null;
  const branch = git(top, "branch", "--show-current");
  const counts = (range) => {
    const r = git(top, "rev-list", "--left-right", "--count", range);
    if (!r) return [0, 0];
    const [a, b] = r.split(/\s+/).map(Number);
    return [a, b];
  };
  const upstream = git(top, "rev-parse", "--abbrev-ref", "@{upstream}");
  const track = git(top, "for-each-ref", "--format=%(upstream:track)", `refs/heads/${branch}`) || "";
  const [, behind] = upstream ? counts("HEAD...@{upstream}") : [0, 0];
  const d = defaultBranch(top);
  const [defaultAhead, defaultBehind] = d && git(top, "rev-parse", "--verify", "--quiet", `refs/heads/${d}`) ? counts(`${d}...origin/${d}`) : [0, 0];
  const dirty = (git(top, "status", "--porcelain") || "").split("\n").filter(Boolean).length;
  return { repo: true, fetched, branch, behind, upstreamGone: /gone/.test(track), defaultBranch: d, defaultAhead, defaultBehind, dirty };
}

let raw = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (c) => (raw += c));
process.stdin.on("end", () => {
  try {
    const payload = JSON.parse(raw || "{}");
    const event = payload.hook_event_name;
    if (event === "PreToolUse") {
      const v = preToolUse(payload, makeCtx(payload));
      if (v) out({ hookSpecificOutput: { hookEventName: "PreToolUse", permissionDecision: v.decision, permissionDecisionReason: v.reason } });
    } else if (event === "PostToolUse") {
      const p = payload.tool_input?.file_path || payload.tool_input?.notebook_path;
      if (p) makeCtx(payload).recordTouched(resolve(payload.cwd || process.cwd(), hostPath(p)));
    } else if (event === "Stop") {
      const reason = stopCheck(payload, makeCtx(payload));
      if (reason) out({ decision: "block", reason });
    } else if (event === "SessionStart") {
      const ctx = sessionContext(payload, sessionInfo(payload.cwd || process.cwd()));
      if (ctx) out({ hookSpecificOutput: { hookEventName: "SessionStart", additionalContext: ctx } });
    }
  } catch {
    // Fail open.
  }
  process.exit(0);
});
