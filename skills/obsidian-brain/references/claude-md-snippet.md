# Make every session use the brain automatically

Skills only run when something triggers them. To have every Claude Code session load the vault at the
start and save to it when something important happens, add this to your global `CLAUDE.md`
(`~/.claude/CLAUDE.md` on your machine; create it if it does not exist). Replace `<your vault path>`.

```markdown
## Brain: persistent memory

Vault: `<your vault path>`

At the start of every session, before answering the first message, run the obsidian-brain LOAD
protocol:
1. Read `70 State/Current State.md`.
2. Read the last 10 lines of `CHANGELOG.md`.
3. Use this context in every answer. Do not print the briefing unless asked.

After any reply where one of these happened, run the obsidian-brain SYNC protocol:
- a decision was made or committed to
- a project's status changed
- a new person, tool, company or concept came up
- a problem was found or fixed
- a useful resource was found
- an open loop was created or closed

Sync conservatively: only keep knowledge a future session will need. When unsure, stage it in
`90 Capture/Raw/` instead of the main vault.
```

## Tips
- Keep `Current State.md` short. It is read every session, so every line in it costs you on every
  session.
- If you use more than one AI tool, give each its own `AGENT_NAME` so the change log shows who wrote what.
- Put the vault in a synced folder if you work on more than one computer.
- Before each task, the agent can search the registry for `research` and `resource` notes on that topic
  and apply what you learned last time. Add a line to your `CLAUDE.md` asking for that if you want it.
