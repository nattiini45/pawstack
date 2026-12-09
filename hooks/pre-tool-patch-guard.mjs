import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export function countOccurrences(text, needle) {
  if (!needle) return 0;
  let count = 0;
  let offset = 0;
  while (offset <= text.length - needle.length) {
    const found = text.indexOf(needle, offset);
    if (found === -1) break;
    count += 1;
    offset = found + needle.length;
  }
  return count;
}

export function inspectPatch({ path: filePath, oldString, newString, replaceAll = false, cwd = process.cwd() }) {
  const reasons = [];
  if (!filePath) {
    return { allowed: false, reasons: ['patch is missing required field "path".'] };
  }
  if (typeof oldString !== 'string' || oldString.length === 0) {
    return { allowed: false, reasons: ['patch is missing a non-empty "old_string".'] };
  }
  if (typeof newString !== 'string') {
    return { allowed: false, reasons: ['patch is missing required field "new_string".'] };
  }
  if (newString === oldString) {
    reasons.push('patch would make no change (new_string equals old_string).');
  }

  const resolved = path.resolve(cwd, filePath);
  if (!fs.existsSync(resolved)) {
    reasons.push(`patch target does not exist: ${filePath}. Search for the file or re-read the workspace before retrying.`);
    return { allowed: false, reasons };
  }

  let text;
  try {
    text = fs.readFileSync(resolved, 'utf8');
  } catch (error) {
    reasons.push(`patch target could not be read as UTF-8 text: ${filePath} (${error.message}).`);
    return { allowed: false, reasons };
  }
  if (text.includes('\u0000')) {
    reasons.push(`patch target appears to be binary: ${filePath}.`);
    return { allowed: false, reasons };
  }

  const matches = countOccurrences(text, oldString);
  if (matches === 0) {
    reasons.push(`old_string was not found in ${filePath}. Re-read the current file; do not retry the same patch unchanged.`);
  } else if (matches > 1 && !replaceAll) {
    reasons.push(`old_string matches ${matches} locations in ${filePath}. Add unique context or set replace_all=true intentionally.`);
  }

  return { allowed: reasons.length === 0, reasons };
}

function readPayload(argv) {
  const direct = {};
  for (let i = 2; i < argv.length; i += 1) {
    if (argv[i] === '--path' && i + 1 < argv.length) direct.path = argv[++i];
    else if (argv[i] === '--old-string' && i + 1 < argv.length) direct.old_string = argv[++i];
    else if (argv[i] === '--new-string' && i + 1 < argv.length) direct.new_string = argv[++i];
    else if (argv[i] === '--replace-all') direct.replace_all = true;
    else if (argv[i] === '--cwd' && i + 1 < argv.length) direct.cwd = argv[++i];
  }
  if (direct.path !== undefined) return direct;

  const raw = fs.readFileSync(0, 'utf8').trim();
  if (!raw) return {};
  try {
    const payload = JSON.parse(raw);
    return payload?.tool_input ?? payload?.input ?? payload;
  } catch {
    return { path: raw };
  }
}

function main() {
  const input = readPayload(process.argv);
  const result = inspectPatch({
    path: input.path,
    oldString: input.old_string ?? input.oldString,
    newString: input.new_string ?? input.newString,
    replaceAll: Boolean(input.replace_all ?? input.replaceAll),
    cwd: input.cwd ?? process.cwd(),
  });
  if (!result.allowed) {
    for (const reason of result.reasons) console.error(`pawstack patch guard: ${reason}`);
    process.exit(2);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) main();
