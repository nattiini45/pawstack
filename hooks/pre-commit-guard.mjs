import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024;

const FORBIDDEN_PATH_RULES = [
  { re: /(^|\/)\.agents\//, reason: 'untracked/local .agents/ tooling directory' },
  { re: /(^|\/)\.qa\//, reason: 'local .qa/ scratch output' },
  { re: /(^|\/)\.work\//, reason: 'local .work/ scratch/venv output' },
  { re: /(^|\/)\.env(\.local|\.prod|\.production)?$/, reason: 'secret environment file (only .env.example/.sample/.template allowed)' },
  { re: /\.(log|err|aab|apk|jks|keystore)$/i, reason: 'generated log, binary build, or signing keystore artifact' },
  { re: /(^|\/)service[-_]?account[^/]*\.json$/i, reason: 'service account credential file' },
];

const LOCAL_HOME_PATH_RE = /([A-Za-z]:\\Users\\[^\s"'`]+|\/Users\/[A-Za-z0-9._-]+\/|\/home\/[A-Za-z0-9._-]+\/)/;
const PRIVATE_IP_RE = /\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b/;
const SECRET_PATTERNS = [
  { re: /-----BEGIN [A-Z ]+ PRIVATE KEY-----/, label: 'private key block' },
  { re: /\bghp_[A-Za-z0-9]{20,}\b/, label: 'GitHub personal access token' },
  { re: /\bgho_[A-Za-z0-9]{20,}\b/, label: 'GitHub OAuth token' },
  { re: /\bAIza[0-9A-Za-z\-_]{30,}\b/, label: 'Google API key' },
  { re: /\bsk-(?:proj-|live-|test-)?[A-Za-z0-9]{20,}\b/, label: 'API secret key (sk-)' },
  { re: /\bsk_[A-Za-z0-9]{20,}\b/, label: 'API secret key (sk_)' },
];

export function checkAuthor({
  authorName,
  requiredAuthor = process.env.PAWSTACK_REQUIRED_AUTHOR || 'nattiini45',
  allowAny = process.env.PAWSTACK_ALLOW_ANY_AUTHOR === '1',
}) {
  if (allowAny) return [];
  const actual = String(authorName || '').trim();
  if (actual !== requiredAuthor) {
    return [`git user.name is "${actual || '(unset)'}", expected "${requiredAuthor}" (E2)`];
  }
  return [];
}

export function checkStagedPaths(entries, { maxBytes = DEFAULT_MAX_FILE_BYTES } = {}) {
  const errors = [];
  for (const entry of entries) {
    const status = String(entry.status || '').trim();
    if (status.startsWith('D')) continue;
    const normalized = String(entry.path || '').replace(/\\/g, '/');

    for (const rule of FORBIDDEN_PATH_RULES) {
      if (rule.re.test(normalized)) {
        errors.push(`${normalized}: blocked path (${rule.reason}) (E9)`);
        break;
      }
    }

    if (typeof entry.size === 'number' && entry.size > maxBytes) {
      errors.push(`${normalized}: size ${entry.size} bytes exceeds limit ${maxBytes} bytes (E9)`);
    }
  }
  return errors;
}

export function checkPrivacyAndSecrets(addedLines, { customTerms = [] } = {}) {
  const errors = [];
  const loweredTerms = customTerms.map((t) => t.trim().toLowerCase()).filter(Boolean);

  for (const item of addedLines) {
    const text = String(item.text || '');
    if (text.includes('pawstack-allow')) continue;

    if (LOCAL_HOME_PATH_RE.test(text)) {
      errors.push(`${item.file}:${item.line}: local user home path detected (E2)`);
    }

    if (PRIVATE_IP_RE.test(text)) {
      errors.push(`${item.file}:${item.line}: private RFC1918 IP address detected (E2)`);
    }

    for (const sec of SECRET_PATTERNS) {
      if (sec.re.test(text)) {
        errors.push(`${item.file}:${item.line}: ${sec.label} detected (E2)`);
      }
    }

    if (loweredTerms.length > 0) {
      const lowerText = text.toLowerCase();
      for (const term of loweredTerms) {
        if (lowerText.includes(term)) {
          errors.push(`${item.file}:${item.line}: blocked privacy term "${term}" detected (E2)`);
        }
      }
    }
  }
  return errors;
}

export function checkPythonUtf8(addedLines) {
  const errors = [];
  const byFile = new Map();
  for (const item of addedLines) {
    if (!String(item.file || '').endsWith('.py')) continue;
    if (!byFile.has(item.file)) byFile.set(item.file, []);
    byFile.get(item.file).push(item);
  }

  const binaryModeRe = /['"][rwxat+]*b[rwxat+]*['"]/i;
  const openCallRe = /\bopen\s*\(/;
  const pathTextRe = /\.(?:read_text|write_text)\s*\(/;

  for (const [file, items] of byFile.entries()) {
    for (let i = 0; i < items.length; i++) {
      const { line, text } = items[i];
      const trimmed = text.trim();
      if (!trimmed || trimmed.startsWith('#') || text.includes('pawstack-allow')) continue;

      const isOpen = openCallRe.test(text);
      const isPathText = pathTextRe.test(text);
      if (!isOpen && !isPathText) continue;

      // Gather up to 4 contiguous added lines when a call spans multiple lines.
      let snippet = text;
      let j = i;
      while (!snippet.includes(')') && j + 1 < items.length && items[j + 1].line === items[j].line + 1 && j - i < 4) {
        j += 1;
        snippet += ' ' + items[j].text;
      }

      if (snippet.includes('pawstack-allow')) continue;
      if (/\bencoding\s*=/.test(snippet)) continue;
      if (isOpen && binaryModeRe.test(snippet)) continue;

      const kind = isOpen ? 'open()' : 'read_text()/write_text()';
      errors.push(`${file}:${line}: Python ${kind} missing explicit encoding="utf-8" (E11)`);
    }
  }
  return errors;
}

export function parseAddedDiffLines(diffText) {
  const added = [];
  let currentFile = null;
  let currentLine = 0;

  for (const rawLine of String(diffText || '').split(/\r?\n/)) {
    if (rawLine.startsWith('+++ b/')) {
      currentFile = rawLine.slice(6).trim();
      continue;
    }
    if (rawLine.startsWith('+++ /dev/null')) {
      currentFile = null;
      continue;
    }
    if (rawLine.startsWith('@@ ')) {
      const m = /\+(\d+)/.exec(rawLine);
      currentLine = m ? Number(m[1]) : 0;
      continue;
    }
    if (rawLine.startsWith('+') && !rawLine.startsWith('+++')) {
      if (currentFile) {
        added.push({ file: currentFile, line: currentLine, text: rawLine.slice(1) });
      }
      currentLine += 1;
    }
  }
  return added;
}

export function loadPrivacyTerms(termsPath = process.env.PAWSTACK_PRIVACY_TERMS) {
  if (!termsPath || !fs.existsSync(termsPath)) return [];
  return fs
    .readFileSync(termsPath, 'utf-8')
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith('#'));
}

export function runPreCommitChecks({ authorName, entries, addedLines, customTerms = [], maxBytes = DEFAULT_MAX_FILE_BYTES, allowAnyAuthor }) {
  return [
    ...checkAuthor({ authorName, allowAny: allowAnyAuthor }),
    ...checkStagedPaths(entries, { maxBytes }),
    ...checkPrivacyAndSecrets(addedLines, { customTerms }),
    ...checkPythonUtf8(addedLines),
  ];
}

function git(args) {
  return execFileSync('git', args, { encoding: 'utf-8', maxBuffer: 20 * 1024 * 1024 });
}

function main() {
  if (process.env.PAWSTACK_SKIP_HOOKS === '1') process.exit(0);

  const authorName = git(['config', 'user.name']).trim();
  const statusOut = git(['diff', '--cached', '--name-status', '--no-renames']);
  const entries = [];
  for (const row of statusOut.split(/\r?\n/)) {
    if (!row.trim()) continue;
    const [status, ...rest] = row.split('\t');
    const filePath = rest.join('\t');
    let size = 0;
    if (!status.startsWith('D')) {
      try {
        size = Number(git(['cat-file', '-s', `:${filePath}`]).trim()) || 0;
      } catch {
        size = 0;
      }
    }
    entries.push({ status, path: filePath, size });
  }

  const diffOut = git(['diff', '--cached', '-U0', '--no-color']);
  const addedLines = parseAddedDiffLines(diffOut);
  const customTerms = loadPrivacyTerms();
  const maxBytes = Number(process.env.PAWSTACK_MAX_FILE_BYTES || DEFAULT_MAX_FILE_BYTES);

  const errors = runPreCommitChecks({ authorName, entries, addedLines, customTerms, maxBytes });
  if (errors.length > 0) {
    console.error('pawstack pre-commit guard blocked commit:');
    for (const err of errors) console.error(`  - ${err}`);
    console.error('Fix the findings above (or use inline "pawstack-allow" / PAWSTACK_SKIP_HOOKS=1 if intentional).');
    process.exit(1);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
