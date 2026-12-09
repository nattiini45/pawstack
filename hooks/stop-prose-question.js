#!/usr/bin/env node
// Stop. Opt-in (owner decision pending). Blocks once when a turn ends on a question written as prose.
const { input, block } = require("./lib");
const inp = input();
if (inp.stop_hook_active) process.exit(0);
const tail = String(inp.last_assistant_message || "").trim().slice(-400);
const asks = /(should I|shall I|do you want|want me to|would you like|which (one|option)|prefer)[^.!]*\?\s*$/i;
if (!asks.test(tail)) process.exit(0);
block("E16 ask-tool",
  "Your turn ends on a question written as prose, which the owner cannot answer as a decision. If you need a decision, ask it with the ask tool (one multiple-choice question, your pick first). If you don't, remove the question and state what you chose.");
