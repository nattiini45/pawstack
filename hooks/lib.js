const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");

exports.input = () => {
  try { return JSON.parse(fs.readFileSync(0, "utf8") || "{}"); } catch { return {}; }
};

// Every block names its rule and the fix: a bare exit 2 is a bug (rules-table E11).
exports.block = (id, msg) => {
  process.stderr.write(`[pawstack ${id}] ${msg}\n`);
  process.exit(2);
};

exports.context = (event, text) => {
  process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: event, additionalContext: text } }));
  process.exit(0);
};

exports.git = (args, cwd) => {
  try {
    return execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch { return null; }
};

const stateDir = path.join(os.tmpdir(), "pawstack-hooks");
exports.loadState = (sid, name) => {
  try { return JSON.parse(fs.readFileSync(path.join(stateDir, `${name}-${sid}.json`), "utf8")); } catch { return {}; }
};
exports.saveState = (sid, name, data) => {
  fs.mkdirSync(stateDir, { recursive: true });
  fs.writeFileSync(path.join(stateDir, `${name}-${sid}.json`), JSON.stringify(data));
};

exports.filePath = (inp) => {
  const t = inp.tool_input || {};
  const p = t.file_path || t.path || t.target_file || process.env.QODER_TOOL_INPUT_FILE_PATH || "";
  if (!p) return "";
  const abs = path.resolve(inp.cwd || process.cwd(), p);
  return process.platform === "win32" ? abs.toLowerCase() : abs;
};
