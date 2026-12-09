import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { checkPrivacyAndSecrets, loadPrivacyTerms } from './pre-commit-guard.mjs';

const ZERO_SHA = '0'.repeat(40);
const LOCAL_HOME_PATH_RE = /([A-Za-z]:\\Users\\[^\s"'`]+|\/Users\/[A-Za-z0-9._-]+\/|\/home\/[A-Za-z0-9._-]+\/)/;

export function checkPushRef({
  remoteRef,
  localBranch = '',
  allowMainPush = process.env.PAWSTACK_ALLOW_MAIN_PUSH === '1',
  customTerms = [],
}) {
  const errors = [];
  if (!allowMainPush && (remoteRef === 'refs/heads/main' || remoteRef === 'refs/heads/master')) {
    errors.push(`direct push to ${remoteRef} blocked; push a branch and open a PR or set PAWSTACK_ALLOW_MAIN_PUSH=1 (E12)`);
  }

  const branchLabel = localBranch || remoteRef.replace(/^refs\/heads\//, '');
  if (LOCAL_HOME_PATH_RE.test(branchLabel)) {
    errors.push(`branch name "${branchLabel}" contains a local user path (E2)`);
  }
  const lower = branchLabel.toLowerCase();
  for (const term of customTerms.map((t) => t.trim().toLowerCase()).filter(Boolean)) {
    if (lower.includes(term)) {
      errors.push(`branch name "${branchLabel}" contains blocked privacy term "${term}" (E2)`);
    }
  }
  return errors;
}

export function checkRemote({ remoteName, remoteUrl, allowedRemote }) {
  if (!allowedRemote) return [];
  const target = String(allowedRemote).trim();
  if (!target) return [];
  if (remoteName === target || remoteUrl === target || String(remoteUrl || '').includes(target)) {
    return [];
  }
  return [`push to remote "${remoteName}" (${remoteUrl}) blocked; allowedRemote is "${target}" (E12)`];
}

export function checkCommitMetadata(
  commits,
  {
    requiredAuthor = process.env.PAWSTACK_REQUIRED_AUTHOR || 'nattiini45',
    allowAnyAuthor = process.env.PAWSTACK_ALLOW_ANY_AUTHOR === '1',
    customTerms = [],
  } = {},
) {
  const errors = [];
  for (const c of commits) {
    const shortSha = String(c.sha || '').slice(0, 7) || '(commit)';
    if (!allowAnyAuthor) {
      if (String(c.authorName || '').trim() !== requiredAuthor) {
        errors.push(`${shortSha}: author "${c.authorName}" != "${requiredAuthor}" (E2)`);
      }
      if (String(c.committerName || '').trim() !== requiredAuthor) {
        errors.push(`${shortSha}: committer "${c.committerName}" != "${requiredAuthor}" (E2)`);
      }
    }
    const msgLines = String(c.message || '')
      .split(/\r?\n/)
      .map((text, idx) => ({ file: `${shortSha} commit message`, line: idx + 1, text }));
    errors.push(...checkPrivacyAndSecrets(msgLines, { customTerms }));
  }
  return errors;
}

function git(args) {
  return execFileSync('git', args, { encoding: 'utf-8', maxBuffer: 20 * 1024 * 1024 });
}

function resolveAllowedRemote() {
  try {
    const cfg = git(['config', '--get', 'pawstack.allowedRemote']).trim();
    if (cfg) return cfg;
  } catch {
    // not configured
  }
  try {
    const root = git(['rev-parse', '--show-toplevel']).trim();
    const marker = path.join(root, '.pawstack-remote');
    if (fs.existsSync(marker)) {
      return fs.readFileSync(marker, 'utf-8').trim();
    }
  } catch {
    // ignore
  }
  return '';
}

function readCommits(rangeSpec) {
  const raw = git(['log', '--format=%H%x1f%an%x1f%cn%x1f%B%x1e', rangeSpec]);
  const commits = [];
  for (const rec of raw.split('\x1e')) {
    if (!rec.trim()) continue;
    const [sha, authorName, committerName, ...rest] = rec.split('\x1f');
    commits.push({
      sha: (sha || '').trim(),
      authorName: (authorName || '').trim(),
      committerName: (committerName || '').trim(),
      message: rest.join('\x1f'),
    });
  }
  return commits;
}

function main() {
  if (process.env.PAWSTACK_SKIP_HOOKS === '1') process.exit(0);

  const remoteName = process.argv[2] || '';
  const remoteUrl = process.argv[3] || '';
  const allowedRemote = resolveAllowedRemote();
  const customTerms = loadPrivacyTerms();

  const errors = [...checkRemote({ remoteName, remoteUrl, allowedRemote })];

  const stdin = fs.readFileSync(0, 'utf-8');
  for (const line of stdin.split(/\r?\n/)) {
    if (!line.trim()) continue;
    const [localRef, localSha, remoteRef, remoteSha] = line.trim().split(/\s+/);
    if (!localSha || localSha === ZERO_SHA) continue; // branch deletion

    const localBranch = (localRef || '').replace(/^refs\/heads\//, '');
    errors.push(...checkPushRef({ remoteRef: remoteRef || '', localBranch, customTerms }));

    const range = remoteSha && remoteSha !== ZERO_SHA ? `${remoteSha}..${localSha}` : localSha;
    const commits = readCommits(range);
    errors.push(...checkCommitMetadata(commits, { customTerms }));
  }

  if (errors.length > 0) {
    console.error('pawstack pre-push gate blocked push:');
    for (const err of errors) console.error(`  - ${err}`);
    process.exit(1);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
