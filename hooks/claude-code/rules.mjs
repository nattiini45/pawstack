// pawstack rules for Claude Code hooks. Pure: everything outside the call comes in through `ctx`,
// so the tests can fake git, gh and the file system. Each rule names the failure it prevents.
import {
  CONVENTIONAL_TITLE, DEFAULT_LEAK_PATTERNS, findLeak, flagValue, ghArgs, gitArgs, hasFlag,
  heredocBodies, positionals, segments, sqlWrites, stripHeredocBodies, stripQuotedAndHeredocs,
} from "../lib.mjs";

const deny = (rule, reason) => ({ decision: "deny", rule, reason: `[pawstack ${rule}] ${reason}` });
const ask = (rule, reason) => ({ decision: "ask", rule, reason: `[pawstack ${rule}] ${reason}` });

const PS_TOKENS = /\b(Get-ChildItem|Select-String|Select-Object|ForEach-Object|Where-Object|Test-Path|Remove-Item|Get-Content|Set-Content|Out-File|Write-Host|New-Item|Set-Location|Start-Sleep)\b|\$env:[A-Za-z_]|(^|[;&|]\s*)cd\s+\/d\s/m;
const SHARED_BRANCHES = /^(main|master)$/;

// ---------- Bash / PowerShell ----------

const INTERPRETER = /(?:^|[\s;&|(])(?:python3?|py|node|deno|bun)(?:\.exe)?(?=\s|$)/;
const PUSH_VALUED = ["-o", "--push-option", "--repo", "--receive-pack", "--exec"];

export function checkShell(tool, input, ctx) {
  const cmd = String(input.command || "");
  const shellText = stripHeredocBodies(cmd);
  const code = stripQuotedAndHeredocs(cmd);
  const hits = [];

  // Windows: PowerShell syntax sent to the Bash tool (36 sessions of parse errors; most frequent tool-error class).
  if (tool === "Bash" && PS_TOKENS.test(code)) {
    hits.push(deny("shell-mismatch", "PowerShell or cmd syntax sent to the Bash tool. Use the PowerShell tool, or POSIX commands here."));
  }

  // Long inline scripts break on quoting (heredoc EOF errors in 7+ sessions); a file in scratch does not.
  // Only a heredoc fed to an interpreter counts: `cat > gen.py <<EOF` is the remedy, not the problem.
  for (const h of heredocBodies(cmd)) {
    if (INTERPRETER.test(h.head.split("<<")[0]) && h.body.split("\n").length > 40) {
      hits.push(deny("inline-script", "An inline script over 40 lines. Write it to the session scratch folder and run the file."));
      break;
    }
  }

  // Unbounded background waits outlived their sessions (an 87 h log-grep loop, 2,143 stuck adb clients).
  // Read with quotes kept: `bash -c 'until ...'` is still a loop.
  if (input.run_in_background) {
    if (/\btail\s+-[a-zA-Z]*f/.test(shellText) && !/\btimeout\s+\S+\s+tail\b/.test(shellText)) {
      hits.push(deny("bounded-wait", "`tail -f` in the background never exits. Wait on the process or a file with a timeout."));
    } else if (/\buntil\b|\bwhile\s+(?:true\b|:|!)/.test(shellText) &&
        !/\btimeout\s+\d|\bdeadline\b|\bSECONDS\b|\$\(\(\s*[A-Za-z_]+\s*[-+<>]|\s-(?:ge|gt|le|lt)\s+\d/i.test(shellText)) {
      hits.push(deny("bounded-wait", "A background loop with no hard stop. Wrap it in `timeout <s>` or count attempts, and exit on the process's exit code, not a log line."));
    }
  }

  // The owner's override switches are set in the owner's shell, not by the agent.
  if (/\bPAWSTACK_(?:SKIP_CI_LOCAL|ALLOW_DEFAULT_PUSH)\s*=/.test(code)) {
    hits.push(deny("no-bypass", "PAWSTACK_SKIP_CI_LOCAL and PAWSTACK_ALLOW_DEFAULT_PUSH are for the owner's own shell."));
  }

  for (const seg of segments(shellText, { ps: tool === "PowerShell" })) {
    const bin = seg[0].replace(/\.exe$/i, "");
    const g = bin === "git" ? gitArgs(seg.slice(1)) : [];
    const h = bin === "gh" ? ghArgs(seg.slice(1)) : [];

    // Bypasses baked into scripts: --admin merges, hook skips, unsigned commits, force pushes.
    if (bin === "git") {
      if (hasFlag(seg, ["--no-verify"]) || (g[0] === "commit" && hasFlag(g, ["-n"])) || seg.some((t) => /^core\.hooksPath=/i.test(t))) {
        hits.push(deny("no-bypass", "Skipping the repo's hooks (`--no-verify`, `-n`, `core.hooksPath=`). Fix what the hook reports."));
      }
      if (hasFlag(seg, ["--no-gpg-sign"]) || seg.some((t) => /^commit\.gpgsign=false$/i.test(t))) hits.push(deny("no-bypass", "Commit signing is not switched off from an agent shell."));
      if (g[0] === "push" && (hasFlag(g, ["--force", "-f"]) || g.slice(1).some((t) => t.startsWith("+")))) {
        hits.push(deny("no-bypass", "Force-push. Use `--force-with-lease` on your own branch, never on a shared one."));
      }
    }

    // Empty commits rerun every paid workflow ("it triggers ALL actions again ... that costs a lot").
    if (bin === "git" && g[0] === "commit" && hasFlag(g, ["--allow-empty"])) {
      hits.push(deny("ci-spend", "Empty commits rerun all CI. Tell the owner the reviewer did not run; they rerun it."));
    }

    // Pushes: to the default branch, to a PR that already merged, or while the last round's checks run.
    if (bin === "git" && g[0] === "push" && !hasFlag(g, ["--delete", "-d", "--dry-run", "-n"])) {
      const branch = ctx.currentBranch();
      const refspecs = positionals(g.slice(1), PUSH_VALUED).slice(1);
      const dsts = refspecs.length ? refspecs.map((r) => {
        const s = r.replace(/^\+/, "");
        if (s.startsWith(":")) return null; // deletion
        let d = s.includes(":") ? s.split(":").pop() : s;
        if (d === "HEAD" || d === "@") d = branch;
        return d && !d.startsWith("refs/tags/") ? d.replace(/^refs\/heads\//, "") : null;
      }) : (hasFlag(g, ["--tags"]) ? [] : [branch]);
      const def = ctx.defaultBranch();
      const shared = (b) => !!b && (SHARED_BRANCHES.test(b) || b === def);
      if (hasFlag(g, ["--all", "--mirror", "--branches"]) || dsts.some(shared)) {
        if (!ctx.allowDefaultPush()) hits.push(ask("no-push-default", "Push to the default branch. Normally a branch and a PR; if this repo deploys from it, this push is a deploy."));
      } else {
        for (const d of new Set(dsts.filter(Boolean))) {
          const pr = ctx.prForBranch(d);
          if (pr && pr.state !== "OPEN") hits.push(deny("merged-pr", `PR #${pr.number} for ${d} is ${pr.state.toLowerCase()}. Branch again from origin's default for a follow-up.`));
          else if (pr && pr.pending > 0) hits.push(ask("one-push-per-round", `${pr.pending} check(s) still run on PR #${pr.number}'s head. Collect the whole round, then push once.`));
        }
      }
    }

    if (bin === "gh" && h[0] === "pr" && h[1] === "merge" && !hasFlag(h, ["--disable-auto"])) {
      if (hasFlag(h, ["--admin"])) hits.push(deny("no-bypass", "`--admin` skips branch protection. Merges go through the checks or to the owner."));
      else if (!hasFlag(h, ["--match-head-commit"])) hits.push(deny("merge-pin", "Pin the merge to the head you verified: `--match-head-commit <sha>`."));
      if (hasFlag(h, ["--auto"])) hits.push(ask("merge-go", "Arming auto-merge is a merge. It needs the owner's word for this PR."));
    }

    // Repos stay private unless the owner says otherwise.
    if (bin === "gh" && h[0] === "repo" && h[1] === "create" && (!hasFlag(h, ["--private", "--internal"]) || hasFlag(h, ["--public"]))) {
      hits.push(deny("repo-private", "New repos are created with `--private`. Going public is the owner's call."));
    }
    if (bin === "gh" && ((h[0] === "repo" && h[1] === "edit" && /public/i.test(flagValue(h, ["--visibility"]) || "")) ||
        (h[0] === "api" && h.some((t) => /^(private=false|visibility=public)$/i.test(t))))) {
      hits.push(deny("repo-private", "Changing a repo to public is the owner's call."));
    }

    // Private facts in public text: PR and issue bodies, comments, release notes, merge messages, repo settings.
    const apiWrite = h[0] === "api" && (hasFlag(h, ["-f", "-F", "--field", "--raw-field", "--input"]) || /^(POST|PATCH|PUT)$/i.test(flagValue(h, ["-X", "--method"]) || ""));
    if (bin === "gh" && ((["pr", "issue", "release"].includes(h[0]) && ["create", "edit", "comment", "review", "merge"].includes(h[1])) || apiWrite || (h[0] === "repo" && h[1] === "edit"))) {
      let text = seg.join(" ");
      const files = h[0] === "api" ? [flagValue(h, ["--input"])] : [flagValue(h, ["--body-file", "--notes-file", "-F"])];
      for (const f of files) if (f && f !== "-") text += "\n" + (ctx.readFile(f) || "");
      for (const b of heredocBodies(cmd)) text += "\n" + b.body; // `--body-file - <<EOF` and "$(cat <<EOF ...)"
      const leak = findLeak(text, ctx.terms.concat(DEFAULT_LEAK_PATTERNS));
      if (leak) hits.push(deny("public-text", `${leak.name} in text bound for the forge ("${leak.match.slice(0, 60)}"). Remove it; PR edit history keeps old text.`));
    }

    // PR titles fail the repo's Conventional Commits check, one CI round each time.
    if (bin === "gh" && h[0] === "pr" && (h[1] === "create" || h[1] === "edit") && ctx.repoChecksTitle()) {
      const title = flagValue(h, ["--title", "-t"]);
      if (title !== null && !CONVENTIONAL_TITLE.test(title)) hits.push(deny("pr-title", `This repo checks PR titles. "${title}" is not Conventional Commits (type(scope): summary).`));
    }

    // Worktrees at a drive root or outside the agreed folder; junctioned node_modules emptied the main checkout.
    if (bin === "git" && g[0] === "worktree" && g[1] === "add") {
      const path = positionals(g.slice(2), ["-b", "-B", "--reason"])[0];
      const verdict = path && ctx.worktreePlace(path, tool);
      if (verdict) hits.push(deny("worktree-place", verdict));
    }
    if (/node_modules/i.test(seg.join(" ")) && (/^mklink$/i.test(bin) || (bin === "cmd" && /mklink/i.test(seg.join(" "))) ||
        (/^New-Item$/i.test(bin) && /Junction|SymbolicLink/i.test(seg.join(" "))))) {
      hits.push(deny("worktree-place", "Never link node_modules into a worktree: an install through the link empties the main checkout. Install in the worktree."));
    }

    // Hosted database changes outside the reviewed path.
    const [, sub, sub2] = seg;
    if (bin === "supabase" && ((sub === "db" && (sub2 === "push" || (sub2 === "reset" && hasFlag(seg, ["--linked"])))) || (sub === "migration" && sub2 === "repair"))) {
      hits.push(ask("db-change", `\`supabase ${sub} ${sub2}\` changes a hosted database. Owner's go, and the db-change skill's steps first.`));
    }
  }
  return pick(hits);
}

// ---------- MCP database tools ----------

export function checkMcp(tool, input) {
  if (/__apply_migration$/.test(tool)) {
    return deny("db-change", "Migrations are files in the repo, applied through the migration tool on the owner's go. An apply through the connector leaves history drift.");
  }
  if (/__execute_sql$/.test(tool)) {
    const verb = sqlWrites(String(input.query || input.sql || ""));
    if (verb) return ask("db-change", `${verb} through the SQL connector writes to the live database. Schema changes go in a migration file; a data write needs the owner's go.`);
  }
  return null;
}

// ---------- subagents ----------

export function checkAgent(tool, input, ctx) {
  const hits = [];
  if (tool === "Agent") {
    const type = input.subagent_type || "general-purpose";
    if (type !== "fork" && !input.model && !ctx.profilePinsModel(type)) {
      return deny("subagent-model", `Name the model for this ${type} agent (from the owner's model table). An omitted model inherits the session's, which burned weekly limits.`);
    }
    const n = ctx.bumpAgents(1); // only spawns that go ahead count
    if (crossed(n, 1, ctx.fanoutLimit)) hits.push(ask("fan-out", `This session has started ${n} agents. More needs the owner's number (agents × model).`));
  }
  if (tool === "Workflow") {
    const script = String(input.script || "");
    const calls = (script.match(/\bagent\s*\(/g) || []).length;
    if (calls && !/\bmodel\s*:/.test(script)) return deny("subagent-model", "Workflow agents need `model:` in their options. An omitted model inherits the session's.");
    const after = calls ? ctx.bumpAgents(calls) : 0;
    if (calls && crossed(after, calls, ctx.fanoutLimit)) hits.push(ask("fan-out", `With this workflow the session passes ${ctx.fanoutLimit} agents. State agents × rounds × model and get the owner's number.`));
  }
  return pick(hits);
}

// ---------- file tools ----------

export function checkFile(tool, input, ctx) {
  const p = String(input.file_path || input.notebook_path || "");
  if (ctx.platform === "win32" && /^\/tmp\//.test(p)) {
    return deny("windows-tmp", "On Windows, /tmp is not the same folder for every program. Use the session scratch folder.");
  }
  return null;
}

// Did the count pass a multiple of the limit with this step (from n - step to n)?
const crossed = (n, step, limit) => Math.floor(n / limit) > Math.floor((n - step) / limit);

// Strongest verdict wins: deny over ask. Reasons of the same strength are joined.
function pick(hits) {
  if (!hits.length) return null;
  const top = hits.some((h) => h.decision === "deny") ? "deny" : "ask";
  const chosen = hits.filter((h) => h.decision === top);
  return { decision: top, rule: chosen.map((h) => h.rule).join(","), reason: [...new Set(chosen.map((h) => h.reason))].join("\n") };
}

export function preToolUse(payload, ctx) {
  const tool = payload.tool_name || "";
  const input = payload.tool_input || {};
  if (tool === "Bash" || tool === "PowerShell") return checkShell(tool, input, ctx);
  if (tool.startsWith("mcp__")) return checkMcp(tool, input);
  if (tool === "Agent" || tool === "Workflow") return checkAgent(tool, input, ctx);
  if (["Read", "Write", "Edit", "MultiEdit", "NotebookEdit"].includes(tool)) return checkFile(tool, input, ctx);
  return null;
}

// ---------- Stop: what this session leaves behind ----------

// Returns a block reason, or null. Blocks once (stop_hook_active stops a loop).
export function stopCheck(payload, ctx) {
  if (payload.stop_hook_active) return null;
  const lines = [];
  const running = (payload.background_tasks || []).filter((t) => !t.status || /run|pending|start/i.test(String(t.status)));
  if (running.length) lines.push(`${running.length} background task(s) still running: ${running.map((t) => t.description || t.name || t.command || t.id).slice(0, 5).join("; ")}.`);
  const dirty = ctx.touchedUncommitted();
  if (dirty.length) lines.push(`${dirty.length} file(s) you edited are uncommitted: ${dirty.slice(0, 6).join(", ")}${dirty.length > 6 ? ", ..." : ""}.`);
  const unpushed = ctx.unpushedCommits();
  if (unpushed > 0) lines.push(`${unpushed} commit(s) on this branch are not pushed.`);
  if (!lines.length) return null;
  return `[pawstack stop-check] Before you stop: ${lines.join(" ")} Stop or keep each one on purpose, and name what stays in your report (worker.md items 5 and 9).`;
}

// ---------- SessionStart: where am I, and is my base current ----------

export function sessionContext(payload, info) {
  const lines = [];
  if (info.repo) {
    lines.push(`pawstack: repo on branch ${info.branch || "(detached)"}; ${info.fetched ? "fetched just now" : "fetch failed (offline?), remote refs may be stale"}.`);
    if (info.behind > 0) lines.push(`Branch is ${info.behind} commit(s) behind its upstream. Fast-forward before building on it.`);
    if (info.upstreamGone) lines.push("Branch's upstream is gone (its PR likely merged). Start new work on a fresh branch from origin's default.");
    if (info.defaultBehind > 0) lines.push(`Local ${info.defaultBranch} is ${info.defaultBehind} commit(s) behind origin/${info.defaultBranch}.`);
    if (info.defaultAhead > 0 && info.defaultBehind > 0) lines.push(`Local ${info.defaultBranch} has diverged (${info.defaultAhead} local-only). Park those commits on a branch before fast-forwarding.`);
    if (info.dirty > 0) lines.push(`${info.dirty} uncommitted path(s) in the tree: someone's work in progress, not yours to discard.`);
  }
  if (payload.source === "compact") {
    lines.push("Context was just compacted: answers the owner gave earlier may be gone from chat. Read the project's handoff or decision log before asking again.");
  }
  return lines.length ? lines.join("\n") : null;
}
