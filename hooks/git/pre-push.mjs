#!/usr/bin/env node
// git pre-push: no pushes to the default branch, private terms in pushed lines, wrong author on pushed
// commits, and the repo's local CI-equivalent gate (.pawstack/ci-local) before anything leaves the machine.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { PATH_LEAK_PATTERNS, defaultBranch, git, loadTerms, readRepoFile } from "../lib.mjs";
import { ZERO, addedLineLeaks, identityMismatch, isDefaultRef, pushedRefs } from "./checks.mjs";

const top = git(process.cwd(), "rev-parse", "--show-toplevel") || process.cwd();
const refs = pushedRefs(readFileSync(0, "utf8"));
const def = defaultBranch(top);
const fails = [];
const patterns = loadTerms(top).concat(PATH_LEAK_PATTERNS);
const want = process.env.PAWSTACK_GIT_IDENTITY || readRepoFile(top, ".pawstack/identity");

const allowDefault = process.env.PAWSTACK_ALLOW_DEFAULT_PUSH || existsSync(join(top, ".pawstack", "allow-default-push"));

for (const r of refs) {
  if (ZERO.test(r.localSha)) continue; // branch deletion
  if (isDefaultRef(r.remoteRef, def) && !allowDefault) {
    fails.push(`Push to ${r.remoteRef}. Push a branch and open a PR (the owner can set PAWSTACK_ALLOW_DEFAULT_PUSH=1 in their own shell).`);
  }
  // Only commits no remote has yet: a merge of main brings in other people's commits, which are not ours to check.
  // Merge commits are skipped for the diff, since their diff repeats what they merged.
  const fresh = [r.localSha, "--not", "--remotes"];
  const diff = git(top, "log", "-p", "--no-merges", "--unified=0", "--no-color", "--no-ext-diff", "--format=", ...fresh) || "";
  for (const l of addedLineLeaks(diff, patterns).slice(0, 5)) fails.push(`${l.name} in ${l.file}: "${l.match.slice(0, 60)}"`);
  if (want) {
    const authors = (git(top, "log", "--format=%an <%ae>", ...fresh) || "").split("\n").filter(Boolean);
    for (const a of [...new Set(authors)]) {
      const m = identityMismatch(a, want);
      if (m) fails.push(`Pushed commit author: ${m}`);
    }
  }
}

const gate = readRepoFile(top, ".pawstack/ci-local");
if (!fails.length && gate && !process.env.PAWSTACK_SKIP_CI_LOCAL) {
  const cmd = gate.split(/\r?\n/).find((l) => l.trim() && !l.trim().startsWith("#"));
  if (cmd) {
    process.stderr.write(`pawstack pre-push: running the local CI gate: ${cmd.trim()}\n`);
    const res = spawnSync(cmd, { cwd: top, shell: true, stdio: "inherit" });
    if (res.status !== 0) fails.push(`Local CI gate failed (exit ${res.status}). CI would fail the same way.`);
  }
}

if (fails.length) {
  process.stderr.write(`pawstack pre-push blocked this push:\n- ${fails.join("\n- ")}\n`);
  process.exit(1);
}
