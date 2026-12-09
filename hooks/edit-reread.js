#!/usr/bin/env node
// Register on three events (see settings.example.json):
//   PostToolUseFailure "Edit|Write" — remember files whose edit failed because the text changed
//   PostToolUse "Read"              — forget a file once it has been read again
//   PreToolUse "Edit"               — block a retry on a remembered file
const { input, block, filePath, loadState, saveState } = require("./lib");
const inp = input();
const sid = inp.session_id || "nosession";
const file = filePath(inp);
if (!file) process.exit(0);
const state = loadState(sid, "edit-reread");
const event = inp.hook_event_name;

if (event === "PostToolUseFailure") {
  const err = String(inp.error || "");
  if (/0 occurrences|not found in file|String to replace not found|continuation_context mismatch|modified since read|has not been read/i.test(err)) {
    state[file] = (state[file] || 0) + 1;
    saveState(sid, "edit-reread", state);
  }
  process.exit(0);
}
if (event === "PostToolUse") {
  if (state[file]) { delete state[file]; saveState(sid, "edit-reread", state); }
  process.exit(0);
}
if (event === "PreToolUse" && state[file]) {
  block("E14 edit-reread",
    `Your last edit to ${file} failed because its text changed. Read the file again, then anchor on one short unique line. Do not resend the same old text.`);
}
process.exit(0);
