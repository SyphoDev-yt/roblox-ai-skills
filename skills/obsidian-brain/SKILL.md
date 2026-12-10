---
name: obsidian-brain
description: Persistent memory for your AI through an Obsidian vault. Gives Claude Code (or any agent that can read and write files) knowledge that survives between sessions, by reading and writing a small, structured vault of notes. Use LOAD at the start of a session, SYNC after a decision, a status change or a new fact worth keeping, and SEARCH when you need something from past sessions. Use whenever the user says "remember this", "what do you know about", "load the brain", "sync", "save this to the vault", or starts a session that depends on earlier work.
metadata:
  tags: memory,obsidian,vault,persistence,knowledge-management,brain
---

# Obsidian Brain

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

**Vault path:** the `VAULT_PATH` in `LOCAL.md`. No vault yet? Copy `starter-vault/` from this folder
to where you want it (a synced folder works well), open it in Obsidian as a vault, and put its path in
`LOCAL.md`. Obsidian is optional: the vault is plain Markdown, so the skill works without it. Obsidian
just makes it nice for you to browse.

## Why this works

An AI session starts empty. This skill gives it a cheap cold start: one short state note, the tail
of a change log, and only the notes the task needs. Everything else stays on disk until asked for.
The rules that keep it useful:
- **Minimal context.** Load the state note and the bundle for the task, nothing else.
- **One canonical note per topic.** Update it; never write a second note about the same thing.
- **Compressed state.** The state note stays under about 300 tokens. Old rows are removed, not piled up.
- **High signal only.** Decisions, status changes, problems, useful resources. Never chit-chat.

## Modes

**LOAD**: `/obsidian-brain load`, or self-invoke at session start when vault context is needed.
Follow: [rules/load.md](rules/load.md)

**SYNC**: `/obsidian-brain sync` (preferred). Self-invoke only for unambiguous committed changes at
high or critical memory_value (confirmed decisions, confirmed project status changes). Never
self-invoke for brainstorming, speculation or exploration.
Follow: [rules/sync.md](rules/sync.md)

**SEARCH**: `/obsidian-brain search <query>`
Follow: [rules/search.md](rules/search.md)

## Supporting refs
- [rules/schema.md](rules/schema.md): folder map, ID format, frontmatter fields, memory_value ranking
- [rules/write-ops.md](rules/write-ops.md): create and update procedures, change log and registry formats, upkeep
- [references/claude-md-snippet.md](references/claude-md-snippet.md): the lines to add to your `CLAUDE.md` so every session loads and syncs automatically

## Agent identity
Write as the `AGENT_NAME` in `LOCAL.md` (default `Claude Code`). Use it as `last_agent` in frontmatter
and in every change log line, so you can tell which tool wrote what if you use several.
