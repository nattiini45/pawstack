// PreCompact. E18: state survives compaction.
// Writes .claude/state/ledger.md (read back by session-start.mjs on source "compact")
// and prints instructions for the compaction summary (stdout is used as such).
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { readInput, projectDir, stateDir, git } from './lib.mjs';

const input = readInput();
const dir = projectDir(input);
const status = git(dir, ['status', '--porcelain']).split('\n').filter(Boolean);
const ledger = [
  `# Ledger before compaction (${new Date().toISOString()}, ${input.trigger || 'unknown'})`,
  `branch: ${git(dir, ['rev-parse', '--abbrev-ref', 'HEAD']).trim()}`,
  `head: ${git(dir, ['rev-parse', 'HEAD']).trim()}`,
  `uncommitted files: ${status.length}`,
  ...status.slice(0, 40).map((l) => `  ${l}`),
  'worktrees:',
  ...git(dir, ['worktree', 'list']).split('\n').filter(Boolean).map((l) => `  ${l}`),
].join('\n');
writeFileSync(join(stateDir(dir), 'ledger.md'), ledger + '\n');

process.stdout.write(
  'Keep verbatim in the summary: every owner ruling and standing instruction with its wording; ' +
    'open asks to the owner; running background jobs with ids, expected durations and how they wake you; ' +
    'spend against any cap; the resume point. Mark claims you have not read back as unverified.',
);
