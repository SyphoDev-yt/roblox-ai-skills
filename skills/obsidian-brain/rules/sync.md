---
name: obsidian-brain-sync
description: SYNC protocol, conservative knowledge extraction with confidence gates and memory_value ranking before any vault write.
metadata:
  tags: sync,extraction,write,memory,knowledge
---

# SYNC Protocol

## Session cache check (first, before reading anything)
If `sync.md`, `schema.md`, `write-ops.md` and `registry.yaml` are already in your context from this
session, do not read them again. The one exception: re-read `registry.yaml` if a note was created since
you last read it.

## Gates (all must pass before writing anything)
**Gate 1. Write only if:** there is new lasting knowledge that will be needed again, OR the state of the
work changed (project status, focus, problems, decisions), OR a resource or entity was introduced that a
future session will need.
**Gate 2. Do NOT sync:** casual brainstorming, dead ends, temporary debugging steps (unless the fix is
reusable and named), emotional conversations, low-confidence guesses, thinking out loud, clarifying
back-and-forth that led to no commitment.
**Gate 3. Unsure?** Stage it in `90 Capture/Raw/` with `status: draft` and `review_needed: true`. Do NOT
add it to the registry or the change log. A human promotes it later.

## Signal categories (scan for these)
Decision | Project status change | New entity | Problem opened | Problem resolved | Resource found |
Open loop created | Open loop closed | Setup or infrastructure change

## memory_value ranking
| Value | Write? |
|---|---|
| `critical` | Always |
| `high` | Always |
| `medium` | Yes, compressed |
| `low` | Discard. Do not stage |

## Write order
1. `70 State/Current State.md`, if focus, status, problems or decisions changed
2. Updates to existing canonical notes for the entities, projects and resources touched
3. New notes, only when no canonical note exists
4. `registry.yaml`, after every note created or changed
5. `CHANGELOG.md`, after every vault change
6. Append one line to `90 Capture/Raw/session-markers.md`: `ISO-8601 | AGENT_NAME | one-line session topic`

Before writing any note, check `registry.yaml` for an existing canonical note on the same topic. If there
is one, UPDATE it; never create a duplicate. Exact procedures: `write-ops.md`.

## Compression rules
- At most one sentence per list or table item. At most 5 bullets; group them if there are more.
- No raw quotes from the conversation. No "Claude said..." framing.
- Write facts: `Decision: use TypeScript`, not `The user decided they wanted TypeScript`.
- Summaries must make sense without the conversation.

## Confirm output
```
Vault synced:
- Updated: [IDs and titles]
- Created: [IDs and titles]
- Staged: [count] items in 90 Capture/Raw/
- Skipped: [reason, if it matters]
```
Nothing written: `Vault sync: nothing written. No lasting knowledge in this conversation.`
