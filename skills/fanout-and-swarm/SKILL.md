---
name: fanout-and-swarm
description: "Load before launching parallel subagents, dynamic workflows, or a multi-agent swarm."
---
# Fan-out and swarm
1. Partition file ownership before spawning; never let two writers edit the same file.
2. Never inherit a parent execution turn into workflow children (`type_name="self"` deadlocks on plan-review gates); use read-only or dedicated custom worker types.
3. Run a 1-item canary first before fanning out N parallel workers. Checkpoint each completed item to scratch JSON keyed by task so retries or quota resets skip finished work.
4. Give every worker a step or time budget and a failing done check.
5. Background workers never fire interactive approval prompts (they time out silently); have workers write and syntax-check one fail-fast script inside the sandbox for the lead agent to run once.
6. Run an independent non-author verifier over the merged result before reporting done.

**Reply:** canary result, workers run/completed, checkpoint path, verifier verdict.
