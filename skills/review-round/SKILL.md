---
name: review-round
description: "Load when a review bot, scanner or reviewer posts findings on a PR you own, or before you push a fix round."
---
# Review round
1. Read the PR's state and head first. If it is merged or closed, or the head is not yours, stop.
2. Wait until every check on the current head has finished, then take the whole round at once: the inline threads and the summary comment. A blocking finding can sit only in the summary.
3. Check each finding against the code. Mark it real, refuted (with the line that refutes it), or a product call for the owner. A bot's suggested patch is a claim too.
4. Fix up to the owner's bar. With no bar stated, fix real bugs, data, money, security and broken promises even when they are non-blocking, plus cheap, clearly correct nits; skip taste. "Only crits/warnings" stops new work but never reverts work already done.
5. Second round with new blocking findings in one area: stop patching. Write down the invariant they break, check every path that touches it, and fix the class.
6. Before the push, a reviewer that did not write the fix reads the whole diff, not only the fixed lines. Run the repo's full local gate.
7. Push once per round. A suggestion-only round gets replies, not a push. A bot that failed or skipped a head is reported to the owner; never send an empty commit to wake it.
8. Round 3 still brings new blocking findings: ask the owner for a stop rule.

**Reply:** each finding as fixed, refuted with its reason, skipped with its reason, or the owner's call; the head you pushed; ready or not ready to merge.
