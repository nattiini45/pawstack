// PreToolUse. Matcher: Bash|PowerShell|SendUserFile plus the paid MCP tools.
// Rules (ids match rules-table.md): E11 inline scripts, E14 public surface and
// licences, E15 git stash across worktrees, E17 push budget, E20 review formats,
// E16 paid calls, E9 bulk deletes.
import { readFileSync, appendFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { readInput, projectDir, loadConfig, stateDir, git, deny, ask, note, pass } from './lib.mjs';

const input = readInput();
const dir = projectDir(input);
const cfg = loadConfig(dir);
const tool = input.tool_name || '';
const ti = input.tool_input || {};

// E20: review files in true colour.
if (tool === 'SendUserFile') {
  const files = [].concat(ti.files || []);
  const gif = files.find((f) => /\.gif$/i.test(String(f)));
  if (gif) deny(`E20: ${gif} is a GIF. Palette loss reads as a colour bug; send MP4 (motion) or PNG (stills).`);
  pass();
}

// E16: paid calls need a budget on file.
if (tool.startsWith('mcp__') && new RegExp(cfg.paidToolPattern, 'i').test(tool)) {
  const ledger = join(dir, '.claude', 'spend.json');
  if (!existsSync(ledger)) {
    deny(`E16: ${tool} spends credits and no budget is on file (.claude/spend.json with "cap"). Load paid-spend: ask the owner for a cap with count x cost first.`);
  }
  let s = {};
  try { s = JSON.parse(readFileSync(ledger, 'utf8').replace(/^\uFEFF/, '')); } catch {}
  if (!s.cap) deny('E16: .claude/spend.json has no "cap". Ask the owner for one.');
  const spent = Number(s.spent || 0);
  if (spent >= Number(s.cap)) deny(`E16: spent ${spent} of cap ${s.cap}. Stop and report.`);
  note('PreToolUse', `E16: ${spent} of ${s.cap} ${s.unit || 'credits'} spent. Log this call's cost in .claude/spend.json.`);
}

if (tool !== 'Bash' && tool !== 'PowerShell') pass();
const cmd = String(ti.command || '');
const warnings = [];

// E14: licences and terms are the owner's.
if (/--accept-(package|source)-agreements|--accept-licen[cs]e|ACCEPT_EULA=Y|--agree-tos\b/i.test(cmd)) {
  deny('E14: this accepts a licence or terms on the owner\'s behalf. Ask the owner to accept it.');
}

// E14: anything public goes in front of the owner.
const publicSurface = [
  /\bgit\s+push\b[^\n]*(--tags|refs\/tags\/|\sv?\d+\.\d+)/,
  /\bgh\s+release\s+create\b/,
  /\b(npm|pnpm|yarn)\s+publish\b/,
  /\bgh\s+repo\s+(create\b[^\n]*--public|edit\b[^\n]*--visibility\s+public)/,
  /\bgh\s+workflow\s+run\b[^\n]*(release|publish)/i,
];
if (publicSurface.some((re) => re.test(cmd))) {
  ask('E14: this makes something public (tag, release, package or visibility). It runs only on the owner\'s go for this action and target.');
}

// E15: stash is shared by every worktree.
if (/\bgit\s+stash\b(?!\s+(list|show)\b)/.test(cmd)) {
  const n = (git(dir, ['worktree', 'list', '--porcelain']).match(/^worktree /gm) || []).length;
  if (n > 1 || input.agent_id) {
    deny(`E15: git stash is shared across all ${n} worktrees; another agent can pop it. Commit to a WIP branch instead.`);
  }
}

// E9: bulk deletes write a manifest first.
const bulkDelete =
  /\brm\s+-[a-z]*r[a-z]*f?[a-z]*\s[^\n]*(\*|\$\(|`)/.test(cmd) ||
  /\bfind\b[^\n]*(-delete|-exec\s+rm)/.test(cmd) ||
  /\bxargs\b[^\n]*\brm\b/.test(cmd) ||
  /Remove-Item\b[^\n]*-Recurse[^\n]*(\*|ForEach|\|)/i.test(cmd) ||
  /Get-ChildItem[^\n]*\|[^\n]*Remove-Item/i.test(cmd);
if (bulkDelete && !/manifest/i.test(cmd)) {
  ask('E9: bulk delete without a manifest. Write the target list to a manifest, check running processes under those paths, then delete only the manifest entries.');
}

// E17: pushes to a branch with paid CI are batched.
if (/\bgit\s+push\b/.test(cmd)) {
  const branch = git(dir, ['rev-parse', '--abbrev-ref', 'HEAD']).trim() || 'unknown';
  const log = join(stateDir(dir), 'pushes.jsonl');
  const now = Date.now();
  let recent = 0;
  if (existsSync(log)) {
    for (const line of readFileSync(log, 'utf8').split('\n')) {
      try {
        const e = JSON.parse(line);
        if (e.branch === branch && now - e.t < 2 * 3600e3) recent++;
      } catch {}
    }
  }
  appendFileSync(log, JSON.stringify({ branch, t: now }) + '\n');
  if (recent + 1 >= cfg.pushAskAt) {
    ask(`E17: push ${recent + 1} to ${branch} in 2 h. Each push re-runs paid CI and re-review. Batch the fixes; the owner decides on more.`);
  }
  if (recent + 1 >= cfg.pushWarnAt) {
    warnings.push(`E17: push ${recent + 1} to ${branch} in 2 h; batch review fixes into one push (review-findings).`);
  }
}

// E11: code longer than one line goes in a file.
const inlineCode = cmd.match(/\b(node\s+-e|python3?\s+-c|py\s+-c)\s+(["'])([\s\S]*?)\2/);
const heredoc = cmd.match(/<<-?\s*['"]?(\w+)['"]?\n([\s\S]*?)\n\1\b/);
if (inlineCode && (inlineCode[3].includes('\n') || inlineCode[3].length > 300 || /\\[\\/dswbnt]/.test(inlineCode[3]))) {
  warnings.push('E11: inline -e/-c code with newlines, regex or backslashes gets mangled by shell quoting. Write it to a scratch file and run the file.');
}
if (heredoc && /\b(python3?|node|py|bash|sh)\b[^\n]*<</.test(cmd) && heredoc[2].split('\n').length > 15) {
  warnings.push('E11: long heredoc script. Write it to a scratch file and run the file.');
}
if (/\bgit\s+commit\b[^\n]*\s-m\s+("[^"]*\n|'[^']*\n)/.test(cmd)) {
  warnings.push('E11: multi-line commit message inline. Write it to a file and use git commit -F.');
}
if (/\bsed\s+-i\b[^\n]*\.(m?[jt]sx?|py|cs|cpp|h|json)\b/.test(cmd)) {
  warnings.push('E11: in-place sed on source. Use the edit tool for source files.');
}

if (warnings.length) note('PreToolUse', warnings.join('\n'));
pass();
