import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const DEFAULT_PROTECTED = [
  'SOUL.md',
  'AGENTS.md',
  'CLAUDE.md',
  'GEMINI.md',
  'worker.md',
  'rules-table.md',
  'tool-policy.toml',
  'contracts',
];

function normalize(value) {
  return String(value || '').replace(/\\/g, '/').replace(/^\.\//, '');
}

function isProtected(relativePath, protectedPaths) {
  const normalized = normalize(relativePath);
  return protectedPaths.some((entry) => {
    const target = normalize(entry).replace(/\/$/, '');
    return normalized === target || normalized.startsWith(`${target}/`);
  });
}

function loadManifest(file) {
  if (!file || !fs.existsSync(file)) return { protectedPaths: DEFAULT_PROTECTED, hashes: {} };
  const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
  return {
    protectedPaths: Array.isArray(parsed.protected_paths) && parsed.protected_paths.length ? parsed.protected_paths : DEFAULT_PROTECTED,
    hashes: parsed.hashes && typeof parsed.hashes === 'object' ? parsed.hashes : {},
  };
}

function hashFile(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

export function inspectRuleWrite({ path: filePath, cwd = process.cwd(), manifestFile = process.env.PAWSTACK_RULE_MANIFEST, approved = process.env.PAWSTACK_RULE_APPROVAL === '1' }) {
  if (!filePath) return { allowed: false, reasons: ['write is missing required field "path".'] };
  if (approved) return { allowed: true, reasons: [] };
  const manifest = loadManifest(manifestFile);
  const resolved = path.resolve(cwd, filePath);
  const relative = normalize(path.relative(cwd, resolved));
  if (!isProtected(relative, manifest.protectedPaths)) return { allowed: true, reasons: [] };

  const reasons = [];
  if (manifest.hashes[relative]) {
    let actual = '';
    try {
      actual = hashFile(resolved);
    } catch {
      actual = 'missing';
    }
    if (actual !== manifest.hashes[relative]) {
      reasons.push(`protected rule file hash drift: ${relative}. Restore the approved baseline or request owner approval.`);
    }
  }
  reasons.push(`write to owner-rule file requires approval: ${relative}. Set PAWSTACK_RULE_APPROVAL=1 only for an owner-approved change.`);
  return { allowed: false, reasons };
}

function readPayload() {
  const raw = fs.readFileSync(0, 'utf8').trim();
  if (!raw) return {};
  try {
    const payload = JSON.parse(raw);
    return payload?.tool_input ?? payload?.input ?? payload;
  } catch {
    return {};
  }
}

function main() {
  const input = readPayload();
  const result = inspectRuleWrite({ path: input.path, cwd: input.cwd ?? process.cwd() });
  if (!result.allowed) {
    for (const reason of result.reasons) console.error(`pawstack rule guard: ${reason}`);
    process.exit(2);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) main();
