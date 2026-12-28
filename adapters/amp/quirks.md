# Amp bindings

- Skills load as `pawstack:<name>`; run helpers from the skill's folder.
- Not guarded: server-side tools (`Task`, `code_exec`, `create_thread`, MCP servers from Amp settings). Apply the model, fan-out, spend and DB rules yourself.
- Subagents never see these rules: put `{{PATH:worker}}`, resolved, in each brief.
- Run `cli_gate.py freeze` from the workspace root.
