import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const HANDOFF_NAMES = new Set(['HANDOFF.md', 'STATUS.md', 'docs/STATUS.md', '.pawstack/HANDOFF.md', '.pawstack/STATUS.md']);

export function inspectHandoff({ stagedPaths = [], handoffChanged = false, required = process.env.PAWSTACK_REQUIRE_HANDOFF === '1', allow = process.env.PAWSTACK_ALLOW_NO_HANDOFF === '1' }) {
  if (!required || allow) return { allowed: true, reasons: [] };
  const live = stagedPaths.filter((file) => !HANDOFF_NAMES.has(String(file).replace(/\\/g, '/')));
  if (live.length === 0) return { allowed: true, reasons: [] };
  if (!handoffChanged) {
    return { allowed: false, reasons: [`staged changes touch ${live.length} live file(s) but no HANDOFF.md/STATUS.md changed. Update the durable checkpoint or set PAWSTACK_ALLOW_NO_HANDOFF=1 intentionally.`] };
  }
  return { allowed: true, reasons: [] };
}

function git(args) {
  return execFileSync('git', args, { encoding: 'utf8', maxBuffer: 20 * 1024 * 1024 });
}

function main() {
  const stagedPaths = git(['diff', '--cached', '--name-only']).split(/\r?\n/).filter(Boolean);
  const handoffChanged = stagedPaths.some((file) => HANDOFF_NAMES.has(file.replace(/\\/g, '/')));
  const result = inspectHandoff({ stagedPaths, handoffChanged });
  if (!result.allowed) {
    for (const reason of result.reasons) console.error(`pawstack handoff guard: ${reason}`);
    process.exit(2);
  }
  const root = git(['rev-parse', '--show-toplevel']).trim();
  for (const file of stagedPaths) {
    if (!HANDOFF_NAMES.has(file.replace(/\\/g, '/'))) continue;
    const stat = fs.statSync(path.join(root, file));
    if (stat.size === 0) {
      console.error(`pawstack handoff guard: ${file} is empty.`);
      process.exit(2);
    }
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) main();
