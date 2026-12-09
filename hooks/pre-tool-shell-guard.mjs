import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

/**
 * Replace quoted string literals with spaces so operators inside quotes
 * (e.g. `echo "a && b"`) do not trigger PowerShell chaining checks.
 */
function stripQuotedSegments(command) {
  let out = '';
  let i = 0;
  while (i < command.length) {
    const ch = command[i];
    // PowerShell here-strings @" ... "@ or @' ... '@
    if (ch === '@' && (command[i + 1] === '"' || command[i + 1] === "'")) {
      const quote = command[i + 1];
      const endTag = `${quote}@`;
      const endIdx = command.indexOf(endTag, i + 2);
      if (endIdx !== -1) {
        out += ' ';
        i = endIdx + 2;
        continue;
      }
    }
    if (ch === "'" || ch === '"') {
      const quote = ch;
      i += 1;
      while (i < command.length) {
        if ((command[i] === '\\' || command[i] === '`') && quote === '"' && i + 1 < command.length) {
          i += 2;
          continue;
        }
        if (command[i] === quote) {
          i += 1;
          break;
        }
        i += 1;
      }
      out += ' ';
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

export function inspectShellCommand(command, { platform = process.platform, allowForce = false } = {}) {
  const cmd = String(command || '');
  if (!cmd.trim()) return { allowed: true, reasons: [] };

  const reasons = [];
  const unquoted = stripQuotedSegments(cmd);

  // 1. Stage-by-name guard (worker.md #6)
  if (/(?:^|[;\n|&])\s*git(?:\s+-C\s+\S+)?\s+add\b[^\n;|&]*\s(?:-A|--all|\.)(?=\s|$|[;|&])/.test(cmd)) {
    reasons.push('Broad `git add -A` / `git add .` blocked: stage files explicitly by name (worker.md #6).');
  }

  // 2. Destructive git guard (E13)
  if (/(?:^|[;\n|&])\s*git(?:\s+-C\s+\S+)?\s+reset\s+--hard(?=\s|$|[;|&])/.test(cmd)) {
    reasons.push('Destructive `git reset --hard` blocked (E13).');
  }
  if (/(?:^|[;\n|&])\s*git(?:\s+-C\s+\S+)?\s+clean\b[^\n;|&]*(?:-[a-zA-Z]*f|--force)/.test(cmd)) {
    reasons.push('Destructive `git clean -f` blocked (E13).');
  }
  if (!allowForce && /(?:^|[;\n|&])\s*git(?:\s+-C\s+\S+)?\s+push\b[^\n;|&]*(?:--force(?!=)|-f(?=\s|$|[;|&]))/.test(cmd) && !/--force-with-lease\b/.test(cmd)) {
    reasons.push('Force push (`--force` / `-f`) blocked: use `--force-with-lease` or confirm explicitly (E13).');
  }

  // 3. Windows PowerShell 5.1 host guards (E13)
  if (platform === 'win32') {
    if (/&&|\|\|/.test(unquoted)) {
      reasons.push('PowerShell 5.1 does not support `&&` or `||`: chain with `;` and check `$LASTEXITCODE` (E13).');
    }
    if (/(?:^|[;\n|&])\s*curl(?=\s|$)/.test(unquoted)) {
      reasons.push('Bare `curl` in PowerShell resolves to `Invoke-WebRequest`: call `curl.exe` explicitly (E13).');
    }
  }

  // 4. Secret dump guard (E13)
  if (/(?:^|[;\n|&])\s*(?:cat|type|Get-Content|gc|head|tail|more|less)\b[^\n;|&]*(?:\.env\.local\b|service[-_]?account[^\s;|&]*\.json)/i.test(cmd)) {
    reasons.push('Printing secret files (`.env.local` / service-account JSON) to shell output is blocked (E13).');
  }

  return { allowed: reasons.length === 0, reasons };
}

function parseArgs(argv) {
  let cmd = null;
  let platform = process.platform;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--cmd' && i + 1 < argv.length) {
      cmd = argv[++i];
    } else if (argv[i] === '--platform' && i + 1 < argv.length) {
      platform = argv[++i];
    }
  }
  return { cmd, platform };
}

function main() {
  const { cmd: argCmd, platform } = parseArgs(process.argv.slice(2));
  let command = argCmd;

  if (command === null) {
    const raw = fs.readFileSync(0, 'utf-8').trim();
    if (raw) {
      try {
        const payload = JSON.parse(raw);
        command = payload?.tool_input?.command ?? payload?.command ?? '';
      } catch {
        command = raw;
      }
    } else {
      command = '';
    }
  }

  const res = inspectShellCommand(command, { platform });
  if (!res.allowed) {
    for (const reason of res.reasons) {
      console.error(`pawstack shell guard: ${reason}`);
    }
    process.exit(2);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
