# Capy.ai quirks

- Drive root `~/.capy/drive/{user,org}-*/`: keep `preferences.yaml`, text outside markers.
- No scratch in `/tmp`.
- Plain text never reaches the owner: use `request_decision`/`message_agent`.
- Crew asks go to its Captain; Captains batch owner asks.
- PR tools skip git hooks: run `cli_gate.py pre-pr` first.
- No `PAWSTACK_COMMIT_IDENTITY`/`.pawstack/identity`: use Capy's `git config` identity, don't ask; never commit one.
