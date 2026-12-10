---
name: obsidian-brain-write-ops
description: Write procedures, create, update, change log format, registry format, upkeep and conflict resolution.
metadata:
  tags: write,create,update,changelog,registry
---

# Write Operations Reference

## Creating a new note
1. Pick the folder from the folder map in `schema.md`.
2. Next ID: scan `registry.yaml` for the highest SEQ with that prefix and add 1.
3. Set `created` and `updated` to today, `last_agent` to your AGENT_NAME, and `memory_value`.
4. Write the note with the required frontmatter and a body.
5. Add it to `registry.yaml` (format below).
6. Append a line to `CHANGELOG.md` (format below).
7. Do not maintain index notes by hand. Obsidian's file explorer and search already do that for you.

## Updating an existing note
1. Read the note first.
2. Make targeted changes only. Do not rewrite unrelated sections.
3. Update `updated`, `last_agent`, and `memory_value` if its importance changed.
4. Update its line in `registry.yaml` (date, and summary if it changed).
5. Append to `CHANGELOG.md`.

## Current State (STA-0000) special case
Update it when the focus changes, a project's status changes, a problem opens or closes, or a significant
decision is made. **Hard limit: about 300 tokens.** Remove outdated rows instead of adding more.
- Decisions table: at most 10 entries. Remove the oldest when adding one.
- Active work: only active and recently finished items.
- Open loops: remove closed items straight away.

## CHANGELOG format
`ISO-8601 | AGENT_NAME | ACTION | target | one-line description`
Actions: `CREATED` `UPDATED` `ARCHIVED` `RESTRUCTURED` `DELETED` `CONFLICT`
Always append. Never edit existing lines.

**Rolling window:** after an append, if `CHANGELOG.md` has more than 50 entries, move all but the 30 most
recent to `80 Archive/CHANGELOG-Archive.md` (append, keep the order). The live log stays at 30 or fewer.

## registry.yaml format (pipe-delimited)
One line per note: `id|type|status|path|memory_value|context_ttl|summary`
- `context_ttl` is optional. Leave it blank if there is none: `id|type|status|path|memory_value||summary`
- To add: append a new line at the bottom, above the `# --- ARCHIVED ---` block if there is one.
- To update: find the line by id and change status, summary or memory_value in place.
- Never delete lines. Set `status=archived` instead.

**Parse:** split each line on `|`. Skip lines starting with `#`. Fields: [0]=id [1]=type [2]=status
[3]=path [4]=memory_value [5]=context_ttl [6]=summary.

## Staging uncertain knowledge
Write it to `90 Capture/Raw/` with `status: draft` and `review_needed: true`. Do NOT add it to the
registry or the change log. The user promotes it later.

## Conflict resolution
Trust order: `canonical: true`, then `source_type: human`, then higher `confidence`.
Flag it: add `%% CONFLICT: contradicts [ID]. Needs human review. %%` in the note body.
Log it: append a `CONFLICT` line to the change log.

## Upkeep
- **session-markers.md:** when it passes 200 lines, move all but the last 50 to
  `80 Archive/session-markers-YYYY-QN.md`. LOAD only reads the tail, so nothing else changes.
- **registry.yaml:** when it passes 80 active lines, move every `status=archived` line into a
  `# --- ARCHIVED ---` comment block at the bottom. They stay for ID history but are not parsed as active.
- **Every few months:** re-read these rule files and the state note, and cut anything that has bloated.
