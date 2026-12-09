// PostToolUse. Matcher: Edit|Write|MultiEdit|Bash|PowerShell.
// E21 text hygiene, E13 gates moved, exit-code reads (evidence-or-label).
import { readFileSync, existsSync } from 'node:fs';
import { relative, isAbsolute, join } from 'node:path';
import { readInput, projectDir, loadConfig, note, pass } from './lib.mjs';

const input = readInput();
const dir = projectDir(input);
const cfg = loadConfig(dir);
const tool = input.tool_name || '';
const ti = input.tool_input || {};
const out = [];

if (['Edit', 'Write', 'MultiEdit'].includes(tool) && ti.file_path) {
  const abs = isAbsolute(ti.file_path) ? ti.file_path : join(dir, ti.file_path);
  const rel = relative(dir, abs).replace(/\\/g, '/');
  if (existsSync(abs)) {
    const buf = readFileSync(abs);
    const text = buf.toString('utf8');
    if (buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf && /\.(json|m?js|ts|tsx|ya?ml)$/i.test(abs)) {
      out.push(`E21: ${rel} starts with a UTF-8 BOM; JSON and JS parsers reject it.`);
    }
    if (/\u00C3[\u0080-\u00BF]|\u00E2\u20AC|\uFFFD/.test(text)) {
      out.push(`E21: ${rel} contains mojibake (\u00C3., \u00E2\u20AC or U+FFFD). Check the encoding the file was written with.`);
    }
    if (/\.ps1$/i.test(abs) && /[^\x00-\x7F]/.test(text) && !(buf[0] === 0xef && buf[1] === 0xbb)) {
      out.push(`E21: ${rel} has non-ASCII text without a BOM; PowerShell 5.1 misreads it.`);
    }
    const crlf = (text.match(/\r\n/g) || []).length;
    const lf = (text.match(/\n/g) || []).length - crlf;
    if (crlf && lf) {
      out.push(`E21: ${rel} now mixes CRLF (${crlf}) and LF (${lf}) line endings. Keep the file's original ending throughout.`);
    }
    const gateRe = new RegExp(cfg.gatePatterns.join('|'), 'i');
    if (gateRe.test(rel) || /\b(maxSize|max_size|budget|threshold|timeout|retries)\b\s*[:=]/.test(String(ti.new_string || ''))) {
      out.push(`E13: ${rel} holds a gate (cap, budget, threshold, timeout or retry). Gates are not moved to pass: if this loosens one, report the measurement and ask the owner instead.`);
    }
  }
}

if (tool === 'Bash' || tool === 'PowerShell') {
  const cmd = String(ti.command || '');
  const resp = typeof input.tool_response === 'string' ? input.tool_response : JSON.stringify(input.tool_response || '');
  if (/NativeCommandError/.test(resp)) {
    out.push('PowerShell 5.1 wrapped a native tool\'s stderr as an error; the exit code is not the outcome. Read the output.');
  }
  if (/\brobocopy\b/i.test(cmd)) {
    out.push('robocopy exit codes 0-7 mean success (1 = files copied); 8 and above are failures.');
  }
  if (/\|\s*(tail|head|grep|Select-Object)\b/.test(cmd) && /\b(test|vitest|jest|pytest|build|tsc)\b/.test(cmd) && !/pipefail|PIPESTATUS/.test(cmd)) {
    out.push('The exit code above is the pipe\'s last command, not the test or build. Read the result lines.');
  }
}

if (out.length) note('PostToolUse', out.join('\n'));
pass();
