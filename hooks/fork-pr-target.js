#!/usr/bin/env node
// PreToolUse, matcher "Bash". In a clone with an `upstream` remote, PRs and pushes go to the owner's fork (origin).
const { input, block, git } = require("./lib");
const inp = input();
const cmd = (inp.tool_input && inp.tool_input.command) || "";
const isPr = /\bgh\s+pr\s+create\b/.test(cmd);
const isPush = /\bgit\s+push\s+upstream\b/.test(cmd);
if (!isPr && !isPush) process.exit(0);

const slug = (url) => {
  const m = (url || "").match(/[:/]([^/:]+\/[^/]+?)(?:\.git)?$/);
  return m ? m[1].toLowerCase() : null;
};
const upstream = slug(git(["remote", "get-url", "upstream"], inp.cwd));
if (!upstream) process.exit(0);
const origin = slug(git(["remote", "get-url", "origin"], inp.cwd));
const fix = origin ? `Use \`--repo ${origin}\`.` : "Target the owner's fork.";

if (isPush) block("E13 fork-target", `Pushing to upstream (${upstream}) is blocked. Push to origin. ${fix}`);

const m = cmd.match(/(?:--repo|-R)[=\s]+["']?([^\s"']+)/);
if (!m) block("E13 fork-target", `This clone has an upstream remote (${upstream}); gh would default the PR there. ${fix}`);
if (m[1].toLowerCase() === upstream) block("E13 fork-target", `PR targets upstream (${upstream}). ${fix} Upstream PRs only on the owner's explicit word.`);
process.exit(0);
