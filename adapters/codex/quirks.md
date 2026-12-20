# Codex quirks

- Install via the Pawstack marketplace; in a fresh local chat, review the SessionStart hook before trusting it.
- Replace `<Pawstack plugin root>` with the root the hook shows. Needs Python 3.10+ on PATH.
- `/careful` and `/freeze` are advisory in Codex. The plugin never changes sandbox or approval settings. Run the pre-PR gate before publishing.
