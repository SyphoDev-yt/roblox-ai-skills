# Worked briefs, one per worker

Workers start cold. They cannot see the design spec, the conversation, or each
other. Everything a worker needs has to be in the message that spawns it.

The failure this prevents is specific and expensive here: an underspecified brief
produces a worker that stops and asks, and a stop-and-ask is an intervention on
the run's counter. In the context of the tier fallbacks: an agent asking whether
it may fall back is an intervention caused by your own brief being incomplete.

**The installed workers in `~/.claude/agents/` are the source of truth** for
routes, paths and permissions. If you change a worker, its file wins and this
page should be updated to match.

## The four fields

Every brief carries all four. The stop condition is the one most often left off
and the one that matters most on a clock.

| Field | What it answers | Failure if missing |
|---|---|---|
| OBJECTIVE | The one self-contained outcome | Worker solves a share of a goal it cannot see |
| OUTPUT | Exact paths and manifest shape | Manager re-reads the work in its own context |
| TOOLS | Which skill, which sources, which route first | Worker picks a slower route |
| BOUNDARIES | Out of scope, fallback, uploads, wall-clock stop | Worker overruns, or stops to ask |

## Directory convention

Give every worker a distinct output path. Distinct paths are what make concurrent
writes safe, so this is not cosmetic.

Workers write into the game folder (`<game>`, absolute) at the paths their
definitions default to, and the orchestrator asks for a copy of each manifest
under the run folder so the assembly thread reads one place:

```
<game>/
  design/                         written by the manager, read by every worker
    map.json  meshes.json  ui.json + ui/<Page>.json  vfx.json  sfx.json
  work/map/                       roblox-asset-map    (Map.rbxmx / dressing.json, report.json, contract.json, lighting.lua)
  work/meshes/ assets/meshes/     roblox-asset-mesh   (GLBs, _assets.json ids, install.luau; manifest.json)
  assets/ui/ icons/ ui/icons.json roblox-asset-ui     (<Page>.png/.model.json/.lua, uploaded icon map)
  assets/animations/ work/anim/   roblox-asset-anim   (specs, renders, build.lua, upload/dump.luau; manifest.json)
  kits/ assets/vfx/               roblox-asset-vfx    (<e>.luau + <e>.assets.json; manifest.json)
  work/sfx/                       roblox-asset-sfx    (candidates.json, probe.lua, report.lua, cleanup.lua, handoff.json)
build/<run-name>/
  research/<genre>/               roblox-market-scout, one folder per genre (findings + scans)
  manifests/<stage>.json          one per worker, read by the assembly thread
```

## Uploads: network yes, Studio never

Every worker has `disallowedTools: mcp__Roblox_Studio`. Uploading over Roblox Open
Cloud is a network call, not a DataModel write, so some workers do it. Each brief
says whether that worker may:

| Worker | Uploads |
|---|---|
| map | no: it lists the assets that need ids, and the assembly thread uploads them |
| mesh | yes: Model (GLB) + Image (colour map) via `batch.py publish` |
| ui | yes: icons as Image via `upload_icons.py` (content-hash keyed; Roblox cannot delete, so no needless uploads) |
| anim | yes, once the assembly thread has produced `dump.json` |
| vfx | no: textures and meshes are uploaded by the assembly thread |
| sfx | no: sound is chosen by Creator Store asset id, nothing is uploaded or written as audio |
| scout | no |

Every Studio step (running `.lua`/`.luau` files, `search_asset`, `generate_mesh`,
`insert_asset`, probes, installs, saving) comes back to the assembly thread as a
list. A worker cannot take a Studio-side fallback, so a brief must never offer one.

---

## roblox-asset-map

```
OBJECTIVE
Build the full map for <game> from <game>/design/map.json, reusing the game's own
models first, on the blockout the loop was played on.

OUTPUT
Artifacts under <game>/work/map/ (never <game>/src/): the blockout reference +
manifest, Map.rbxmx (arena) or terrain/ (terrain), plan.png,
lighting.lua, report.json, contract.json.
A copy of your report as JSON at build/run-3/manifests/map.json: every artifact
path, each prover check by name with its verdict, the contract result, part and
mesh counts, reused models vs newly generated, reference images looked at, and the
Studio steps the parent must run.

TOOLS
The roblox-map skill, by the route for the map's layout. Reuse what the game
already has; generate only a real gap, from a downloaded reference.

BOUNDARIES
No Studio and no uploads: list the assets that still need ids, with their files.
Done = report.json PASS and check_contract.py green; UNVERIFIABLE is not a pass.
Never loosen a layout or re-run the prover until it passes. Hard stop at 50
minutes: report what is finished and what is not.
```

## roblox-asset-mesh

```
OBJECTIVE
Produce the game's meshes from <game>/design/meshes.json: sheep, wolf, fence post,
gate, hay bale, lantern.

OUTPUT
Work in <game>/work/meshes/. Manifest at <game>/assets/meshes/manifest.json and a
copy at build/run-3/manifests/meshes.json, one entry per asset:
{"name","path","tris","bounds_studs","route","tier","modelId","textureImageId",
 "meshId","verified","notes"}  (reused entries: "id" instead of "path")
tris and bounds come from report.json / the BUILT line / the Kiln converter / the
existing model's data, never typed. meshId stays null until the parent runs install.luau.
Also: <game>/work/meshes/install.luau for the assembly thread.

TOOLS
The roblox-3d-model skill. Route every asset by shape class FIRST:
a model the game already has -> everything else built in headless Blender (the
creature route for creatures, bpy component builds for hard surface, bpy foliage
for plants) -> the Hugging Face Space (1-2 meshes a day) or Kiln only if the
manifest asks -> short on time: primitive_fallback T0+.
No Kaggle: never kaggle_*.py.

BOUNDARIES
Meshes, colour maps and ids only; no placement, no Studio. Uploading Model + Image
ids with batch.py publish is allowed (ROBLOX_API_KEY plus user or group id; for a
group game the group id with user id unset). Dropping a route down the chain is
pre-authorised: do not ask, log it in notes. Character hair is not yours: report
it back to the parent. Tier 1 (Studio generate_mesh)
is the assembly thread's call, not the worker's: list any asset that needs it.
Hard stop at 50 minutes. Report measurements (colours found, orientation profile,
spans, gates run), not adjectives.
```

## roblox-asset-ui

```
OBJECTIVE
Build the three screens in <game>/design/ui.json: the run HUD, the flock counter,
and the end-of-run summary panel.

OUTPUT
Specs at <game>/design/ui/<Page>.json (from a spec generator), built pages at
<game>/assets/ui/<Page>.png / .model.json / .lua, icons in <game>/icons/, the
uploaded id map at <game>/ui/icons.json, the bank at
<game>/src/shared/Config/UiIcons.luau.
Manifest at build/run-3/manifests/ui.json (shape in the worker definition: pages
with verify_ui fail/warn, rojo_build, unbound_labels; icons with map, bank, count,
uploaded, wiring_exit; verify_labels, verify_shown, looked_at, not_done).

TOOLS
The roblox-ui skill. Icons first: pack icons where they cover the subject, drawn
glyphs for symbols, Cloudflare generation only for what is left. Build every page
with --png --model --luau --icon-map (without them ui_build.py writes nothing and
exits 0). Kaggle is off.

BOUNDARIES
No Studio, no gameplay code. Uploading icons as Image with upload_icons.py is
allowed; it skips unchanged icons, and every upload is permanent. Gates:
verify_ui.py zero failures, rojo build passes per page, verify_icon_wiring.py
exit 0. If the client is not wired yet, report the <unbound> labels as the wiring
contract rather than writing code. Hard stop at 25 minutes.
```

## roblox-asset-anim

```
OBJECTIVE
Author three R15 animations from <game>/design (section "Animation"): sheep idle,
sheep walk, wolf lunge.

OUTPUT
Specs at <game>/assets/animations/specs/<Clip>.json, renders and contact sheets
at <game>/assets/animations/renders/<Clip>/, the Studio builder at
<game>/work/anim/build.lua, upload work in <game>/work/anim/upload/ (dump.luau,
then animation_ids.json and apply_ids.luau once uploaded).
Manifest at <game>/assets/animations/manifest.json and a copy at
build/run-3/manifests/anim.json: {"clips": [{"name","duration","asset_id","spec",
"sheet","gif","intent","priority","pose_only","axis_check","verdict"}],
"build_lua","dump_luau","upload": {"state","ids","apply_ids"},"fallback_needed"}

TOOLS
The roblox-animation skill. FK, not IK; R15; an _intent sentence first and a
stated priority per clip (idle/carry loops: Core, pose_only, or Movement-priority
walk/run). rbx_axis_check.py must PASS at the default tolerance.

BOUNDARIES
No Studio. Uploading is allowed over Open Cloud: emit dump.luau with
upload_animation.py --emit-dump; once the assembly thread has run build.lua and
dump.luau and saved dump.json, upload with upload_animation.py --upload (user
game) or anim_group_upload.py (group <groupId>, key in ROBLOX_GROUP_ASSETS_KEY).
If dump.json does not exist yet, stop at the dump and set upload.state to
"awaiting dump.json". The Creator Store fallback (search_asset) is a Studio tool:
list a clip that will not converge in fallback_needed and the assembly thread
takes the pre-authorised fallback. Hard stop at 60 minutes. If a clip looks
wrong on its sheet, report it as wrong rather than passing it on.
```

## roblox-asset-vfx

```
OBJECTIVE
Author the effects listed in <game>/design/vfx.json (sheep dust puff, wolf lunge
slash, lantern glow loop) by roblox-vfx's authoring route, with one consistent
look for the whole game. Ready before you start: <game>/work/refs.json with its
stills, and the storyboard the user approved, <game>/design/storyboard.md.

OUTPUT
Per effect: a builder sim/effects/build_<e>.py (in the roblox-vfx skill), its
definition sim/effects/<e>.json, and the kit <game>/kits/<e>.luau plus
<game>/kits/<e>.assets.json (the sim: ids still to upload).
Manifest at <game>/assets/vfx/manifest.json and a copy at
build/run-3/manifests/vfx.json: {"effects": [{"name","kit","assets","mode",
"builder","critic","build_check","uploads_needed","called_by","sheet_looked_at"}]}

TOOLS
The roblox-vfx authoring route: own maths-made textures and Blender meshes, a
parametric builder ending in fxpolish.polish, critic_gate.py to 0 FAIL, then
node sim/studio_kit.js. Then the set gates: sa_parent_check.py, phys_audit.js
(effects with hit events), Lune build_check and compile_check.
A harvested recipe library is a study set only: never ship or sample its
textures, and do not use the old find_vfx/emit_luau retrieval route
unless this brief says "placeholder".

BOUNDARIES
No Studio and no uploads: the assembly thread uploads textures (Image) and meshes
(Model), reads MeshIds, runs buildTemplate and verifies in Play. Name the game
event that should call spawn/play for each effect. Never claim an effect was
verified visually (the sim sheet needs a browser). Hard stop at 40 minutes.
```

## roblox-asset-sfx

```
OBJECTIVE
Prepare Creator Store sound candidates, by asset id, for every role in
<game>/design/sfx.json (eight roles: bleat, wolf howl, gate creak, ...).

OUTPUT
In <game>/work/sfx/: candidates.json (find_sfx.py spec, --per-role 5), probe.lua,
report.lua, cleanup.lua (emit_probe.py), and handoff.json, with a copy at
build/run-3/manifests/sfx.json:
{"stage","spec","candidates","studio_steps": [probe.lua, report.lua -> report.txt,
 pick.py -> assets/sfx/manifest.json, cleanup.lua before saving, emit_bank.py],
 "roles": [{"name","candidates","band","kind"}], "thin_roles": []}

TOOLS
The roblox-sfx skill: find_sfx.py spec, then emit_probe.py. One reworded
find_sfx.py search for a thin role.

BOUNDARIES
Ids only: no audio files, no downloading, no generating, no uploading. No Studio:
probe, report, pick.py and emit_bank.py are the assembly thread's, because only
Studio measures IsLoaded and TimeLength. Never pick or drop on listed_duration.
If the spec is missing or a role has no min_len/max_len band, stop and report it;
do not invent bands. Hard stop at 45 minutes. The stage is done only when the
assembly thread's pick.py fills every role.
```

## roblox-market-scout (one per genre, spawned in parallel)

`create-roblox-game` now runs market research on its main thread. Use scouts only
when a brief explicitly wants independent candidates researched in parallel.

```
OBJECTIVE
Research exactly one genre: <genre>. Assess whether a solo build could produce
something competitive in it right now.

OUTPUT
build/run-3/research/<genre>/findings.md, using the headings in your agent
definition, plus the scan, lifecycle, audit, scorecard and success files beside
it. Every URL you actually opened, listed.

TOOLS
roblox-market-research (market_scan.py, 6+ queries, --pages 3, --top 400, loose
--match; lifecycle.py), then game-feasibility (score.py, success_profile.py).
Live Roblox API numbers pulled in this run; secondary commentary only where no
live data exists.

BOUNDARIES
This genre only, never swapped for an adjacent one. Do not recommend a winner
across genres; the manager does that comparison. Run your scans one at a time
(other scouts share the rate limit). A scan whose .md starts with WARNING is not
usable. Bash is for the market scripts only. Hard stop at 45 minutes.
```

---

## Merging the reports

The manager reads manifests, not conversations. Two habits keep that honest:

**Check the artifact, not the claim.** A worker reporting that a mesh is 1,420
tris is a claim. The manifest plus the file is the fact. Spot-check the ones that
matter before assembly, because a wrong bound or a missing UV surfaces at assembly
time with no budget left to fix it.

**When two workers disagree, open the files.** Averaging two reports produces an
answer neither worker would defend.

**Run every Studio step the workers handed back.** Each manifest lists them
(install.luau, build.lua, dump.luau, apply_ids.luau, the sfx probe, the map's
terrain and label steps, VFX uploads and buildTemplate). A worker that finished
has not installed anything.
