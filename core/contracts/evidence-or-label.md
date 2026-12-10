<!-- Adapted from pstack (MIT); see THIRD_PARTY.md. -->
# Evidence or label
State facts with their read: source/command, when, tree/env; reuse while inputs stay unchanged, re-read after mutation. Label `observed`, `tool-reported`, `inferred`, or `unverified`; decisions need observation or an accepted stand-in. Reports, memory, docs, exit codes, and green checks are leads, not reads — read effects back, and re-read after interrupts. Numbers carry source and load; partial reads declare coverage. A check never seen failing is not a read (plant a failure). "Flaky", "pre-existing", or "false positive" need a base run or cited line; tool failure is not negative evidence. Run handed-over commands under owner conditions or mark untested.
*Prevents: stale audits or unverified cache claims.*
