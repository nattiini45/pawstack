// Pure checks shared by the git pre-commit and pre-push hooks.
import { findLeak } from "../lib.mjs";

// Env files and local agent settings never go into a commit (.example/.sample/.template are fine).
export function forbiddenPaths(paths) {
  return paths.filter((p) => {
    const name = p.split("/").pop();
    if (/^\.env(\..+)?$/.test(name) && !/\.(example|sample|template|dist)$/.test(name)) return true;
    return /(^|\/)\.claude\/settings\.local\.json$/.test(p);
  });
}

// "Name <email>" from `git var GIT_AUTHOR_IDENT` against the one allowed identity.
export function identityMismatch(ident, want) {
  if (!want) return null;
  const m = (ident || "").match(/^(.*?) <([^>]*)>/);
  const w = want.trim().match(/^(.*?) <([^>]*)>/);
  if (!m || !w) return null;
  return m[1] === w[1] && m[2].toLowerCase() === w[2].toLowerCase() ? null : `${m[1]} <${m[2]}> is not the allowed identity ${w[1]} <${w[2]}>`;
}

// CI's Node majors (a number or a matrix list) against the Node that wrote the staged lockfile.
// Any major CI runs is fine: CI tests that one too.
export function lockfileMismatch(ciMajors, localMajor) {
  const list = [].concat(ciMajors || []).filter(Boolean);
  if (!list.length || !localMajor || list.includes(localMajor)) return null;
  const ci = Math.min(...list);
  return `package-lock.json is staged under Node ${localMajor}, but CI runs Node ${list.join(", ")}. Regenerate it under Node ${ci} (for example \`npx -p node@${ci} -- npm install --package-lock-only\`) and check \`npm ci\` there.`;
}

// Added lines of a unified diff (no file headers) that match a leak pattern, with their file.
export function addedLineLeaks(diff, patterns) {
  const hits = [];
  let file = null;
  for (const line of diff.split("\n")) {
    if (line.startsWith("+++ ")) { file = line.slice(4).replace(/^b\//, ""); continue; }
    if (!line.startsWith("+") || line.startsWith("+++")) continue;
    const leak = findLeak(line.slice(1), patterns);
    if (leak) hits.push({ file, ...leak });
  }
  return hits;
}

// Lines of pre-push stdin: "<local ref> <local sha> <remote ref> <remote sha>".
export function pushedRefs(stdin) {
  return stdin.split("\n").map((l) => l.trim().split(/\s+/)).filter((p) => p.length === 4)
    .map(([localRef, localSha, remoteRef, remoteSha]) => ({ localRef, localSha, remoteRef, remoteSha }));
}

export const ZERO = /^0+$/;
export const isDefaultRef = (ref, def) => ref === `refs/heads/${def || "main"}` || /^refs\/heads\/(main|master)$/.test(ref);
