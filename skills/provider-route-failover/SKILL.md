---
name: provider-route-failover
description: "Load before changing a model/provider/fallback, or when diagnosing 401/402/429, quota, credit or model-unavailable failures."
---

# Provider route failover

1. Verify the provider's current docs and live `/models` response before editing config. Model ids, prefixes, effort flags and auth routes differ by provider; a slug that works on one can fail on another.
2. Classify the failure before retrying: invalid credential, expired key, plan/quota exhaustion, transient rate limit, model unavailable, gateway limit, or upstream provider limit. Quota exhaustion is not transient; a new key may not reset a workspace quota.
3. Never silently substitute model, provider, account or assignee. The owner chooses the route. State the cost/account/risk change before switching to a paid or metered fallback.
4. Write the fallback order explicitly. Exhaust the owner's preferred routes before a metered route; do not let an overnight chain drain a plan that was meant to be last.
5. Probe the exact route with one real request, then read the session/billing record back. Config written is not proof of the model that answered.
6. Attribute every limit to its source and record the reset window when the provider gives one. A rejected credential is reported once, not retried in a loop.
7. Keep auxiliary and vision routes visible; they can spend the same quota as the main agent. Clear stale session pins after a profile route change and read back the model that actually serves the next turn.

**Prevents:** silent model swaps, wrong-provider model ids, repeated 401/429 loops, and unexpected overnight spend.

**Reply:** failure class, verified route, fallback order, probe result, billing/provider read-back, owner decision needed.
