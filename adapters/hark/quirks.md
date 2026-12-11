# Hark quirks

- Always-on core is the project skill (one per project); playbooks are custom skills, description <= 160 chars.
- Hark's approval rules (no send, spend or merge without the owner's yes) sit above this pack.
- Subagents reach the owner only via their lead; browser steps go to the Hark browser agent.
- No pre-tool hooks: run `cli_gate.py pre-pr` before every PR.
