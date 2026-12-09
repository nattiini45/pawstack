# Contributing

1. **One branch and one PR per change.** No direct pushes to `main`.
2. **Every rule change names two things** in the PR body and in the text itself:
   - the failure it prevents (a plain description of what actually went wrong, no ticket codes or names), and
   - what enforces it (a row in `rules-table.md`: setting, check, test, automation, skill, or prose).
3. **Prose is the weakest enforcer.** A rule broken twice with only prose behind it moves up a level (architecture → type/check → test → prose) in the same change.
4. **Less prose wins.** Prefer deleting or shortening a rule over adding one. A PR that adds words should say why no shorter text works.
5. **Privacy.** No personal names, local paths, device names, internal IPs or internal ticket/thread codes. Write "the owner" or "PawCommit Studio". Quotes of the owner stay, attributed to "the owner".
6. **pstack-derived files** keep their header pointer to `THIRD_PARTY.md`.
7. Add a line to `CHANGELOG.md` under "Unreleased".
