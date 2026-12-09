import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { inspectPatch } from './pre-tool-patch-guard.mjs';
import { fingerprintToolCall, inspectLoop } from './pre-tool-loop-guard.mjs';
import { inspectRuleWrite } from './protect-rule-files.mjs';
import { inspectRunReceipt } from './check-run-receipt.mjs';
import { inspectHandoff } from './handoff-consistency-guard.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pawstack-hook-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

test('patch guard: missing target, missing text, unique and ambiguous matches', (t) => {
  const dir = fixture(t);
  const file = path.join(dir, 'a.txt');
  fs.writeFileSync(file, 'one\ntwo\none\n', 'utf8');

  assert.equal(inspectPatch({ path: file, oldString: 'absent', newString: 'x' }).allowed, false);
  assert.equal(inspectPatch({ path: file, oldString: 'two' }).allowed, false);
  assert.equal(inspectPatch({ path: path.join(dir, 'missing.txt'), oldString: 'one', newString: 'x' }).allowed, false);
  assert.equal(inspectPatch({ path: file, oldString: 'one', newString: 'three' }).allowed, false);
  assert.equal(inspectPatch({ path: file, oldString: 'one', newString: 'three', replaceAll: true }).allowed, true);
  assert.equal(inspectPatch({ path: file, oldString: 'two', newString: 'three' }).allowed, true);
  assert.equal(inspectPatch({ path: file, oldString: 'two', newString: 'two' }).allowed, false);
});

test('patch guard: CLI reads harness JSON and exits 2 on a stale patch', (t) => {
  const dir = fixture(t);
  const file = path.join(dir, 'a.txt');
  fs.writeFileSync(file, 'current\n', 'utf8');
  const script = path.join(HERE, 'pre-tool-patch-guard.mjs');
  const blocked = spawnSync(process.execPath, [script], {
    input: JSON.stringify({ tool_name: 'patch', tool_input: { path: file, old_string: 'stale', new_string: 'new' } }),
    encoding: 'utf8',
  });
  assert.equal(blocked.status, 2);
  assert.match(blocked.stderr, /not found/);

  const allowed = spawnSync(process.execPath, [script], {
    input: JSON.stringify({ tool_name: 'patch', tool_input: { path: file, old_string: 'current', new_string: 'new' } }),
    encoding: 'utf8',
  });
  assert.equal(allowed.status, 0);
});

test('loop guard: identical calls block on the third attempt and changed args reset', () => {
  const input = { path: 'a.txt', offset: 1, limit: 20 };
  let state = {};
  const first = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state });
  assert.equal(first.allowed, true);
  const second = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: first.state });
  assert.equal(second.allowed, true);
  const third = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: second.state });
  assert.equal(third.allowed, false);
  assert.match(third.reason, /repeated 3 times/);

  const changed = inspectLoop({ toolName: 'read_file', toolInput: { ...input, offset: 21 }, sessionKey: 's', state: third.state });
  assert.equal(changed.allowed, true);
  assert.equal(changed.state.s.count, 1);
});

test('loop guard: file changes reset a read fingerprint and allow bypass works', (t) => {
  const dir = fixture(t);
  const file = path.join(dir, 'a.txt');
  fs.writeFileSync(file, 'one', 'utf8');
  const input = { path: file };
  const first = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: {}, cwd: dir });
  const second = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: first.state, cwd: dir });
  assert.equal(second.allowed, true);
  fs.writeFileSync(file, 'two changed', 'utf8');
  const third = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: second.state, cwd: dir });
  assert.equal(third.allowed, true);
  assert.notEqual(fingerprintToolCall('read_file', input, dir), first.fingerprint);

  const bypass = inspectLoop({ toolName: 'read_file', toolInput: input, sessionKey: 's', state: third.state, cwd: dir, allow: true });
  assert.equal(bypass.allowed, true);
});

test('loop guard: CLI persists per-session state and exits 2 when blocked', (t) => {
  const dir = fixture(t);
  const stateFile = path.join(dir, 'state.json');
  const script = path.join(HERE, 'pre-tool-loop-guard.mjs');
  const payload = JSON.stringify({ session_id: 's', tool_name: 'search_files', tool_input: { pattern: 'same', path: dir } });
  for (let i = 0; i < 2; i += 1) {
    const run = spawnSync(process.execPath, [script], {
      input: payload,
      encoding: 'utf8',
      env: { ...process.env, PAWSTACK_LOOP_STATE_FILE: stateFile },
    });
    assert.equal(run.status, 0);
  }
  const blocked = spawnSync(process.execPath, [script], {
    input: payload,
    encoding: 'utf8',
    env: { ...process.env, PAWSTACK_LOOP_STATE_FILE: stateFile },
  });
  assert.equal(blocked.status, 2);
  assert.match(blocked.stderr, /loop guard/);
});

test('rule guard: protected files require approval and manifest drift is detected', (t) => {
  const dir = fixture(t);
  const rule = path.join(dir, 'SOUL.md');
  fs.writeFileSync(rule, 'owner rule\n', 'utf8');
  const blocked = inspectRuleWrite({ path: rule, cwd: dir, approved: false });
  assert.equal(blocked.allowed, false);
  assert.match(blocked.reasons.join(' '), /owner-rule file/);

  const allowed = inspectRuleWrite({ path: rule, cwd: dir, approved: true });
  assert.equal(allowed.allowed, true);
  assert.equal(inspectRuleWrite({ path: path.join(dir, 'src/app.js'), cwd: dir, approved: false }).allowed, true);

  const manifest = path.join(dir, 'rules.json');
  fs.writeFileSync(manifest, JSON.stringify({ protected_paths: ['SOUL.md'], hashes: { 'SOUL.md': crypto.createHash('sha256').update('approved\n').digest('hex') } }), 'utf8');
  const drift = inspectRuleWrite({ path: rule, cwd: dir, approved: false, manifestFile: manifest });
  assert.equal(drift.allowed, false);
  assert.match(drift.reasons.join(' '), /hash drift/);
});

test('run receipt: done requires read-back, successful tasks and healthy reviewers', () => {
  const valid = {
    revision: 'abc123',
    expected_postcondition: 'route returns 200',
    actual_readback: 'HTTP 200 from live route',
    probe_source: 'live',
    timestamp: '2026-12-09T00:00:00Z',
    status: 'done',
    tasks: [{ id: 'build', status: 'success' }],
    reviewers: [{ id: 'r1', status: 'healthy' }],
  };
  assert.equal(inspectRunReceipt(valid).allowed, true);
  assert.equal(inspectRunReceipt({ ...valid, timestamp: 'not-a-date' }).allowed, false);
  assert.equal(inspectRunReceipt({ ...valid, actual_readback: '' }).allowed, false);
  assert.equal(inspectRunReceipt({ ...valid, tasks: [{ id: 'test', status: 'failed' }] }).allowed, false);
  assert.equal(inspectRunReceipt({ ...valid, reviewers: [{ id: 'r1', status: 'missing' }] }).allowed, false);
  assert.equal(inspectRunReceipt({ ...valid, fallback_used: true }).allowed, false);
  assert.equal(inspectRunReceipt({ ...valid, fallback_used: true, fallback_acceptance: 'same duration and streams' }).allowed, true);
});

test('handoff guard: opt-in live changes require a changed handoff', () => {
  assert.equal(inspectHandoff({ stagedPaths: ['src/app.js'], handoffChanged: false, required: false }).allowed, true);
  assert.equal(inspectHandoff({ stagedPaths: ['src/app.js'], handoffChanged: false, required: true }).allowed, false);
  assert.equal(inspectHandoff({ stagedPaths: ['src/app.js', 'HANDOFF.md'], handoffChanged: true, required: true }).allowed, true);
  assert.equal(inspectHandoff({ stagedPaths: ['HANDOFF.md'], handoffChanged: true, required: true }).allowed, true);
  assert.equal(inspectHandoff({ stagedPaths: ['src/app.js'], handoffChanged: false, required: true, allow: true }).allowed, true);
});
