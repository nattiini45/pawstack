# Codex quirks

- Install through the Pawstack marketplace. Open a fresh local Codex chat and review the SessionStart hook before trusting it.
- Replace `<Pawstack plugin root>` with the installed root shown by the hook. Python 3.10+ must be on PATH.
- `/careful` and `/freeze` are advisory in Codex. The plugin never changes the sandbox or approval settings. Run the pre-PR gate explicitly before publishing.
