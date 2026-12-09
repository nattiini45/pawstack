// Run: node --test hooks/claude-code/test
// Feeds each hook the stdin JSON Claude Code sends and reads its output.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, mkdirSync, existsSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const HOOKS = join(dirname(fileURLToPath(import.meta.url)), '..');

function repo() {
  const d = mkdtempSync(join(tmpdir(), 'pawhk-'));
  const g = (...a) => spawnSync('git', a, { cwd: d, encoding: 'utf8' });
  g('init', '-q', '-b', 'main');
  g('config', 'user.email', 'test@example.invalid');
  g('config', 'user.name', 'test');
  writeFileSync(join(d, 'a.txt'), 'a\n');
  g('add', 'a.txt');
  g('commit', '-qm', 'init');
  return { d, g };
}

function run(hook, input, dir) {
  const r = spawnSync('node', [join(HOOKS, hook)], {
    input: JSON.stringify({ cwd: dir, ...input }),
    encoding: 'utf8',
    env: { ...process.env, CLAUDE_PROJECT_DIR: dir },
  });
  assert.equal(r.status, 0, r.stderr);
  let json = null;
  try { json = JSON.parse(r.stdout); } catch {}
  return { out: r.stdout, json };
}

const decision = (j) => j?.hookSpecificOutput?.permissionDecision;
const context = (j) => j?.hookSpecificOutput?.additionalContext || '';
const bash = (command) => ({ hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command } });

test('E20: a GIF sent to the owner is denied, MP4 passes', () => {
  const { d } = repo();
  assert.equal(decision(run('pretool.mjs', { tool_name: 'SendUserFile', tool_input: { files: ['out/run.gif'] } }, d).json), 'deny');
  assert.equal(run('pretool.mjs', { tool_name: 'SendUserFile', tool_input: { files: ['out/run.mp4'] } }, d).out, '');
});

test('E16: a paid call needs a cap on file, then reports spend', () => {
  const { d } = repo();
  const call = { tool_name: 'mcp__studio__creative_generate_video', tool_input: {} };
  assert.equal(decision(run('pretool.mjs', call, d).json), 'deny');
  mkdirSync(join(d, '.claude'), { recursive: true });
  writeFileSync(join(d, '.claude', 'spend.json'), JSON.stringify({ cap: 300, spent: 230 }));
  assert.match(context(run('pretool.mjs', call, d).json), /230 of 300/);
  writeFileSync(join(d, '.claude', 'spend.json'), JSON.stringify({ cap: 300, spent: 300 }));
  assert.equal(decision(run('pretool.mjs', call, d).json), 'deny');
});

test('E14: licence acceptance is denied; public surface asks the owner', () => {
  const { d } = repo();
  assert.equal(decision(run('pretool.mjs', bash('winget install X --accept-package-agreements'), d).json), 'deny');
  assert.equal(decision(run('pretool.mjs', bash('git tag v0.1.0 && git push origin v0.1.0'), d).json), 'ask');
  assert.equal(decision(run('pretool.mjs', bash('gh release create v1.0.0'), d).json), 'ask');
  assert.equal(decision(run('pretool.mjs', bash('npm publish --access public'), d).json), 'ask');
});

test('E15: git stash is denied once a second worktree exists', () => {
  const { d, g } = repo();
  assert.equal(run('pretool.mjs', bash('git stash'), d).out, '');
  g('worktree', 'add', '-q', join(d, '..', `${d.split(/[\\/]/).pop()}-wt`));
  assert.equal(decision(run('pretool.mjs', bash('git stash push -m wip'), d).json), 'deny');
  assert.equal(run('pretool.mjs', bash('git stash list'), d).out, '');
});

test('E9: a bulk delete without a manifest asks', () => {
  const { d } = repo();
  assert.equal(decision(run('pretool.mjs', bash('find . -name node_modules -type d -exec rm -rf {} +'), d).json), 'ask');
  assert.equal(decision(run('pretool.mjs', bash('rm -rf build/*'), d).json), 'ask');
  assert.equal(run('pretool.mjs', bash('rm -rf build'), d).out, '');
});

test('E11: long inline scripts and multi-line -m get a warning, short ones do not', () => {
  const { d } = repo();
  assert.match(context(run('pretool.mjs', bash("node -e 'const a=1;\nconsole.log(a)'"), d).json), /E11/);
  assert.match(context(run('pretool.mjs', bash('git commit -m "line one\nline two"'), d).json), /git commit -F/);
  assert.match(context(run('pretool.mjs', bash('sed -i s/a/b/ src/app.ts'), d).json), /edit tool/);
  assert.equal(run('pretool.mjs', bash('node -e "console.log(1)"'), d).out, '');
  assert.equal(run('pretool.mjs', bash('ls -la'), d).out, '');
});

test('E17: the third push to a branch warns, the fifth asks', () => {
  const { d } = repo();
  const p = () => run('pretool.mjs', bash('git push origin main'), d).json;
  assert.equal(p(), null);
  assert.equal(p(), null);
  assert.match(context(p()), /E17/);
  assert.match(context(p()), /E17/);
  assert.equal(decision(p()), 'ask');
});

test('E21 and E13: BOM, mixed line endings and gate files are flagged', () => {
  const { d } = repo();
  const edit = (file) => ({ tool_name: 'Write', tool_input: { file_path: join(d, file) } });
  writeFileSync(join(d, 'cfg.json'), Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), Buffer.from('{}\n')]));
  assert.match(context(run('posttool.mjs', edit('cfg.json'), d).json), /BOM/);
  writeFileSync(join(d, 'mixed.ts'), 'a\r\nb\nc\r\n');
  assert.match(context(run('posttool.mjs', edit('mixed.ts'), d).json), /mixes CRLF/);
  writeFileSync(join(d, 'check-bundle-size.mjs'), 'export const max = 10;\n');
  assert.match(context(run('posttool.mjs', edit('check-bundle-size.mjs'), d).json), /E13/);
  writeFileSync(join(d, 'clean.ts'), 'export {};\n');
  assert.equal(run('posttool.mjs', edit('clean.ts'), d).out, '');
});

test('posttool: robocopy and NativeCommandError get an exit-code note', () => {
  const { d } = repo();
  assert.match(context(run('posttool.mjs', { tool_name: 'PowerShell', tool_input: { command: 'robocopy a b /E' }, tool_response: 'Exit code 1' }, d).json), /0-7 mean success/);
  assert.match(context(run('posttool.mjs', { tool_name: 'PowerShell', tool_input: { command: 'some-cli run' }, tool_response: 'NativeCommandError' }, d).json), /not the outcome/);
});

test('E12: a waiting reply with nothing armed is blocked', () => {
  const { d } = repo();
  const waiting = "I'm waiting on the background pixel comparison.";
  assert.equal(run('stop.mjs', { last_assistant_message: waiting, background_tasks: [] }, d).json?.decision, 'block');
  assert.equal(run('stop.mjs', { last_assistant_message: waiting, background_tasks: [{ id: 'b1' }] }, d).out, '');
  assert.equal(run('stop.mjs', { last_assistant_message: waiting, stop_hook_active: true }, d).out, '');
  assert.equal(run('stop.mjs', { last_assistant_message: 'Done: PR opened.' }, d).out, '');
});

test('E18 and E19: the ledger survives compaction; uncommitted work is flagged', () => {
  const { d } = repo();
  mkdirSync(join(d, '.claude'), { recursive: true });
  writeFileSync(join(d, '.claude', 'pawstack.json'), JSON.stringify({ uncommittedWarnAt: 2 }));
  writeFileSync(join(d, 'x.txt'), 'x');
  writeFileSync(join(d, 'y.txt'), 'y');
  const pre = run('precompact.mjs', { trigger: 'auto' }, d);
  assert.match(pre.out, /owner ruling/);
  assert.ok(existsSync(join(d, '.claude', 'state', 'ledger.md')));
  assert.match(readFileSync(join(d, '.claude', 'state', 'ledger.md'), 'utf8'), /uncommitted files: \d/);
  const start = run('session-start.mjs', { source: 'compact' }, d);
  assert.match(start.out, /Ledger before compaction/);
  assert.match(start.out, /uncommitted: commit or report/);
  mkdirSync(join(d, 'docs', 'decisions'), { recursive: true });
  writeFileSync(join(d, 'docs', 'decisions', 'OWNER.md'), '- 2026-12-01: review clips as MP4 only\n');
  assert.match(run('session-start.mjs', { source: 'startup' }, d).out, /MP4 only/);
});
