#!/usr/bin/env node
// git pre-commit: env files, commit identity, lockfile Node version, private terms in added lines.
// Install globally with core.hooksPath (see hooks/README.md) so clones agents make get it too.
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { PATH_LEAK_PATTERNS, ciNodeMajors, git, loadTerms, readRepoFile } from "../lib.mjs";
import { addedLineLeaks, forbiddenPaths, identityMismatch, lockfileMismatch } from "./checks.mjs";

const top = git(process.cwd(), "rev-parse", "--show-toplevel") || process.cwd();
const fails = [];

const staged = (git(top, "diff", "--cached", "--name-only", "--diff-filter=ACMR") || "").split("\n").filter(Boolean);

const bad = forbiddenPaths(staged);
if (bad.length) fails.push(`Staged files that never belong in a commit: ${bad.join(", ")}`);

const want = process.env.PAWSTACK_GIT_IDENTITY || readRepoFile(top, ".pawstack/identity");
const mismatch = identityMismatch(git(top, "var", "GIT_AUTHOR_IDENT"), want) || identityMismatch(git(top, "var", "GIT_COMMITTER_IDENT"), want);
if (mismatch) fails.push(`Commit identity: ${mismatch}`);

if (staged.some((p) => p === "package-lock.json" || p.endsWith("/package-lock.json"))) {
  const files = [".nvmrc", ".node-version"].map((n) => ({ name: n, text: readRepoFile(top, n) })).filter((f) => f.text);
  try {
    for (const n of readdirSync(join(top, ".github", "workflows"))) files.push({ name: n, text: readRepoFile(top, `.github/workflows/${n}`) || "" });
  } catch { /* no workflows */ }
  const m = lockfileMismatch(ciNodeMajors(files), Number(process.versions.node.split(".")[0]));
  if (m) fails.push(m);
}

const patterns = loadTerms(top).concat(PATH_LEAK_PATTERNS);
const wrongNames = readRepoFile(top, ".pawstack/wrong-names");
if (wrongNames) for (const l of wrongNames.split(/\r?\n/).map((s) => s.trim()).filter((s) => s && !s.startsWith("#"))) {
  patterns.push({ name: "known misspelling", re: new RegExp(`\\b${l.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`) });
}
const leaks = addedLineLeaks(git(top, "diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff") || "", patterns);
for (const l of leaks.slice(0, 5)) fails.push(`${l.name} in ${l.file}: "${l.match.slice(0, 60)}"`);

if (fails.length) {
  process.stderr.write(`pawstack pre-commit blocked this commit:\n- ${fails.join("\n- ")}\n`);
  process.exit(1);
}
