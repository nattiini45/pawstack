#!/usr/bin/env node
// UserPromptSubmit. Adds one line of context for two misreads: the Retry button, and a question taken as a go.
const { input, context, loadState, saveState } = require("./lib");
const inp = input();
const sid = inp.session_id || "nosession";
const prompt = String(inp.prompt || "").trim();
const state = loadState(sid, "prompt");
const last = state.last;
saveState(sid, "prompt", { last: prompt });
if (!prompt || prompt.startsWith("/")) process.exit(0);

if (last && prompt === last) {
  context("UserPromptSubmit",
    "pawstack E15: this prompt is identical to the previous one, so it is most likely the Retry button. If you had asked questions, ask them again with the ask tool; it is not an answer.");
}

const verb = "(implement|fix|commit|build|create|add|change|update|remove|delete|refactor|write|make|run|deploy|merge|push|apply|continue|start)";
const go = new RegExp(`^(please\\s+)?${verb}\\b|\\b(can|could|would|will) you (please )?${verb}\\b|\\b(go ahead|do it|proceed)\\b`, "i");
if (prompt.endsWith("?") && prompt.length < 600 && !go.test(prompt)) {
  context("UserPromptSubmit",
    "pawstack E15: the owner asked a question. Answer it; do not edit files or start work unless they say go.");
}
process.exit(0);
