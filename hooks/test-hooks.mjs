import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import {
  checkAuthor,
  checkPrivacyAndSecrets,
  checkPythonUtf8,
  checkStagedPaths,
  parseAddedDiffLines,
  runPreCommitChecks,
} from './pre-commit-guard.mjs';
import { checkCommitMetadata, checkPushRef, checkRemote } from './pre-push-gate.mjs';
import { inspectShellCommand } from './pre-tool-shell-guard.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SHELL_GUARD_PATH = path.join(HERE, 'pre-tool-shell-guard.mjs');

test('pre-commit-guard: author check', () => {
  assert.deepEqual(checkAuthor({ authorName: 'nattiini45', requiredAuthor: 'nattiini45', allowAny: false }), []);
  const errs = checkAuthor({ authorName: 'someone-else', requiredAuthor: 'nattiini45', allowAny: false });
  assert.equal(errs.length, 1);
  assert.deepEqual(checkAuthor({ authorName: 'someone-else', requiredAuthor: 'nattiini45', allowAny: true }), []);
});

test('pre-commit-guard: staged paths and file sizes', () => {
  const blocked = checkStagedPaths([
    { status: 'A', path: '.agents/skills/foo/SKILL.md', size: 120 },
    { status: 'A', path: '.work/cache.bin', size: 120 },
    { status: 'A', path: '.qa/shot.png', size: 120 },
    { status: 'A', path: '.env.local', size: 50 },
    { status: 'A', path: 'debug.log', size: 50 },
    { status: 'A', path: 'service-account-prod.json', size: 50 },
    { status: 'A', path: 'big.bin', size: 6 * 1024 * 1024 },
    { status: 'D', path: '.env.local', size: 50 }, // deletions allowed
    { status: 'A', path: '.env.example', size: 50 },
    { status: 'A', path: 'src/app.ts', size: 1024 },
  ]);
  assert.equal(blocked.length, 7);
});

test('pre-commit-guard: privacy paths, IPs, secrets, and allowlist', () => {
  const winUserPath = 'C:\\' + 'Users\\alice\\secret.txt'; // synthetic fixture
  const unixUserPath = '/Users/' + 'alice/dev/app.ts'; // synthetic fixture
  const fakeGoogleKey = 'AIza' + 'SyDummyKey1234567890123456789012345';
  const fakeGhToken = 'ghp_' + '1234567890abcdefghij1234567890';

  const fakeIp = '192.168.' + '1.44';
  const errs = checkPrivacyAndSecrets(
    [
      { file: 'a.md', line: 1, text: `path=${winUserPath}` },
      { file: 'b.md', line: 2, text: `path=${unixUserPath}` },
      { file: 'c.js', line: 3, text: `const host = "${fakeIp}";` },
      { file: 'd.js', line: 4, text: `const k = "${fakeGoogleKey}";` },
      { file: 'e.js', line: 5, text: `const t = "${fakeGhToken}";` },
      { file: 'f.js', line: 6, text: 'const ok = "127.0.0.1";' },
      { file: 'g.js', line: 7, text: `const allowed = "${winUserPath}"; // pawstack-allow` },
      { file: 'h.ts', line: 8, text: 'const owner = "PawCommit Studio";' },
    ],
    { customTerms: ['internal-codename'] },
  );
  assert.equal(errs.length, 5);

  const termErrs = checkPrivacyAndSecrets(
    [{ file: 'notes.md', line: 3, text: 'Using Internal-Codename here' }],
    { customTerms: ['internal-codename'] },
  );
  assert.equal(termErrs.length, 1);
});

test('pre-commit-guard: Python explicit UTF-8 check', () => {
  const errs = checkPythonUtf8([
    { file: 'a.py', line: 1, text: "with open('out.txt', 'w') as f:" },
    { file: 'a.py', line: 2, text: "data = Path('x.json').read_text()" },
    { file: 'a.py', line: 3, text: "with open('ok.txt', 'r', encoding='utf-8') as f:" },
    { file: 'a.py', line: 4, text: "with open('bin.dat', 'rb') as f:" },
    { file: 'a.py', line: 5, text: "Path('ok.txt').write_text('hi', encoding='utf-8')" },
    { file: 'a.py', line: 6, text: "open(" },
    { file: 'a.py', line: 7, text: "  'multi.txt'," },
    { file: 'a.py', line: 8, text: "  encoding='utf-8'" },
    { file: 'a.py', line: 9, text: ")" },
    { file: 'a.py', line: 10, text: "# open('comment.txt')" },
  ]);
  assert.equal(errs.length, 2);
});

test('pre-commit-guard: diff parser + end-to-end runner', () => {
  const diff = [
    '+++ b/src/clean.py',
    '@@ -0,0 +1,2 @@',
    '+from pathlib import Path',
    '+text = Path("a.txt").read_text(encoding="utf-8")',
  ].join('\n');
  const added = parseAddedDiffLines(diff);
  assert.equal(added.length, 2);
  const errs = runPreCommitChecks({
    authorName: 'nattiini45',
    entries: [{ status: 'A', path: 'src/clean.py', size: 80 }],
    addedLines: added,
    allowAnyAuthor: false,
  });
  assert.deepEqual(errs, []);
});

test('pre-push-gate: main/master guard, remote guard, and commit metadata', () => {
  assert.equal(checkPushRef({ remoteRef: 'refs/heads/main', allowMainPush: false }).length, 1);
  assert.equal(checkPushRef({ remoteRef: 'refs/heads/master', allowMainPush: false }).length, 1);
  assert.deepEqual(checkPushRef({ remoteRef: 'refs/heads/main', allowMainPush: true }), []);
  assert.deepEqual(checkPushRef({ remoteRef: 'refs/heads/feat/clean', allowMainPush: false }), []);

  assert.equal(checkRemote({ remoteName: 'mirror', remoteUrl: 'https://example.com/mirror.git', allowedRemote: 'origin' }).length, 1);
  assert.deepEqual(checkRemote({ remoteName: 'origin', remoteUrl: 'https://github.com/nattiini45/pawstack.git', allowedRemote: 'origin' }), []);

  const badPath = 'C:\\' + 'Users\\alice\\repo'; // synthetic fixture
  const metaErrs = checkCommitMetadata(
    [
      { sha: 'abcdef123456', authorName: 'wrong', committerName: 'nattiini45', message: 'feat: clean' },
      { sha: '123456abcdef', authorName: 'nattiini45', committerName: 'nattiini45', message: `fix: from ${badPath}` },
      { sha: '999999abcdef', authorName: 'nattiini45', committerName: 'nattiini45', message: 'chore: clean commit' },
    ],
    { requiredAuthor: 'nattiini45', allowAnyAuthor: false },
  );
  assert.equal(metaErrs.length, 2);
});

test('pre-tool-shell-guard: blocks dangerous git, broad add, PS5.1 hazards, secret dumps', () => {
  assert.equal(inspectShellCommand('git add -A', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('git add .', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('git add .gitignore', { platform: 'linux' }).allowed, true);
  assert.equal(inspectShellCommand('git add src/index.ts', { platform: 'linux' }).allowed, true);

  assert.equal(inspectShellCommand('git reset --hard HEAD~1', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('git clean -fd', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('git push --force origin feat', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('git push --force-with-lease origin feat', { platform: 'linux' }).allowed, true);

  assert.equal(inspectShellCommand('npm test && npm run build', { platform: 'win32' }).allowed, false);
  assert.equal(inspectShellCommand('npm test; if ($LASTEXITCODE -eq 0) { npm run build }', { platform: 'win32' }).allowed, true);
  assert.equal(inspectShellCommand('echo "a && b"', { platform: 'win32' }).allowed, true);
  assert.equal(inspectShellCommand('npm test && npm run build', { platform: 'linux' }).allowed, true);

  assert.equal(inspectShellCommand('curl -X PUT https://example.com', { platform: 'win32' }).allowed, false);
  assert.equal(inspectShellCommand('curl.exe -fSL https://example.com', { platform: 'win32' }).allowed, true);

  assert.equal(inspectShellCommand('cat .env.local', { platform: 'linux' }).allowed, false);
  assert.equal(inspectShellCommand('Get-Content service-account.json', { platform: 'win32' }).allowed, false);
});

test('pre-tool-shell-guard: CLI stdin JSON exits 2 on block and 0 on allow', () => {
  const blocked = spawnSync(process.execPath, [SHELL_GUARD_PATH, '--platform', 'win32'], {
    input: JSON.stringify({ tool_input: { command: 'npm test && npm run build' } }),
    encoding: 'utf-8',
  });
  assert.equal(blocked.status, 2);
  assert.match(blocked.stderr, /PowerShell 5\.1/);

  const allowed = spawnSync(process.execPath, [SHELL_GUARD_PATH, '--platform', 'win32'], {
    input: JSON.stringify({ tool_input: { command: 'node --test hooks/test-hooks.mjs' } }),
    encoding: 'utf-8',
  });
  assert.equal(allowed.status, 0);
});
