#!/usr/bin/env node
// PreToolUse, matcher "Bash". Blocks blanket staging; lists what is dirty so the agent can stage by name.
const { input, block, git } = require("./lib");
const inp = input();
const cmd = (inp.tool_input && inp.tool_input.command) || "";

const blanketAdd = /\bgit\s+add\s+(?:[^|;&]*\s)?(?:-A|--all|\.)(?=\s|$|[;&|])/;
const commitAll = /\bgit\s+commit\s+(?:[^|;&]*\s)?-(?!-)[a-zA-Z]*a[a-zA-Z]*\b/;
if (!blanketAdd.test(cmd) && !commitAll.test(cmd)) process.exit(0);

const status = git(["status", "--porcelain"], inp.cwd) || "";
const lines = status.split("\n").filter(Boolean);
const shown = lines.slice(0, 30).join("\n");
const more = lines.length > 30 ? `\n…and ${lines.length - 30} more` : "";
block("E12 stage-by-name",
  "Blanket staging is blocked. Sort these into this change / earlier work / local-only, then `git add <path> …` by name:\n" +
  (shown || "(working tree clean)") + more);
