---
name: obsidian-brain-schema
description: Vault schema, the folder map, ID format, frontmatter fields, memory_value ranking and key files.
metadata:
  tags: schema,vault,frontmatter,ids
---

# Vault Schema Reference

**Vault root:** `VAULT_PATH` in `LOCAL.md`.

## Folder map
Create a folder the first time a note needs it.

| Folder | Purpose | Types |
|---|---|---|
| `00 System/` | Templates, conventions, notes about the vault itself | resource, map |
| `05 Protocols/` | Rules every agent follows (how to write, what to keep) | protocol |
| `10 Projects/` | Time-bound work with deliverables | project |
| `20 Areas/` | Ongoing areas of responsibility | area |
| `25 Entities/` | People, companies, tools, concepts | entity |
| `30 Research/` | Investigations and findings, with sources | research |
| `40 Resources/` | Reference material, prompts, workflows | resource, prompt, workflow |
| `50 Agents/` | Agent profiles and session logs | agent, session |
| `60 Journal/` | Daily notes and timestamped logs | journal |
| `70 State/` | Compressed snapshots of where things stand. Read first | state |
| `75 Maps/` | Concept and domain maps | map |
| `80 Archive/` | Inactive or finished items | any (archived) |
| `90 Capture/Raw/` | Unreviewed staging: uncertain knowledge waiting for a human | any (staging) |

## ID format
`{TYPE}-{SEQ}` with a four-digit sequence, for example `PRJ-0002`.
Next ID: scan `registry.yaml` for the highest SEQ with that prefix and add 1.

| Prefix | PRJ | RES | PRM | WFL | AGT | SES | ENT | STA | PRO | MAP | JRN | ARE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | project | research | prompt | workflow | agent | session | entity | state | protocol | map | journal | area |

## Required frontmatter
`title, type, status (active/paused/completed/archived/draft), created, updated, id, tags, summary`

## Optional frontmatter
`canonical, authority_level (primary/secondary/tertiary), source_type (human/ai-generated/imported/hybrid),
confidence (high/medium/low), last_agent, related (IDs only, not wikilinks), memory_value, context_ttl`

## memory_value
| Value | Meaning |
|---|---|
| `critical` | Core operating truth; changes how the vault or the work is done |
| `high` | A lasting decision or state change that will clearly be needed again |
| `medium` | Useful reference that may be looked up again |
| `low` | Unlikely to be needed. Do not write it |

## Key files
| File | ID | Role |
|---|---|---|
| `70 State/Current State.md` | STA-0000 | The single authoritative summary of where things stand. Read first |
| `70 State/Known Problems.md` | STA-0001 | Open problems and their status |
| `CHANGELOG.md` | none | Append-only log of every change to the vault (rolling 30-entry window) |
| `registry.yaml` | none | Machine-readable list of every note, one line each (pipe-delimited) |
| `90 Capture/Raw/session-markers.md` | none | One line per session, so LOAD can tell how long it has been |
