---
name: paid-spend
description: "Load before anything that spends credits, money or quota: a paid generation API, cloud GPU, metered CI minutes, or a fan-out of many agents."
---
# Paid spend
1. Read the balance and the owner's cap for this project (ledger: E16). No cap on file: ask for one before the first call.
2. Get the estimate per call (provider estimate, minutes per CI run, tokens per agent). Pick the smallest size, length and count that covers what the user will see.
3. Ask once with the numbers: count × cost, balance after, what it buys. The go covers that batch only.
4. Pilot one, check it on the real build, then run the rest.
5. Log each call in the ledger (id, what, cost) and report spend against the cap at each step.
6. Quota or rate-limit error: stop. No retry, no model or provider switch. Report the reset time.

**Reply:** ledger delta, balance read back, what is left of the cap.
