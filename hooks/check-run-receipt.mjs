import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const REQUIRED = ['revision', 'expected_postcondition', 'actual_readback', 'probe_source', 'timestamp', 'status'];

export function inspectRunReceipt(receipt) {
  const reasons = [];
  if (!receipt || typeof receipt !== 'object' || Array.isArray(receipt)) {
    return { allowed: false, reasons: ['run receipt must be a JSON object.'] };
  }
  for (const field of REQUIRED) {
    if (receipt[field] === undefined || receipt[field] === null || receipt[field] === '') {
      reasons.push(`run receipt is missing ${field}.`);
    }
  }
  if (receipt.timestamp && Number.isNaN(Date.parse(String(receipt.timestamp)))) {
    reasons.push('timestamp must be an ISO-8601 date/time.');
  }
  if (receipt.artifact_hash !== undefined && !/^[0-9a-f]{64}$/i.test(String(receipt.artifact_hash))) {
    reasons.push('artifact_hash must be a SHA-256 hex digest.');
  }
  if (receipt.fallback_used && !receipt.fallback_acceptance) {
    reasons.push('fallback_used requires fallback_acceptance describing parity or degradation.');
  }
  if (Array.isArray(receipt.tasks)) {
    for (let i = 0; i < receipt.tasks.length; i += 1) {
      const task = receipt.tasks[i];
      if (!task || typeof task !== 'object') {
        reasons.push(`task ${i} must be an object.`);
        continue;
      }
      if (!task.id || !task.status) reasons.push(`task ${i} requires id and status.`);
      if (receipt.status === 'done' && !['done', 'success', 'passed'].includes(task.status)) {
        reasons.push(`done receipt contains non-success task ${task.id} (${task.status}).`);
      }
    }
  }
  if (Array.isArray(receipt.reviewers)) {
    for (const reviewer of receipt.reviewers) {
      if (!reviewer || !reviewer.id || !reviewer.status) reasons.push('each reviewer requires id and status.');
      else if (receipt.status === 'done' && !['healthy', 'passed', 'approved'].includes(reviewer.status)) {
        reasons.push(`done receipt contains unhealthy reviewer ${reviewer.id} (${reviewer.status}).`);
      }
    }
  }
  if (receipt.status === 'done' && reasons.length === 0 && !receipt.actual_readback) {
    reasons.push('done receipt has no actual read-back.');
  }
  return { allowed: reasons.length === 0, reasons };
}

function main() {
  const file = process.argv[2];
  if (!file) {
    console.error('pawstack run receipt: pass a JSON receipt file.');
    process.exit(2);
  }
  let receipt;
  try {
    receipt = JSON.parse(fs.readFileSync(path.resolve(file), 'utf8'));
  } catch (error) {
    console.error(`pawstack run receipt: ${error.message}`);
    process.exit(2);
  }
  const result = inspectRunReceipt(receipt);
  if (!result.allowed) {
    for (const reason of result.reasons) console.error(`pawstack run receipt: ${reason}`);
    process.exit(2);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) main();
