# Qoder binding

Host facts for agents running in the Qoder desktop app. Each was hit in real sessions; re-check after a Qoder update and delete what no longer holds.

| Quirk | Do instead |
|---|---|
| Write replaces a whole file and can silently truncate long content | Edit existing files; after a large Write, check the line count and `git diff --stat` |
| Edit fails on stale or whitespace-heavy anchors ("0 occurrences", "continuation_context mismatch") | Read the file again; anchor on one short unique line |
| The Grep tool can return false negatives | Confirm a negative with shell `grep` before deleting or concluding "unused" |
| Bash heredocs break on apostrophes and backslashes; the terminal may be PowerShell | Write the text to a scratch file and pass it with `--body-file` / `-F`; check the shell before using POSIX syntax |
| Edits outside the workspace are refused | User-level config goes through the settings tool or CLI; one refusal means change route |
| Out-of-workspace access is judged per command; `cd X && …` trips the scope check | Use the read-only form (`ls`, Read) or absolute paths without `cd` |
| A subagent pinned to a model id that no longer exists fails to start ("custom model not found", "model inherit not found") | Pin `model: auto` or a model from the table; dispatch once before a long run |
| The Agent tool roster and the app's agent registry differ | List the roster before naming a `subagent_type` |
| Chat sessions: callbacks are off unless set on each send; replies are cut at roughly 8,000 characters; a turn-limit stop can look like a failure | `callbackMode: supervise` on every send; report contract in the brief; check artifacts |
| Typing "commit" may resolve to a skill; without a `commit` skill it fails "skill not found" | Install `skills/commit` |
| A rejected question followed by the same prompt is the Retry button | Ask the questions again |
| The in-app browser cannot screenshot (0×0 viewport) or mount WebGL; Computer Use stops on localhost URLs | Structural checks via script, then the owner's own browser; say what was not seen |
| A listed skill does not mean its binary is installed | Run `--version` before relying on it |
| Hooks: exit 2 blocks and feeds stderr to the agent; Stop hooks must exit 0 when `stop_hook_active` is true (read: docs.qoder.com/extensions/hooks, IDE page, 2026-12-09; the desktop app's CLI hook page was not checked) | See `hooks/` |
