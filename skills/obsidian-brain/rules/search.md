---
name: obsidian-brain-search
description: SEARCH protocol, on-demand vault lookup through the registry.
metadata:
  tags: search,lookup,retrieval,query
---

# SEARCH Protocol

Registry format: `id|type|status|path|memory_value|context_ttl|summary`
Parse: split each line on `|`. Skip lines starting with `#`. Fields: [0]=id [1]=type [2]=status
[3]=path [4]=memory_value [5]=context_ttl [6]=summary.

## Steps
1. Read `registry.yaml` and filter by the most specific field first: id, then type, then status, then a
   summary keyword.
2. Rank matches by memory_value (critical > high > medium), then by recency.
3. Load the top 1-3 results. Follow `related:` IDs one level only if the question clearly needs it.
4. Answer with the key facts that matter for the question. Do not dump whole notes.

## Query routing
| The user says | Strategy |
|---|---|
| "What do you know about X?" | type=entity, summary keyword |
| "Status of [project]?" | type=project, summary keyword |
| "What decisions have been made?" | the decisions table in `Current State.md` |
| "Open problems?" | `70 State/Known Problems.md` |
| "Resources for X?" | type=resource or type=prompt, summary keyword |
| "What changed recently?" | CHANGELOG.md, last 20 lines |
| "Everything about X?" | a full summary keyword scan |
| "What is waiting for review?" | list `90 Capture/Raw/` |

## Output format
```
Found: [title] ([ID]): [one sentence on why it is relevant]
[Key facts relevant to the question]
```
Not found: `No vault entry for "[query]". Options: create a note, or it is not in the vault yet.`

## Faster search on a big vault
The registry stays small, so reading it is cheap. If you still need full-text search, grep the vault
folder for the keyword and read only the files that match.
