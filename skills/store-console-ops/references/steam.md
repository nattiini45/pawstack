<!-- pawstack's own wording. Facts and method from steamworks-mcp and godot-asset-ledger (MIT); see NOTICE.md in this skill's folder. -->
# Steam release prep

Prepare everything; the owner publishes. An agent never sets the default branch live, saves store tags, edits packages or types a Steam login.

## Builder account and login
- Uploads run as a separate Steam account with only Edit App Metadata and Publish App Changes to Steam, never the owner's admin account.
- The owner logs steamcmd in once, by hand, typing the password and Steam Guard code themselves (`browser-handoff`). Later runs reuse that session: `steamcmd +login <builder-account> +run_app_build <app-script> +quit`. No password in scripts, env dumps, chat or logs.
- The session lives in steamcmd's `config/config.vdf` and `ssfn*` files. Never commit them. CI restores `config.vdf` from an encrypted secret or runs where steamcmd is already logged in. If steamcmd asks for a login again, stop and hand it to the owner.

## Upload
1. One app build script (`app_build_<appid>.vdf`) plus one depot script per depot, each mapping one OS's build folder. No `steam_appid.txt` in a shipped folder.
2. Dry run first: `"Preview" "1"` in the app build script reports what would upload and uploads nothing. Read it, then drop the line.
3. CI uploads only to a beta branch, password-protected while testing; `setlive` in a script may name that beta branch and nothing else.
4. The default branch (what every player gets) is set live by hand in Steamworks (SteamPipe, Builds), by the owner, after their go. Read the branch list back.

## Live without a Publish click
- Store tags are live the moment they are saved: a public edit that needs the owner's go.
- Packages change what customers own at once: agents never edit them.
- Everything else waits for the owner's Publish click. Claim a Steamworks change only after reading it back.

## AI disclosure from asset provenance
Steam's content survey asks whether shipped content (art, text, audio, code) was pre-generated with AI, whether the game makes live-generated content while running, and if so the guardrails against illegal output. Answer from records, never from memory.
1. Record each asset as it lands: path or glob, kind, origin (ai-generated, ai-assisted, self-made, third-party), tool and model for AI origins, licence, credit, human edits. Commit it with the asset.
2. Gate in CI: every shipped asset has a record, AI records name tool and model, every record has a licence. Store page and trailer art need records too.
3. Draft: pre-generated AI content grouped by kind and tool, then live generation and its guardrails. Check the current Steamworks survey wording first. The answers are policy calls: the owner confirms them (SKILL.md step 2) and fills in the survey.
4. Optional tool, owner's call to install: godot-asset-ledger at commit ab76df5002147016907fc2334602772c37148545, a stdlib Python CLI (`scan` exits 1 on gaps, `report` writes a draft) that never connects to Steamworks. Read its source before the first run.
