// Shared helpers for the pawstack hooks (Claude Code hooks and git hooks).
// Pure functions first, then thin git/gh wrappers that fail open (return null) on any error.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

// ---------- shell parsing ----------

// `<<EOF`, `<<-'EOF'`, but not the `<<<` here-string.
const HEREDOC_START = /(?<!<)<<(?!<)-?\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\1/;

// Remove heredoc bodies only, keeping the lines the shell parses.
export function stripHeredocBodies(cmd) {
  const out = [];
  let endTag = null;
  for (const line of cmd.split(/\r?\n/)) {
    if (endTag !== null) {
      if (line.trim() === endTag) endTag = null;
      continue;
    }
    const m = line.match(HEREDOC_START);
    if (m) endTag = m[2];
    out.push(line);
  }
  return out.join("\n");
}

// Remove heredoc bodies, then quoted strings (left to right, so an apostrophe inside "..." stays inside).
export function stripQuotedAndHeredocs(cmd) {
  return stripHeredocBodies(cmd).replace(/'[^']*'|"(?:\\.|[^"\\])*"/g, (m) => (m[0] === "'" ? "''" : '""'));
}

// Heredoc bodies with the line that opens them, e.g. `python - <<'EOF'`.
export function heredocBodies(cmd) {
  const res = [];
  const re = /(\S+)[^\n]*?(?<!<)<<(?!<)-?\s*(['"]?)([A-Za-z_][A-Za-z0-9_]*)\2[^\n]*\n([\s\S]*?)\n\s*\3\s*(?:\n|$)/g;
  let m;
  while ((m = re.exec(cmd))) res.push({ head: m[0].split("\n")[0], body: m[4] });
  return res;
}

// Split a command line into tokens; operators (&& || ; | newline) become their own tokens.
// `ps: true` reads PowerShell: backslash is literal, backtick escapes, and only "..." takes escapes.
export function tokenize(cmd, { ps = false } = {}) {
  const tokens = [];
  let cur = "";
  let quote = null;
  let has = false;
  const esc = ps ? "`" : "\\";
  const push = () => { if (has) tokens.push(cur); cur = ""; has = false; };
  for (let i = 0; i < cmd.length; i++) {
    const c = cmd[i];
    if (quote) {
      if (c === quote) quote = null;
      else if (ps && c === "`" && quote === '"' && i + 1 < cmd.length) cur += cmd[++i];
      else if (!ps && c === "\\" && quote === '"' && /[$`"\\]/.test(cmd[i + 1] || "")) cur += cmd[++i];
      else cur += c;
      continue;
    }
    if (c === "'" || c === '"') { quote = c; has = true; continue; }
    if (c === "#" && !has) { while (i + 1 < cmd.length && cmd[i + 1] !== "\n") i++; continue; }
    if (c === esc && cmd[i + 1] === "\n") { i++; continue; }
    if (c === esc && i + 1 < cmd.length) { cur += cmd[++i]; has = true; continue; }
    if (/\s/.test(c) && c !== "\n") { push(); continue; }
    if (c === "\n" || c === ";") { push(); tokens.push(";"); continue; }
    if (c === "&" && cmd[i + 1] === "&") { push(); tokens.push("&&"); i++; continue; }
    if (c === "|" && cmd[i + 1] === "|") { push(); tokens.push("||"); i++; continue; }
    if (c === "|") { push(); tokens.push("|"); continue; }
    cur += c; has = true;
  }
  push();
  return tokens;
}

const SHELL_KEYWORDS = new Set(["if", "then", "else", "elif", "do", "while", "until", "!", "time", "exec", "command", "{", "}", "(", ")", "&"]);

// Commands of a line, each as a token array without leading keywords, subshell parens or env assignments.
export function segments(cmd, opts) {
  const segs = [];
  let cur = [];
  for (const t of tokenize(cmd, opts)) {
    if ([";", "&&", "||", "|"].includes(t)) { if (cur.length) segs.push(cur); cur = []; }
    else cur.push(t);
  }
  if (cur.length) segs.push(cur);
  return segs.map((s) => {
    s = s.map((t) => t.replace(/^[({]+/, "").replace(/[)}]+$/, "")).filter((t) => t !== "");
    let i = 0;
    while (i < s.length && (SHELL_KEYWORDS.has(s[i]) || /^[A-Za-z_][A-Za-z0-9_]*=/.test(s[i]))) i++;
    return s.slice(i);
  }).filter((s) => s.length);
}

// Value of a flag in a token list: --flag value, --flag=value, or a short alias.
export function flagValue(tokens, names) {
  for (let i = 0; i < tokens.length; i++) {
    for (const n of names) {
      if (tokens[i] === n && i + 1 < tokens.length) return tokens[i + 1];
      if (tokens[i].startsWith(n + "=")) return tokens[i].slice(n.length + 1);
    }
  }
  return null;
}

export const hasFlag = (tokens, names) => tokens.some((t) => names.some((n) => t === n || t.startsWith(n + "=")));

// Arguments from the subcommand on, after the tool's global options (`git -C dir --no-pager`, `gh -R o/r`).
// `valued` lists the global options that take a separate value.
function afterGlobals(args, valued) {
  let i = 0;
  while (i < args.length && args[i].startsWith("-")) i += valued.includes(args[i]) ? 2 : 1;
  return args.slice(i);
}
export const gitArgs = (args) => afterGlobals(args, ["-c", "-C", "--git-dir", "--work-tree", "--namespace", "--exec-path"]);
export const ghArgs = (args) => afterGlobals(args, ["-R", "--repo", "--hostname"]);

// Positionals of an argument list, skipping options and the values of `valued` options.
export function positionals(args, valued = []) {
  const out = [];
  for (let i = 0; i < args.length; i++) {
    if (valued.includes(args[i])) { i++; continue; }
    if (!args[i].startsWith("-")) out.push(args[i]);
  }
  return out;
}

// ---------- text checks ----------

// Local user paths: wrong in any repo file or forge text.
export const PATH_LEAK_PATTERNS = [
  // Escaped paths (doubled backslashes) count: JSON and source files leak them too. Placeholders (`<you>`) and
  // CI or container accounts are not a person's path.
  { name: "Windows user path", re: /[A-Za-z]:[\\/]+Users[\\/]+(?!(?:runneradmin|runner|Public|Default|ContainerAdministrator|ContainerUser)\b)[A-Za-z0-9][^\\/\s"'`<>]*/i },
  { name: "home directory path", re: /(?:^|[\s"'`(=])\/(?:home|Users)\/(?!(?:runner|ubuntu|node|vscode|codespace|linuxbrew|Shared)\/)[A-Za-z][^/\s"'`<>]*\//m },
];

// Forge text (PR and issue bodies, comments) also gets IPs and personal emails; code may hold those on purpose.
export const DEFAULT_LEAK_PATTERNS = [
  ...PATH_LEAK_PATTERNS,
  { name: "private IP address", re: /\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b/ },
  { name: "personal email address", re: /\b(?!(?:no-?reply|git)@)[A-Za-z0-9._%+-]+@(?![A-Za-z0-9.-]*noreply)(?!example\.(?:com|org))[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b/ },
];

// Term list: one entry per line, `#` comments, `re:` prefix for a regex, otherwise a case-insensitive literal.
export function parseTerms(text) {
  return text.split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith("#")).map((l) => {
    if (l.startsWith("re:")) return { name: `term ${l}`, re: new RegExp(l.slice(3), "i") };
    return { name: "private term", re: new RegExp(l.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i") };
  });
}

export function loadTerms(cwd, env = process.env) {
  const files = [join(cwd || ".", ".pawstack", "private-terms"), env.PAWSTACK_TERMS_FILE || join(homedir(), ".pawstack", "private-terms")];
  let terms = [];
  for (const f of files) {
    try { if (existsSync(f)) terms = terms.concat(parseTerms(readFileSync(f, "utf8"))); } catch { /* ignore */ }
  }
  return terms;
}

// First pattern that matches the text, as { name, match }.
export function findLeak(text, patterns) {
  for (const p of patterns) {
    const m = text.match(p.re);
    if (m) return { name: p.name, match: m[0].trim() };
  }
  return null;
}

export const CONVENTIONAL_TITLE = /^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9 ./_-]+\))?!?: \S.*/;

// SQL that changes schema, data or grants (comments and string literals removed first).
export function sqlWrites(sql) {
  // One left-to-right pass, so `--` inside a string and `'` inside a comment are read correctly.
  const clean = sql.replace(/'(?:''|[^'])*'|--[^\n]*|\/\*[\s\S]*?\*\//g, (m) => (m[0] === "'" ? "''" : " "));
  const m = clean.match(/(?:^|;|\bAS\s+\$\$|\bDO\s+\$\$|\bBEGIN\b|\bTHEN\b|\bLOOP\b|[()]|\bANALYZE\b)\s*(CREATE|ALTER|DROP|TRUNCATE|GRANT|REVOKE|INSERT|UPDATE|DELETE|MERGE|COMMENT\s+ON|COPY)\b/i);
  if (m) return m[1].toUpperCase();
  return /(?:^|;)\s*SELECT\b[^;]*?\bINTO\s+(?!STRICT\b)(?:TEMP(?:ORARY)?\s+|UNLOGGED\s+|TABLE\s+)?[A-Za-z_"]/i.test(clean) ? "SELECT INTO" : null;
}

// Node majors a CI config pins: .nvmrc, .node-version, or node-version in workflows (matrix entries included).
export function ciNodeMajors(files) {
  const majors = new Set();
  for (const { name, text } of files) {
    if (/\.nvmrc$|\.node-version$/.test(name)) {
      const m = text.trim().match(/^v?(\d+)/);
      if (m) majors.add(+m[1]);
    } else {
      for (const m of text.matchAll(/node-version\s*:\s*\[?\s*['"]?v?(\d+)/g)) majors.add(+m[1]);
      for (const m of text.matchAll(/node-version\s*:\s*\[([^\]]*)\]/g)) for (const n of m[1].matchAll(/(\d+)/g)) majors.add(+n[1]);
    }
  }
  return [...majors].sort((a, b) => a - b);
}

// Lowest Node major a CI config pins.
export function ciNodeMajor(files) {
  const majors = [];
  for (const { name, text } of files) {
    if (/\.nvmrc$|\.node-version$/.test(name)) {
      const m = text.trim().match(/^v?(\d+)/);
      if (m) majors.push(+m[1]);
    } else {
      for (const m of text.matchAll(/node-version\s*:\s*\[?\s*['"]?v?(\d+)/g)) majors.push(+m[1]);
      for (const m of text.matchAll(/node-version\s*:\s*\[([^\]]*)\]/g)) for (const n of m[1].matchAll(/(\d+)/g)) majors.push(+n[1]);
    }
  }
  return majors.length ? Math.min(...majors) : null;
}

// ---------- git / gh (fail open) ----------

// Never let a credential helper or ssh wait for input: a hook has no terminal and must not hang.
const NO_PROMPT = { GIT_TERMINAL_PROMPT: "0", GCM_INTERACTIVE: "never", GIT_ASKPASS: "", SSH_ASKPASS: "" };

// Output with trailing whitespace removed (leading whitespace is data: ` M file` in porcelain status).
export function run(cmd, args, cwd, timeout = 8000) {
  try {
    const env = { ...process.env, ...NO_PROMPT, GIT_SSH_COMMAND: process.env.GIT_SSH_COMMAND || "ssh -o BatchMode=yes" };
    return execFileSync(cmd, args, { cwd, timeout, env, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], windowsHide: true }).trimEnd();
  } catch {
    return null;
  }
}

export const git = (cwd, ...args) => run("git", args, cwd);

export function defaultBranch(cwd) {
  const ref = git(cwd, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD");
  if (ref) return ref.replace(/^origin\//, "");
  for (const b of ["main", "master"]) if (git(cwd, "rev-parse", "--verify", "--quiet", `refs/remotes/origin/${b}`)) return b;
  return null;
}

export function readRepoFile(cwd, rel) {
  try { return readFileSync(join(cwd, rel), "utf8"); } catch { return null; }
}
