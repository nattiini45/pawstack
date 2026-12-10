# Capy.ai quirks

- Drive root is `~/.capy/drive/{user,org}-*/`; preserve `preferences.yaml` and user text outside pawstack markers.
- Keep scratch in `~/.capy/work/<thread-id>/`, never `/tmp` (wiped on machine sleep).
- Plain assistant text is not delivered to the owner; use `request_decision` or `message_agent`.
- Crew lanes ask only their Captain; Captains batch owner asks.
- Capy PR tools may bypass local git hooks: always run `cli_gate.py pre-pr` before opening or updating a PR.
