import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const GUARDED_TOOLS = new Set([
  'read_file',
  'search_files',
  'skill_view',
  'web_search',
  'web_extract',
  'patch',
  'write_file',
]);

function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]));
  }
  return value;
}

function fileSignature(filePath, cwd) {
  try {
    const resolved = path.resolve(cwd, filePath);
    const stat = fs.statSync(resolved);
    return `${stat.size}:${stat.mtimeMs}`;
  } catch {
    return 'missing';
  }
}

export function fingerprintToolCall(toolName, toolInput = {}, cwd = process.cwd()) {
  const input = stable(toolInput ?? {});
  if (toolName === 'read_file' && input.path) input._file_signature = fileSignature(input.path, cwd);
  const serialized = JSON.stringify({ tool: toolName, input });
  return crypto.createHash('sha256').update(serialized).digest('hex');
}

export function inspectLoop({
  toolName,
  toolInput = {},
  sessionKey = 'default',
  state = {},
  maxRepeats = 2,
  cwd = process.cwd(),
  allow = false,
}) {
  if (allow || !GUARDED_TOOLS.has(toolName)) {
    return { allowed: true, fingerprint: '', state };
  }
  const fingerprint = fingerprintToolCall(toolName, toolInput, cwd);
  const previous = state[sessionKey];
  const count = previous?.fingerprint === fingerprint ? previous.count + 1 : 1;
  const nextState = { ...state, [sessionKey]: { fingerprint, count } };
  if (count > maxRepeats) {
    return {
      allowed: false,
      fingerprint,
      state: nextState,
      reason: `the same ${toolName} call has been repeated ${count} times without a changed argument or file. Use the result already returned, change the query, or set PAWSTACK_LOOP_ALLOW=1 for an intentional repeat.`,
    };
  }
  return { allowed: true, fingerprint, state: nextState };
}

function statePath() {
  if (process.env.PAWSTACK_LOOP_STATE_FILE) return process.env.PAWSTACK_LOOP_STATE_FILE;
  const dir = process.env.PAWSTACK_LOOP_STATE_DIR || path.join(process.cwd(), '.pawstack');
  return path.join(dir, 'loop-state.json');
}

function loadState(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return {};
  }
}

function saveState(file, state) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(state), 'utf8');
  fs.renameSync(tmp, file);
}

function readPayload() {
  const raw = fs.readFileSync(0, 'utf8').trim();
  if (!raw) return {};
  try {
    const payload = JSON.parse(raw);
    return {
      toolName: payload.tool_name ?? payload.toolName ?? payload.name ?? '',
      toolInput: payload.tool_input ?? payload.toolInput ?? payload.input ?? payload.arguments ?? {},
      sessionKey: payload.session_id ?? payload.session_key ?? payload.sessionKey ?? process.env.HERMES_SESSION_ID ?? 'default',
      cwd: payload.cwd ?? process.cwd(),
    };
  } catch {
    return {};
  }
}

function main() {
  const { toolName, toolInput, sessionKey, cwd } = readPayload();
  const file = statePath();
  const result = inspectLoop({
    toolName,
    toolInput,
    sessionKey,
    state: loadState(file),
    cwd,
    allow: process.env.PAWSTACK_LOOP_ALLOW === '1',
  });
  if (!result.allowed) {
    console.error(`pawstack loop guard: ${result.reason}`);
    process.exit(2);
  }
  saveState(file, result.state);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) main();
