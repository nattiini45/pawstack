<!-- Adapted in part from gstack (MIT). Licence notice: THIRD_PARTY.md at the repo root. -->
# Safety guard

## /careful

- Before executing commands, check for recursive deletion of roots, force-pushes to shared branches, destructive Git resets and cleans, raw process-tree kills, and database drops (E12).
- Verify rebuildable scratch and build output by exact path. For bulk deletes or user data, fill in the plugin's `templates/deletion-manifest.md` and read back the approved paths before acting (E9).

## /freeze and /unfreeze

- Confirm the folder if the owner has not named one. Resolve the boundary and every intended write path, including symlinks. Check edits and shell writes against that boundary until the owner asks to clear it.
- Report the effective directory and any blocked actions. This boundary is advisory and lasts for the current session.
