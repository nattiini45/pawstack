---
name: provider-route-failover
description: Load on model route changes or quota and auth errors. Verify live models, classify the failure, never swap silently, probe and read billing back.
pack: hermes-ops
---
# Provider route failover
1. Verify the provider's current docs and live models list before editing config. Model ids, prefixes, effort flags and auth routes differ by provider; a slug that works on one can fail on another.
2. Classify the failure before any retry: invalid credential, expired key, plan or quota exhaustion, transient rate limit, model unavailable, gateway limit, upstream provider limit. Quota exhaustion is not transient, and a new key may not reset a workspace quota.
3. Never silently substitute model, provider, account or assignee. The owner chooses the route. State the cost, account and risk change and ask via {{TOOL:ask}} before switching to a paid or metered fallback.
4. Write the fallback order explicitly. Exhaust the owner's preferred routes before a metered one; an overnight chain must not drain a plan meant to be last (`paid-spend`).
5. Probe the exact route with one real request, then read the session or billing record back. Written config is not proof of the model that answered.
6. Attribute every limit to its source and record the reset window. A rejected credential is reported once, never retried in a loop.
7. Keep auxiliary and vision routes visible; they can spend the main quota. After a profile route change, clear stale session pins and read back the model that serves the next turn.

**Reply:** failure class, verified route, fallback order, probe result, billing read-back, owner decision needed.
