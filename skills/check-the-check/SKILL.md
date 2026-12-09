---
name: check-the-check
description: "Load before trusting a check, parser, test harness, filter or script whose output decides done, or when a result is zero, empty or a suspicious match."
---
# Check the check
1. Show it can fail: feed it one input that must fail and read the failure.
2. Fixtures use real bytes from the real tool (colour codes, line endings, encoding), not clean hand-written text.
3. A parser that matches nothing exits non-zero. Cross-check its count against a second way of counting.
4. A number that matches the expected one exactly is a reason to look again: is it reading its own input back?
5. A filter or exclusion must leave something to check; "0 of 0" proves nothing.
6. Changing a check: run old and new on the same adversarial input and compare.

**Reply:** the check, the input that made it fail, the second count, what it can still miss.
