---
name: obsidian-brain-load
description: LOAD protocol, the cold-start sequence for reading vault context at session start.
metadata:
  tags: load,cold-start,initialization,context
---

# LOAD Protocol

## Steps (in order)
1. Read `70 State/Current State.md`. If its `updated` date is more than a day old, tell the user:
   "Current State is stale, consider running /obsidian-brain sync".
2. Read the last 10 lines of `CHANGELOG.md`.
3. Read the last 5 lines of `90 Capture/Raw/session-markers.md` (how recent the last session was).
4. Load the task bundle (table below) and nothing else.
5. Form an internal picture: current focus, active projects, open loops, recent changes. Do NOT
   print a briefing unless asked.
6. Identity: use the `AGENT_NAME` from `LOCAL.md` as `last_agent` in every write.

If a file in steps 1-3 is missing, the vault is new: carry on, and SYNC will create it.

## Bundle table
| Task | Load additionally |
|---|---|
| General conversation | Nothing |
| A specific project | `registry.yaml` (filter type=project, the relevant id) + the project note |
| Debugging | `70 State/Known Problems.md` |
| Vault maintenance | `registry.yaml` (full) + CHANGELOG tail 20 |
| Entity lookup | `registry.yaml` (filter type=entity or summary keyword) + the entity note |
| Research before a task | `registry.yaml` (filter type=research or resource, summary keyword) + top 1-2 notes by memory_value |

## TTL rules
Skip a note if (today minus `updated`) is more than its `context_ttl`. Values: 1d, 7d, 30d, 90d.
No TTL means always load. Protocol notes have no TTL and are always authoritative.
