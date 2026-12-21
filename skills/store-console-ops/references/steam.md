<!-- pawstack's own wording; facts from steamworks-mcp and godot-asset-ledger (MIT). See NOTICE.md in this skill's folder. -->
# Steam release prep

Prepare everything; the owner publishes. An agent never sets the default branch live, saves store tags, edits packages or types a Steam login.

## Builder account and login
- Uploads run as a separate Steam account with only Edit App Metadata and Publish App Changes to Steam, never the owner's admin account.
- The owner logs steamcmd in once, by hand, typing the password and Steam Guard code (`browser-handoff`). Later runs reuse that session: `steamcmd +login <builder-account> +run_app_build <app-script> +quit`. No password in scripts, env, chat or logs.
- The session lives in steamcmd's `config/config.vdf` and `ssfn*` files: never commit them. CI restores `config.vdf` from an encrypted secret or runs where steamcmd is already logged in. A repeated login prompt goes to the owner.

## Upload
1. One app build script (`app_build_<appid>.vdf`) plus one depot script per depot, each mapping one OS's build folder; no `steam_appid.txt` in a shipped folder.
2. Dry run first: `"Preview" "1"` in the app build script reports what would upload and uploads nothing. Read it, then drop the line.
3. CI uploads only to a beta branch, password-protected while testing; `setlive` in a script may name that beta branch and nothing else, and only after the owner's go (see below).
4. The default branch (what every player gets) is set live by hand in Steamworks (SteamPipe, Builds), by the owner, after their go; read the branch list back.

## Live without a Publish click
- Store tags go live the moment they are saved: a public edit that needs the owner's go.
- Packages change what customers own at once: never edit them.
- A beta `setlive` deploys at once, without a Publish click: password protection limits its audience but stages nothing. Get the go first and read the branch's build id back.
- Everything else waits for the owner's Publish click; claim a change only after reading it back.

## AI disclosure from asset provenance
Steam's survey asks whether shipped content was pre-generated with AI and whether the game makes live-generated content while running, with its guardrails. Answer from records, never from memory.
1. Record each asset as it lands: path, kind, origin (ai-generated, ai-assisted, self-made, third-party), tool and model when AI, licence, credit, human edits. Commit it with the asset.
2. Gate in CI: every shipped asset has a record, AI records name tool and model, every record a licence. Store page and trailer art need records too.
3. Draft: pre-generated AI content grouped by kind and tool, then live generation and its guardrails. Check the current survey wording. The answers are policy calls: the owner confirms them (SKILL.md step 2) and fills in the survey.
4. Optional tool, owner's call to install: godot-asset-ledger at commit ab76df5002147016907fc2334602772c37148545, a stdlib Python CLI (`scan` exits 1 on gaps, `report` writes a draft) that never connects to Steamworks.