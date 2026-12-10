# The pipeline, stage by stage

Each stage: what it reads, what it runs, what proves it is done, and the trap
that stage is known for. Commands are relative to each skill's own directory
(`~/.claude/skills/<name>`) unless a path is given, but every INPUT and OUTPUT
path is the game's (`<game>/design/...`, `<game>/work/...`, `<game>/assets/...`).
Written relative, an output lands inside the skill folder and the stage gate
never sees it.

Checked against each skill's current SKILL.md and `--help` on 2026-11-09.

---

## 0. Preflight

```bash
python ~/.claude/skills/create-roblox-game/scripts/preflight.py
```

**Done when** every REQUIRED row is green. Degraded rows close one stage each and
the report names which.

**Trap:** the three things no script can check are printed at the bottom - one
MCP server only, the built-in server's toggle still on, and a universe created by
hand if this run publishes. Two connected MCP servers is a known deadlock; two Rojo
connections duplicates every new file and kills every Knit controller.

---

## 1. Research

Use `roblox-market-research`, then `game-feasibility`, on this thread. Scans run
ONE AT A TIME (Roblox rate-limits), so never run two scans in parallel. The
`roblox-market-scout` worker (sonnet, with Bash) can run this whole route if the
research is handed off, but only one scout at a time.

```bash
MR=~/.claude/skills/roblox-market-research/scripts
PYTHONUTF8=1 python $MR/market_scan.py --query "<q1>" ... --query "<q6+>" [--match <loose>] [--leader <universe>] \
    --pages 3 --top 400 --out <game>/design/research/market_<group>
PYTHONUTF8=1 python $MR/lifecycle.py <game>/design/research/market_<group>.json --about "<idea regex>" \
    --out <game>/design/research/lifecycle_<group>.md
# then WebFetch rotrends.com/game/<leader universe> for the leader's 7-day trend
python ~/.claude/skills/game-feasibility/scripts/score.py <game>/design/audit.json --out <game>/design/scorecard.md
```

**Done when** there is a findings file naming the genre, saying why, and citing
sources that were actually opened (count origins, not repetitions), plus the
scan JSON, a `lifecycle_*.md` that states the stage and how many rows were read,
and the feasibility scorecard in `design/`. The plan answers every scorecard
dimension under 5.

**Trap:** read EVERY matching row of the deep scan, not the top 14 (roblox-market-research
step 3b). Only an INFANCY or early-GROWTH niche is pitched; MATURITY and DECLINE are
dropped. A named genre is still the brief and is never swapped: if the
genre itself is mature, say so under "Decisions and why", and apply the
emerging rule to the twist, theme and sub-niche chosen inside it. A deep scan
needs a loose `--match` (or none), because `market_scan.py` drops non-matching
names before `lifecycle.py` sees them. `create-roblox-game/scripts/market_stats.py`
is superseded by `market_scan.py`. Keep the market read in your project notes, not
only in the run.

---

## 2. Design

This skill owns it. Fill `design/game.json` and each stage spec.

```bash
python ~/.claude/skills/create-roblox-game/scripts/validate.py
```

**Done when** validate passes: no TODO in any live spec, every referenced file
exists, a core loop of at least two steps, `out_of_scope` non-empty, every system
naming the state it owns.

**Trap:** every asset skill downstream does something plausible with a vague
spec. Plausible is worse than broken, because it looks finished.

**Controls:** never bind an action to right click; Roblox's camera turns on
right-drag, so it would fire every time the player looks around. Left click for
the main action, keys for the rest, bound through ContextActionService.

---

## 3. Code

Reads `systems` and `config` from the contract.

```bash
cd <game> && aftman install && wally install
python ~/.claude/skills/roblox-code/scripts/check.py
```

**Done when** every `check.py` gate is green **on the scaffold, before game
logic**, and green again after each system lands. There are six now: rojo build,
lune tests, ambiguous calls, part placement, selene, stylua.

**Traps:** Core modules take plain `(x, y, z)` scalars. `Vector3` and `CFrame` are
not Lune globals, so a Core module using them cannot be tested at all. Rojo
silently drops `Position`/`Orientation` on parts in a generated `.model.json`, so
place every part by `CFrame` (`check_placement.py` gates it: a whole map once
stacked at the origin with everything else green). Run service ticks through
`references/snippets/Guard.luau` (`Guard.loop`), copied from roblox-code.

---

## 4. Map

Reads `design/map.json`. Pass it as a PATH (`<game>/design/map.json`): a bare
`<name>` makes the map tools look in `roblox-map/specs/`.

**Section 2 blockout.** Pick the emitter for the layout shape in
`map.json` `layout`, never a hand-typed Luau builder:

```bash
python scripts/blockout.py         --map <game>/design/map.json --out <game>/src/workspace/Map --manifest <game>/work/map/blockout_manifest.json   # plot ring / trail
python scripts/blockout_groves.py  --map ... --out <game>/src/workspace/Map.rbxmx --manifest <game>/work/map/blockout_manifest.json   # hub + gated quadrants
python scripts/blockout_line.py    --map ... --out ... --manifest ...   # zones in a line
python scripts/blockout_road.py    --map ... --out ... --manifest ...   # a route
python scripts/blockout_islands.py --map ... --out ... --manifest ...   # plaza + ring of player islands
```

Keep the blockout `.rbxmx` as `work/map/blockout_reference.rbxmx` and its
manifest: section 3's contract gate needs both.

**Section 3 full map.** Reuse the game's own models before making any new mesh.
Then the route for the map's shape:

| map | route |
|---|---|
| terrain / islands | `python scripts/build_map.py <game>/design/map.json --serve` (see `--help` for the asset and upload flags), then the Studio steps it prints (terrain, ocean, dressing, settle, `verify_grounding` must PASS, tide, spawn probe) |
| arena / greybox | `plan.py <spec> --prove -o plan.png` (look at it), `emit.py <spec> --rbxmx <game>/work/map/map.rbxmx` |

```bash
python scripts/prove.py <prover-format spec> --json <game>/work/map/report.json   # every route ends here
# prove.py needs a prover-format spec: a design/map.json with a prose profile/theme fails to load.
# Line and route maps: run from <game> on the work/map/spec.json that dress_line.py / dress_road.py write.
python scripts/check_contract.py --reference <game>/work/map/blockout_reference.rbxmx \
    --candidate <game>/src/workspace/Map.rbxmx --map <game>/design/map.json \
    --manifest <game>/work/map/blockout_manifest.json
python scripts/lighting.py stylised_day     # golden_hour is for thumbnails
```

**Done when** the prover returns PASS into `work/map/report.json`,
`check_contract.py` is green, no blockout part is left visible in Edit mode, and
eye-level shots of the place hold up beside the game's reference images (SKILL.md,
"THE MAP AND ITS ART LIVE IN THE PLACE"). **UNVERIFIABLE is not a pass** - it
means the check could not see its target, which is a failure result.

**The map is built INTO the place, never by the server.** Dressing, terrain and
lighting are installed in Edit mode (or Rojo-sourced model files) and saved; a
map service only finds `Workspace.Map` and asserts it at boot. Never keep blockout
in Workspace and dress it at server start.

**Traps:** build from a downloaded reference image, never from imagination.
Reuse first, then mesh, parts are the exception. Dressing must not move, rename,
re-parent or resize a part the game finds by name (`check_contract.py`). Blockout
labels ship enabled: set every `BlockoutLabel.Enabled = false` and count 0 left
(one launched game shipped 198). Terrain quantises to a 4-stud voxel grid, so
`volume.lift` must be a multiple of 4 and two materials must never share a voxel
band. Nothing may sit at exactly y=0 or Studio paints its editor grid across it.
A group-owned game uploads with the group key and `ROBLOX_USER_ID` unset, or the
map ships user-owned ids. `lighting.py --theme` only works after `theme.py
extract` has written that theme.

---

## 5. Meshes and colour

Reads `design/meshes.json`. **No Kaggle**, so route every asset by SHAPE
CLASS first (roblox-3d-model "First decide the shape class"):

| object | route |
|---|---|
| a prop the game already has | place that model. No generation |
| organic: animals, creatures, plants, cloth | the batch below. Stage 3 is the Hugging Face Space, ONE OR TWO meshes a day on the free quota, so plan for it |
| hard surface: guns, crates, vehicles, buildings, furniture | Kiln (`references/kiln-route.md` in roblox-3d-model), not the batch |
| character hair | a hair skill, if you have one (it needs a real reference hair). Never the batch |
| out of quota, run must keep moving | T0+ `primitive_fallback.py`, logged as a debt |

```bash
B=~/.claude/skills/roblox-3d-model/scripts/batch.py
M="--manifest <game>/design/meshes.json --outdir <game>/work/meshes"
python $B concepts $M            # draw the 2D concepts
python $B sheet    $M            # the 2D gate: LOOK at the sheet FIRST
python ~/.claude/skills/roblox-3d-model/scripts/image_to_3d.py --image <a>/concept.png --out <a>/high.glb   # per organic asset
python $B meshes   $M
python $B report   $M            # measured tris and bounds against budget
python $B orient   $M            # LOOK once, record head ends
python $B paint    $M
python $B publish  $M            # Model + Image ids
python ~/.claude/skills/roblox-3d-model/scripts/install_templates.py --manifest <game>/assets/meshes/manifest.json --out <game>/work/meshes/install.luau --root ReplicatedStorage/<Game>Assets
```

Without `--manifest`, `batch.py` builds its example set, not the
game's meshes. The stage writes `assets/meshes/manifest.json` itself (validate.py
reads it): `{"assets": [{"name", "path", "tris", "bounds_studs", "route",
"modelId", "textureImageId", "meshId"}]}`, ids from `_assets.json` and the
install return.

**Done when** the manifest lists **measured** bounds and tri counts, all under
budget, and every asset is installed as a template (uploaded is not installed:
one launched game shipped every creature as a placeholder ball while all gates
were green). Never a typed dimension: hand-typed bounds drifted 47% on a previous run.

**Traps:** the 2D concept gate exists because a vision model can judge an image
and cannot judge a raw mesh - it has rejected a bee that generated as three bees.
A GLB imports as a triangle soup, so weld right after import or Decimate
under-reduces while reporting success. **Colour: PAINT it, do not project it** -
`paint_texture.py` stamps colour into the UV atlas from a small JSON spec and is
exact because there is no camera to align; the concept-projection route smears
and is only for assets that need the concept's actual markings. Cached meshes
need `CanCollide` set or players walk through everything, invisibly to every
render.

---

## 6. UI

Reads `design/ui.json` (the list of screens); write a spec GENERATOR that emits
one ui_build spec per page (`{"name", "theme", "resolution", "children": [...]}`).

Icons FIRST, then pages. Prefer an icon pack the game already has; symbols are
drawn (`glyphs.py`, `badges.py`), never generated.

```bash
python scripts/gen_icons_cf.py --manifest <game>/design/icons.json --out <game>/_cf_raw
python scripts/icon_cutout.py --in <game>/_cf_raw --out <game>/icons --size 256 --sheet <game>/icons_sheet.png
python scripts/glyphs.py --out <game>/icons --size 256
python scripts/upload_icons.py --icons <game>/icons --map <game>/ui/icons.json
python scripts/gen_icon_bank.py --map <game>/ui/icons.json --out <game>/src/shared/Config/UiIcons.luau
python scripts/ui_build.py <game>/design/ui/<page>.json --out <game>/assets/ui --icons <game>/icons \
    --png --model --luau --icon-map <game>/ui/icons.json
python scripts/verify_ui.py <game>/design/ui/*.json
```

`ui_build.py` with none of `--png/--model/--luau` writes NOTHING and still exits
0. The PNG is named after the page (`HUD.png`, ...).

**Done when** `verify_ui.py` has no failures, `verify_labels.py` and
`verify_shown.py` are green once the client is wired, `verify_icon_wiring.py`
exits 0, and the PNG was looked at once at sign-off.

**Traps:** `ClipsDescendants` does not clip rotated frames. A label the client
fills at runtime carries the `<unbound>` sentinel until it is wired. Skipping
`upload_icons.py` is the `Image=""` defect in stage 10b.

---

## 7. Animation

Reads `design/animations.json`.

```bash
blender --background <rig>.blend --enable-autoexec --python scripts/anim_render.py -- spec.json out/
blender --background <rig>.blend --enable-autoexec --python scripts/rbx_axis_check.py -- spec.json --mid   # prove the export
python scripts/to_roblox.py <clip>.json ... --folder ReplicatedStorage.<Game>.Animations --no-verify > build.lua
# before publish: real asset ids
python scripts/upload_animation.py --emit-dump --folder ReplicatedStorage.<Game>.Animations --out <game>/work/anim/upload
python scripts/upload_animation.py --dump <game>/work/anim/upload/dump.json --out <game>/work/anim/upload --build --upload
python scripts/anim_group_upload.py --build <dir> --ids <ids.json> --group <groupId> <Clip> ...   # group-owned game; never uploads twice
```

`anim_render.py` and `rbx_axis_check.py` import `bpy`: they run inside Blender
(rig path in roblox-animation's `LOCAL.md`), never with plain `python`. The stage
writes `assets/animations/manifest.json` itself: `{"clips": [{"name",
"duration", "asset_id"}]}`.

**Done when** the verification renders exist **and someone looked at them**,
judged against the spec's `_intent` sentence (step 4), `build.lua` reports every
clip at its authored duration, and the clips carry uploaded ids before publish.

**Traps:** animate in FK, not IK - a KeyframeSequence is per-joint rotations, and
IK leaves limb roll free so blocky parts flip faces between frames. Match a
reference by joint angle and fraction-of-reach, never by distance.
`RegisterKeyframeSequence` gives a working ContentId with no upload, but those
ids are **session-local**: fine for Studio testing, dead in a real server. Upload
with `upload_animation.py` (headless, verified lossless) before section 6.
**Never ask for a right-click "Save to Roblox".**

---

## 8. VFX

Reads `design/vfx.json`.

Build every effect by roblox-vfx's authoring route ("HIGH-QUALITY VFX, every
time"): one consistent look per game, a reference picture per big effect, our own
textures (`sim/tex/make_textures.py`) and meshes (`sim/mesh/make_meshes.py`), a
builder `sim/effects/build_<e>.py`, `fxpolish.polish(d)` last, judged in the sim,
then a Studio kit:

```bash
python scripts/critic_gate.py sim/effects/<e>.json
node sim/studio_kit.js sim/effects/<e>.json <game>/kits      # <e>.luau + <e>.assets.json
python sim/tools/sa_parent_check.py
lune run sim/tools/lune/build_check.luau <game>/kits/*.luau   # from a folder whose aftman.toml lists lune
lune run sim/tools/lune/compile_check.luau <scripts>
node sim/tools/phys_audit.js [prefix]
```

The stage writes `assets/vfx/manifest.json` itself: `{"effects": [{"name",
"kit": "kits/<e>.luau", "assets": "kits/<e>.assets.json", "mode": "burst|loop"}]}`.
The old `find_vfx.py` / `emit_luau.py` retrieval route is for
placeholders only.

**Done when** the sim/tools gates above pass for every effect, one sim
sheet per effect was looked at, and `critic_gate.py` shows no FAIL.

**Traps:** never ship harvested textures: the harvest is a study set (RULE
ZERO, every element is the real thing). Saturated colour, never a pale mix.
Emitters that must fill a volume go on the Part, not an Attachment. Build for
the camera the game really starts on. **Do not bring Studio to the front or
record the desktop:** judge in-game effects
with in-Play `screen_capture` and data, not a foregrounded phase-frozen capture.
Under the official Studio MCP, localhost HTTP is blocked, so install by
private-Model bundle (roblox-vfx `LOCAL.md`), not localhost payloads. Batch new
effects into a fresh session: context re-reads, not thinking, are what cost.

---

## 9. Sound

Reads `design/sfx.json`.

```bash
W=<game>/work/sfx
python scripts/find_sfx.py spec <game>/design/sfx.json --out $W/candidates.json
python scripts/emit_probe.py $W/candidates.json --out $W
# execute_luau probe.lua, then report.lua, save the return verbatim to $W/report.txt
python scripts/pick.py $W/candidates.json $W/report.txt --out <game>/assets/sfx/manifest.json
# execute_luau $W/cleanup.lua (removes SoundService.SFXProbe) BEFORE saving the place
python scripts/emit_bank.py <game>/assets/sfx/manifest.json --out $W
# SoundBank.luau -> src/shared/Config/, Sfx.luau -> src/shared/; tour.lua lets a human listen
```

In fan-out the sfx worker has no Studio: it emits the probe, THIS thread runs
`probe.lua` / `report.lua`, then pick and bank finish.

**Done when** roles filled equals roles requested. An unfilled role is a failure,
not a warning. A probe Sound left in the saved place logs "Failed to load sound"
in every playtest once its asset is archived, so `cleanup.lua` is part of done.

**Trap:** the toolbox's `duration` field is a claim; `Sound.TimeLength` measured
in Studio is the only thing allowed to gate.

---

## 9c. Cutscene (optional, section 4, only when game.json has a `cutscene` stage)

Uses `roblox-cutscene`. Scaffold into `<game>/cutscenes/<Name>`, never the game
root (its `design/` and `work/` folders would collide with the game's own).

```bash
C=~/.claude/skills/roblox-cutscene/scripts
python $C/new_project.py <game>/cutscenes/<Name> --name "<Title>"
python $C/kits.py list ; python $C/kits.py add <kit> ... --from <src> --to <game>/cutscenes/<Name>   # reuse the game's own move kits
python <game>/cutscenes/<Name>/build/timeline.py
python $C/make_bundle.py <game>/cutscenes/<Name> --upload    # ASK the user first: a private Model upload
# then install_bundle.lua in Studio
```

The stage writes `assets/cutscenes/manifest.json` itself: `{"cutscenes":
[{"name", "timeline", "runtime", "kits"}]}`. Game code plays a cutscene through
CutscenePlayer `.new(data)` / `:setup({folder})` / `:play(onDone)`; remove the
demo `CutsceneBoot` autoplay, never add a second runner, and restore camera,
character, GUIs and lighting before `onDone`. Cutscene actors are R6. Faces come
from roblox-cutscene's own face tools (`faces.py`).

---

## 10. Assembly

**One thread. This is the law, not a preference.**

`rojo serve`, connect exactly one Rojo session, then place the map, install the
mesh templates (`install.luau` from stage 5, EDIT mode), run each VFX kit's
`buildTemplate(assets, parent)` in EDIT mode and fix every `M.PROP_FAILS`
(preload the templates at join), install the sound bank, build the UI, then
save the place to Roblox (`save_place`; never a downloaded local copy). Rojo
cannot carry a MeshId, so none of those installs can be replaced by a sync. Every
install runs in EDIT mode into the game's own place, so what Edit mode shows is
the game.

**Done when** the build stamp is in Output, no duplicate ModuleScripts exist, and
every asset is where the contract says.

**Traps:** an established TCP connection is not a synced session - an unaccepted
connect prompt once blocked syncing for a whole session while everything looked
fine. `execute_luau` caches `require`, so verify through `.Source`. It also drops
all output if the script yields.

---

## 10b. Wiring - the handoff gate

```bash
python ~/.claude/skills/create-roblox-game/scripts/verify_wired.py --dir <game>
# run work/wired_probe.lua in EDIT MODE via execute_luau, save the return verbatim
python ~/.claude/skills/create-roblox-game/scripts/verify_wired.py --dir <game> --report work/wired_report.txt
```

**Done when** both passes are green. Never hand over on the static pass alone.

**Trap:** every other gate in this pipeline asks whether a stage produced its
artifact. This is the only one that asks whether the game USES it, and that is a
different question with a different answer. Measured 2026-08-31: a HUD shipped
with three empty ImageLabels because the icons were generated, cut out, rendered
into the mockup and never uploaded - `Image=""` in the emitted tree, green
everywhere else.

**Second trap, live pass only:** Rojo updates properties without necessarily
removing attributes that no longer exist in the source, so a resolved icon can
still carry its stale `PendingIcon`. The static pass cannot see that; the live
probe can.

---

## 11. Playtest

**This is a real stage with a method, not a rubber stamp.** Everything before it
runs in edit mode and therefore cannot tell you whether the game WORKS. On
2026-09-06 a build reached handover fully green with the UI at the wrong scale,
every ability rejected, weapons through the floor and four of eleven VFX called
by nothing. The first ten minutes of playing found all of it.

Do these, in order:

1. Read the Output (`get_console_output`) BEFORE pressing play. It is the cheapest
   complete channel from the running game (`execute_luau` on the Server/Client
   DataModel reads live instances and attributes, not module state).
2. Cover the second player with a scripted server-side stand-in inside ONE
   MCP-driven playtest. Solo cannot land a hit and hides round-flow bugs, but a
   Server & Clients test opens extra Studio windows over the user's screen. What
   the stand-in cannot cover is UNTESTED; a real two-client test runs only when
   the user asks.
   `get_studio_state` before every `start_stop_play`, and stop your own playtest
   when the checks finish (`mcp.md` rule 7).
3. Burst-capture frames (`scripts/capture_frames.ps1` pattern) and look at EVERY
   frame. A still cannot show a swing, a blade trail or a shockwave radius.
   **Do not bring Studio to the front or record the desktop** unless the user
   asks: prefer in-Play `screen_capture` bursts and data.
4. Strip the tester's avatar costume before judging weapon placement - a layered
   outfit hides a 7-stud sword completely.
5. Grep the source for every VFX name in the manifest. An effect nothing calls
   is invisible, and reads as "the VFX are broken".

### The old note

**Use Studio's built-in MCP, not the third-party one** - `references/mcp.md` has
the evidence and the switch. The built-in server has working play-mode tools:
`start_stop_play`, `get_console_output`, `screen_capture`, `character_navigation`,
`user_keyboard_input`, `user_mouse_input`, and `get_studio_state` to ask which
mode Studio is actually in.

The remaining limit is module state, not the game: `execute_luau` with
`datamodel_type: "Server"`/`"Client"` reads the running game's instances,
attributes and LogService (measured 2026-10-07), but its `require` is a separate
copy, so Knit services are out of reach. Seam: a Studio-only BindableFunction or
attribute-driven service (`mcp.md` rule 5). Print from game code and collect with
`get_console_output` for anything else.

**Done when** a human has played it and reported back. Their finding is real
evidence - on a previous build the only defect that mattered came from a
playtest, because the test stage was not a faithful stand-in for a live player.

---

## 12. Publish

Any asset still unuploaded goes up first, with its type stated (the default is
`Model`, which refuses a PNG):

```bash
python ~/.claude/skills/roblox-3d-model/scripts/upload_asset.py --file <low.glb> --name <name> --asset-type Model
python ~/.claude/skills/roblox-3d-model/scripts/upload_asset.py --file <color.png> --name <name>_Tex --asset-type Image
```

**Going public (real players), not just a prototype:** first run
`roblox-liveops` stages 0, 1, 3 and 5, stage 4 (shop + economy guard) if it
launches with a shop, and `liveops.py check --dir <game> --release` green;
publish to your TEST place first. Store-page thumbnails and the icon come
from real renders of the game's own models. After launch, write
`design/health.json` (`exclude_users` with your own developer accounts) and
check the live game with `roblox-game-health`.

**Compliance before any public release:** run `references/publish-checklist.md`
row by row (account and age check, Content Ratings Questionnaire and whether this
update changes an answer, text filtering, paid-random odds and PolicyService,
no in-game social links, no alcohol or gambling, owned asset ids, genre, devices,
max players). Write the verdict to `design/publish_check.md`. NOT READY blocks the
release; only the user accepts a named risk. Every dashboard change is an outward
action the user confirms.

**The user creates the universe and place by hand, once, before the run** - the
Universes API cannot create one and an unsaved place is `placeId 0`. That is a
free intervention under the ledger's rules, and doing it up front removes
the only hard blocker from the ending. Put the resulting ids in `game.json`
under `publish`. `ROBLOX_API_KEY` authenticates; whether it carries
`universe-places` write is testable the moment a universe exists.

**Done when** the place is published and joinable, and audio and animation assets
have been confirmed to work **in a real server** rather than only in Studio.
