// SessionStart (all sources). E19: machine facts and repo state at the start;
// E18: after a compaction, re-inject the ledger; owner decisions on file.
import { readFileSync, existsSync, statfsSync } from 'node:fs';
import { join, parse } from 'node:path';
import { readInput, projectDir, loadConfig, stateDir, git } from './lib.mjs';

const input = readInput();
const dir = projectDir(input);
const cfg = loadConfig(dir);
const lines = [];

if (process.platform === 'win32') {
  const autocrlf = git(dir, ['config', 'core.autocrlf']).trim() || 'unset';
  let free = '';
  try {
    const s = statfsSync(parse(dir).root);
    free = `${Math.round((s.bavail * s.bsize) / 1e9)} GB free on ${parse(dir).root}`;
  } catch {}
  lines.push(
    `Windows host (load windows-host). core.autocrlf=${autocrlf}; keep each file's line endings. ${free}`,
    'Exit codes: PowerShell 5.1 wraps native stderr as errors; robocopy 0-7 = success; a pipe returns its last command. Read output.',
    'Scripts over one line go in a file; commit with -F. JSON/JS: UTF-8 without BOM. Use py if python is the Store alias.',
  );
}

if (git(dir, ['rev-parse', '--is-inside-work-tree']).trim() === 'true') {
  const status = git(dir, ['status', '--porcelain']).split('\n').filter(Boolean);
  const wts = git(dir, ['worktree', 'list']).split('\n').filter(Boolean);
  lines.push(`Repo: branch ${git(dir, ['rev-parse', '--abbrev-ref', 'HEAD']).trim()}, ${status.length} uncommitted, ${wts.length} worktree(s).`);
  if (status.length >= cfg.uncommittedWarnAt) {
    lines.push(`${status.length} files uncommitted: commit or report the outstanding work before starting new work.`);
  }
  if (wts.length > 1) lines.push('Several worktrees: other agents may be working here. No git stash; read before you touch shared files.');
}

const decisions = join(dir, cfg.decisionsFile);
if (existsSync(decisions)) {
  const tail = readFileSync(decisions, 'utf8').trim().split('\n').slice(-30).join('\n');
  lines.push(`Owner decisions on file (${cfg.decisionsFile}, last 30 lines). Settled decisions are not re-asked:\n${tail}`);
}

if (input.source === 'compact') {
  const ledger = join(stateDir(dir), 'ledger.md');
  if (existsSync(ledger)) lines.push(readFileSync(ledger, 'utf8').trim());
  lines.push('After compaction: load pickup. Re-read running jobs, locks and git state before claiming anything from before.');
}

if (lines.length) process.stdout.write(lines.join('\n'));
