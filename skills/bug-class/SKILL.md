---
name: bug-class
description: "Load when fixing a bug the owner reported from a screen, log or review, and before a rename of a product, package, slug or id."
---
# Fix the class
1. Name the cause as a pattern (code shape, token, API, identifier), not as the screen it showed up on. The owner's screenshots are examples, not the list.
2. Search the whole repo for the pattern, including styles, config, generated files, stashes and other platforms. For a rename: every case variant, bundle and package id, slug, scheme and project id.
3. For a rename, also read each remote identity live (build service, store, crash reporter, auth provider). Mark the ones that cannot be renamed.
4. List every hit with file:line. Fix them all, or name what is left and why.
5. Add a guard that fails on the pattern: a lint rule, a test, or a pre-commit term (`.pawstack/wrong-names`).
6. Check on the real build, on each platform the pattern touches.

**Reply:** the pattern, the hit list, the guard, what is left.
