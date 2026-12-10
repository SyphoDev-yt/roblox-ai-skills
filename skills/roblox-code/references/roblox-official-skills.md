# Roblox's own skills (the `rbx-*` library in the Studio MCP)

The built-in Studio MCP serves Roblox-written skills. They are current guides to one
area each, and Roblox updates them, so they know APIs that training data and these
skills do not. Our skills own the WORKFLOW (gates, contracts, play matrix); the
`rbx-*` skills own the current ENGINE FACTS and the in-Studio measuring procedures
our headless gates cannot do.

## How to load one

1. `list_roblox_studios` -> take the `studio_id` of the Studio holding the place.
2. `list_roblox_skills {studio_id}` -> the live list (it can change; trust it over this file).
3. `get_roblox_skill {skill_name, studio_id}` -> read it BEFORE acting, then follow it.

Needs Studio open. With Studio closed, `rbx-docs-search`'s method still works:
`create.roblox.com/docs/...` URLs return Markdown with `.md` appended, and
`create.roblox.com/docs/reference/engine/llms.txt` indexes the Engine API.

**Never duplicate or edit a Roblox skill.** Duplicating turns the original off and
the copy stops getting Roblox's updates. Our own rules go in OUR skills, or in a new
creator skill made with `create_skill` under a different name.

## When to load which (as of 2026-12-02, 15 skills)

| Moment | Load | Owned by (our skill / stage) |
|---|---|---|
| Any Roblox API you are not certain is current | `rbx-docs-search` | everywhere; cheaper than a wrong guess |
| A bug print-debugging has not found in 2 tries | `rbx-debug` (breakpoints, thread inspection) | roblox-code; create-roblox-game stage 11 |
| A ModuleScript that touches Instances needs a test | `rbx-unit-test` | roblox-code. Pure Core logic STAYS on `lune run test`; this is for the edges Lune cannot load |
| Lag, frame spikes, memory growth | `rbx-perf-profiling`, then `rbx-scene-analysis` | roblox-code (performance.md); create-roblox-game play matrix |
| Before publish, and any game with big maps | `rbx-convert-to-streaming` (also fixes streaming bugs) | roblox-map, roblox-code; read the streaming traps in `performance.md` too |
| Before publish: phone / tablet / console layouts | `rbx-device-simulator-lua` | roblox-ui; play matrix row "UI on devices". The emulator is not phone PERFORMANCE |
| Before publish: lag, rubber-banding, desync | `rbx-network-simulator` (3G/4G, packet loss) | play matrix row "network" |
| ANY game with developer products, before it ships | `rbx-process-receipt-misuse` (audit) | roblox-liveops stage 4; play matrix row "receipts" |
| Wiring or auditing funnels, economy, custom events | `rbx-instrument-analytics` | roblox-liveops stage 1 (cross-check our wiring gate against it) |
| Live values, feature flags, A/B tests without a republish | `rbx-configs-experimentation` (ConfigService) | roblox-liveops stage 6 tune loop |
| Creating/editing dev products, game passes, place settings over the MCP | `rbx-open-cloud-usage` (`open_cloud_invoke`) | roblox-liveops, publish stage. OUTWARD ACTION: confirm with the user first |
| A 403 / "not granted" / HTTP allowlist / data store access error | `rbx-permissions` | wherever it happens |
| Importing an FBX/glTF from Blender through Open Cloud | `rbx-import-asset` | the ASSEMBLY thread (create-roblox-game), after a roblox-3d-model (or any other Blender) export. The roblox-asset-* worker agents cannot use Studio tools, so never route it to them. Uploads are permanent and moderated: confirm first |
| A big map, before publish (streaming, memory, draw cost) | `rbx-convert-to-streaming`, `rbx-scene-analysis`, `rbx-perf-profiling` | roblox-map (after the P21 budget passes headless) |
| A VFX kit installed in a real place | `rbx-perf-profiling`, `rbx-scene-analysis` | roblox-vfx (cost only, never the look) |
| A UI page installed in Studio | `rbx-device-simulator-lua` (phone portrait + landscape, tablet, console) | roblox-ui (after `verify_ui.py`) |
| Writing a new creator skill | `rbx-create-skill` | skill work only |

## Where these do NOT replace ours

- `check.py`'s seven gates stay the first proof. The rbx skills come after, in Studio.
- `rbx-unit-test` does not replace Core + Lune specs (rule 2 of roblox-code).
- `rbx-instrument-analytics` does not replace roblox-liveops' wiring gate; it is a
  second opinion on event shapes and current limits.
- A green rbx check is still not a played game: edit-mode green is not play.
