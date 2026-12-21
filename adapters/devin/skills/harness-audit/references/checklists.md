<!-- Adapted from mcode-stack (MIT), github.com/MiniMax-AI/mcode-stack at 0db1b4f, stacks/ronny/skills/{long-command-check,long-session-check,context-tax-audit,tool-budget-audit}. Licence notice: NOTICE.md in this skill's folder. -->
# Harness audit checklists
Answer each item with pass, fail or `unknown` and its evidence. Copy only the lists you need.

## Long commands
While a command runs in the foreground the model sends no requests, so the provider's prompt cache can expire and the next turn pays for the whole prefix again.

| # | Item | Question |
|---|---|---|
| 1 | Foreground cap | What is the longest foreground wait, and is it well under the host's cache lifetime with room for generation? |
| 2 | Same process | When a command moves to the background, is it the same process, or killed and started again? |
| 3 | Deadline | Does reading background output leave the original deadline in place, so a stuck command still ends? |
| 4 | Delivery | Does the model learn of a finished task from a notification, or only by polling? |
| 5 | Placement | Is the notification appended at the end, leaving the cached prefix untouched? |
| 6 | Polling | Is a blocking wait capped, and do repeated unchanged reads get a hint to stop (pawstack `bounded-wait`, E18)? |
| 7 | Output size | Is large output truncated or written to a file, and is cut output labelled as cut? |
| 8 | Precondition | Where the host cannot read background results, is backgrounding off? |

## Compaction and long sessions
Compaction and memory both lose detail. What would hurt to lose belongs in a file before compaction, not in the summary.

| # | Item | Question |
|---|---|---|
| 1 | State on disk | Does the `PreCompact` hook (where the host has one) persist branch, head, dirty files and worktrees (E22)? Hosts without it: which file carries that state? |
| 2 | Pairs | When old tool results are cleared, are calls and results removed together? |
| 3 | Instructions | Does manual compaction accept what to keep and what comes next? |
| 4 | Headroom | Does automatic compaction start early enough to leave room for the summary, and can the session go on if compaction fails? |
| 5 | Cache | Can the compaction request reuse the cache, and does it run rarely enough not to keep breaking it? |
| 6 | Once per session | Does the session-start line arrive once per session id, not again after compaction or resume (E29)? |
| 7 | Unread results | Is a finished but unread background result tracked outside the conversation, so compaction does not lose it? |
| 8 | Memory scope | Are long-lived rules short and on-demand, with progress and todos kept out of long-term memory? Is truncation of an over-budget rule file visible (E21)? |

## Context cost
Every request carries the always-on block, the skill list and the tool definitions. Stable text first, changing text last: one changed byte early in the prefix invalidates everything after it.

| # | Item | Question |
|---|---|---|
| 1 | Inventory | Which parts does one real request carry besides the user's text (always-on block, skill list, tool definitions, per-turn blocks)? `check_budgets.py` reports only always-on bytes, frontmatter totals and the heaviest skill-body bytes, not the size of every shipped file; measure runtime parts from a host request trace or a serialized payload, and write `unknown` without one. |
| 2 | Necessity | For each part, what goes wrong without it? A part with no answer is a cut candidate. |
| 3 | Volatile early | Does anything that changes per turn (time, counters, paths) sit inside the always-on block or tool definitions? |
| 4 | Frequency | Does an injected block need every turn, or only at start, on change or at key points? |
| 5 | Precision | Does it need seconds or exact counts, or would a coarser value change less often? |
| 6 | History | Are reminders already in history ever rewritten? |
| 7 | Skill list | Do on-demand skills cost only their frontmatter, inside the host's skill-list budget (Codex `skills.max_context_tokens`)? Manual-only skills hidden where the host supports it? |
| 8 | Recovery | When a part is cut, does it still reach subagents, resumed sessions and compacted sessions where it is needed? |

## Orphan cleanup
A changed adapter leaves things behind: hook entries pointing at moved shims, files the new build no longer ships, tasks started by a run that ended.

| # | Item | Question |
|---|---|---|
| 1 | Ledger | Install the previous and the changed version with the affected packs into the same explicit `--target-dir <scratch>`. Does the ledger list exactly the managed paths the new bundle expects, and is every dropped, unmodified file gone from disk? For an intentional skill retirement or rename within the same packs, a reinstall without `--allow-removed-skills` keeps the retired skill installed, tracked in the ledger, and prints `keep installed skill`: confirm that line, then retry the changed version on the scratch target with `--allow-removed-skills` before comparing paths. Use `--status` only for ledger health. |
| 2 | Hook entries | Does reinstall replace the old hook wiring in the host's settings file instead of adding a second copy, and keep the user's own hooks? |
| 3 | Uninstall | Does `install.py --uninstall` on a scratch target remove every pawstack file and hook entry, and nothing else? |
| 4 | Background tasks | Who stops tasks pawstack hooks or helpers start when the agent stops, a headless run exits or the host restarts? Are orphans marked, not shown running forever? |
| 5 | Scratch | Do hooks write state only under their state directory, and does `cleanup` or the stop guard (E9) find it? |
| 6 | Committed output | For Devin, does `build.py --write-repo-files` remove files the new build no longer emits, and does `--check` catch extras? |
