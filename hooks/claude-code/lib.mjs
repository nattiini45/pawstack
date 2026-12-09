// Shared helpers for the pawstack Claude Code hooks. No dependencies.
import { readFileSync, mkdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

export function readInput() {
  try {
    return JSON.parse(readFileSync(0, 'utf8') || '{}');
  } catch {
    return {};
  }
}

export function projectDir(input) {
  return process.env.CLAUDE_PROJECT_DIR || input.cwd || process.cwd();
}

// Optional per-project config: .claude/pawstack.json
export function loadConfig(dir) {
  const defaults = {
    decisionsFile: 'docs/decisions/OWNER.md',
    gatePatterns: ['size-limit', 'bundle-size', 'budget', 'threshold', 'coverage', 'perf-budget'],
    paidToolPattern: '(generate|model_run|text_to_|image_to_|creative_generate)',
    uncommittedWarnAt: 50,
    pushWarnAt: 3,
    pushAskAt: 5,
  };
  const p = join(dir, '.claude', 'pawstack.json');
  if (!existsSync(p)) return defaults;
  try {
    return { ...defaults, ...JSON.parse(readFileSync(p, 'utf8').replace(/^\uFEFF/, '')) };
  } catch {
    return defaults;
  }
}

export function stateDir(dir) {
  const d = join(dir, '.claude', 'state');
  mkdirSync(d, { recursive: true });
  return d;
}

export function git(dir, args) {
  const r = spawnSync('git', args, { cwd: dir, encoding: 'utf8' });
  return r.status === 0 ? r.stdout : '';
}

function emit(obj) {
  process.stdout.write(JSON.stringify(obj));
  process.exit(0);
}

// PreToolUse: refuse the call; Claude sees the reason.
export const deny = (reason) =>
  emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: reason } });

// PreToolUse: put the call in front of the owner as a permission prompt.
export const ask = (reason) =>
  emit({ hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'ask', permissionDecisionReason: reason } });

// Any event that takes additionalContext: a warning for Claude, no decision.
export const note = (event, text) =>
  emit({ hookSpecificOutput: { hookEventName: event, additionalContext: text } });

export const pass = () => process.exit(0);
