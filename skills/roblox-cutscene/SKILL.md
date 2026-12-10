---
name: roblox-cutscene
description: Make cinematic in-engine Roblox cutscenes - anime fight scenes, story intros, boss reveals, transformations, character moments - with film grammar (shot sizes, angles, 180 line, cut on action, beats with a value change) and anime impact (hit-stop, impact frames, speed lines, beams, auras, hair transformations, physics destruction, ragdolls, layered sound). Starts every cutscene from an approved low-fidelity storyboard (a shot table with camera, action, effects and sound per shot, plus sketched panels and a pre-build check for rig, eyelines, canon and engine reach). Writes the cutscene as a Python timeline played by a data-driven client engine that poses R6 rigs, drives the camera, swaps faces and can change the whole environment mid-scene; any frame previews in edit mode and motion is judged on recorded playtests. Signature moves can play as whole Studio kits you build with the roblox-vfx skill (own meshes, textures, debris and the caster's move animation), with the kit's hit times handed back to the timeline. Uses roblox-map for the set, roblox-vfx and roblox-sfx for effects and sound, and draws custom anime faces. Use whenever the user wants a cutscene, cinematic, storyboard or shot list, intro, fight scene, boss intro, story scene or anime moment in Roblox, wants characters from a game to act out a scene, or asks how to make Roblox camera work look like film or anime - even if they never say "cutscene".
---

# Roblox cutscenes

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

In this file `<roblox-cutscene>` means this skill's folder.

Roblox is deterministic, so a previs is not a guide for a generator: **it is the cutscene.** The
whole skill rests on one architecture choice that its first build proved out:

```
design/cutscene.md (story, value change, beats)
  -> design/storyboard.md + sketched panels (shot table, approved before any timeline)
  -> build/timeline.py (Python DSL, screen time)  -> runtime/CutsceneData.lua
  -> CutscenePlayer.lua (client engine) plays it: poses R6 joints via Motor6D.C0, camera from a
     shot list, faces, hair, beams, props, VFX/SFX, overlays, environment swaps
  -> verify: edit-mode frames at chosen t  +  recorded playtest sheets
```

Every state is a **pure function of t** (poses, camera, faces, grade, overlays, beams), so
`evaluate(t)` in edit mode shows exactly the frame the player will see. Only simulation (VFX,
sound, debris, and PHYSICS: collapsing buildings, tumbling cars, ragdolls) fires as events and is
judged on a recording.

The engine was built over several cutscenes (a shrine duel, a flight and space fight with a beam
struggle and a scene change to space, a city fight with physically collapsing buildings and
ragdolls, a rooftop chase with matched cuts and light-speed teleports, story scenes) and many
review rounds; each round's notes are now rules below. Read `references/traps.md` before staging;
every item in it cost a pass.

## The quality bar (what "anime level" means here)

- **A story, not a montage.** Someone changes: arrogant -> humbled, beaten -> victorious. Write
  the value change first; the camera then carries it (low on whoever has power, high on whoever
  is losing, the reversal as one crane move).
- **Film grammar holds the action together**: one side of the 180 line, cut mid-motion, 30-degree
  rule, readable mediums for exchanges, ECUs for decisions, wides for geography and aftermath.
  `references/shot-grammar.md` has sizes with Roblox FOVs and stud distances.
- **Cuts carry the eye; characters never teleport.** At every cut the subject opens where the
  viewer's eye already is (collocation), then the camera glides to its framing; big angle changes
  hide inside a matched whip pan. The review note for the failure: "it just cuts between camera
  angles... it looks like characters teleport". Measured with `cut_audit.lua`: aim for a non-whip
  mean jump under 0.05 screen widths. `references/shot-grammar.md` section 10 has the research.
- **Anime impact is timing and compositing, not smooth motion**: holds then bursts, hit-stop,
  impact frames, speed lines, flashes, grade shifts. Ration them to the hits that matter
  (three or four per minute), or nothing hits.
- **Hits need connective tissue.** A chain that cuts from one KO straight to the next reads as
  jumpy. Put a short beat between them (`sc.gap(at, dur)` opens the time, then author into it),
  and vary the kind: the next fighter's wind-up, a turn carried by the camera, the environment
  reacting, a look between partners, the occasional body on the floor. The same beat after every
  hit is its own monotony (five follow-through body shots in a row were rejected).
- **Faces carry the beats.** Every character gets 4-5 drawn expressions (1024 px; 512 read
  soft); the swap at the power-up is the reversal made visible.
- **Pace is contrast.** Fast blocks (0.25-0.7 s cuts: arrival, assault, KO chain) against held
  beats (a face before the storm, 2 s of slow motion, a 2-3 s physics collapse, the aftermath).
  A run of evenly paced 1-2 s shots reads as slow, however much happens in it. But every story beat
  must be readable: about 1.5-3 s each (a first cut ran 12 shots in 9 s: "Everything is too quick
  and its not obvious what is going on"; the approved one ran 28 s). Slow BEATS never mean slow
  MOTION: moves stay 0.08-0.22 s with anticipation, throws and travelling moves 0.2-0.35 s, walks
  8 studs/s, and the extra time goes into holds ("movements all look really floaty and slow").
- **An action reads on the FACE.** A consume / absorb / cast beat gets a drawn face per stage (a
  fire-eating beat: wide fanged inhale, puffed cheeks, eyes shut on the swallow, the grin only
  after), the effect visibly travels INTO the receiving body part, the eyes and mouth stay uncovered
  (measured), and attached effects sit outside the caster's limbs. Effects that only fade "just
  look like hes smiling and the flammes are dissapearing".
- **Moves are choreography, not poses.** Each signature move gets a staged idea (a storm of
  stretched fists, a blade caught in two fingers, clones erased by one swipe), and anything that
  extends a body starts exactly where the real limb ends.
- **Hits land physically.** A slam gets four impact flips, a crater and a dust cloud; a body into
  a wall or car makes contact ON its surface, the thing breaks with real physics (fracture,
  physics_prop), and the body RAGDOLLS from the contact: it never stays upright where its last
  key left it. Every strike is MEASURED to touch its target on the impact frame (limb tip to target
  surface), and the strike's key ARRIVES on that frame. When the body must stay in a shot, author
  the tumble (bounces, roll, skid) instead: a ragdoll that leaves frame is worse than none.
- **Powers have a signature, never a pop.** A teleport opens a sparkle (`sc.flare`, screen-sized,
  preloaded) a beat before the body, and leaves a smaller one where it left.
- **Every move sounds like itself.** 40-60 sound roles a minute; a signature sound per move;
  generic hits rotate variants with pitch jitter. Repetition is the first thing heard.

## Workflow

### 0. Intent (design/cutscene.md)

Before any keyframe: why these characters, the value change, the geography (who is screen-left,
where the cameras live), and a beat table (Establish, Introduce, Standoff, Trigger, Exchange,
Escalation, Reversal, Power-up, Finisher, Aftermath; adapt for non-fights). When choosing
characters from a rig set, prefer clear rivals whose signature moves contrast, and plain rigs
(capes and armour fight poses).

### 0b. Storyboard (approved before any timeline)

Turn the beats into shots and get them approved before writing a keyframe. Read
`references/storyboard.md`; it has the format and the check. In short:
- **A shot table** in `design/storyboard.md`: number, time, camera (size, angle, move), action,
  effects, sound. Under it go the rules that hold in every shot, each with its reason (a physics
  standard, the avatar range, licence limits).
- **One sketched panel per shot**, made with `scripts/storyboard/sketch.py` (the scaffold copies
  the worked example `scripts/storyboard/examples/example_panels.py` to `design/storyboard/panels.py`),
  rendered with `python <roblox-cutscene>/scripts/storyboard/render.py design/storyboard`. Red is
  the camera, blue is effects. Look at `sheet.png` first.
- **The pre-build check:**
  - the rig (R15 hands have no fingers)
  - who faces whom in every shot, and what every thrown thing hits
  - canon, for a licensed IP
  - shots that need something the engine can't do yet; these become the build's first checks
  - the heaviest shot for the phone budget
  - which shots are shared if it's a template
- **Wait for approval.** A correction updates both the table and the redrawn panel. The approved
  panels are the left half of the storyboard-vs-ours sheet at the end.

### 1. Scaffold

```bash
python <roblox-cutscene>/scripts/new_project.py "<your projects folder>/<Name>" --name "<Title>"
```

It writes `design/cutscene.md`, an empty `design/storyboard.md` table, `design/storyboard/panels.py`
(the example to replace), `build/timeline.py` (a 6 s placeholder beat that already builds:
`python build/timeline.py`), `faces/spec.json` (one original sample character) and the engine.
The engine is copied into the project (`--update-engine` refreshes it), so finished cutscenes
never change under a later skill edit.

### 2. Set

Use **roblox-map** for any ground set; prove it, build it, light it. Then:
- move anything the user had in the map area into `ServerStorage` (never delete), unless they
  have put it back (they may be using it);
- a place that already holds another cutscene's set: build beside it with roblox-map's
  `"worldOffset": [x, z]` and serve on another port;
- measure the ground at the stage centre with a raycast: that is `ORIGIN`;
- a scene change (planet -> space, day -> storm) is an **env preset** swap
  (`sc.env_preset` + `sc.set_env`), plus a second staging area if the geography changes;
- take one wide edit-mode frame of the set before staging.

### 3. Cast

Clone rigs into `ReplicatedStorage.CutsceneActors/<Name>` (Humanoid name display off, Snap/broken
welds removed, HumanoidRootPart anchored, rest unanchored, CanCollide off). Every actor is a real
Roblox rig (a game's own characters, a rig gallery, or `Players:CreateHumanoidModelFromDescription`),
never a self-built replica of one. Any human-shaped figure a move summons (a guardian spirit, a
giant, clones) is an animated rig too, never meshes or particles shaped like a body. Hair parts
must have *hair* in their name for `actor.hair()` recolours. Faces (the tool draws original anime
faces from a JSON spec; start from the sample character in `faces/spec.json`):

```bash
python <roblox-cutscene>/scripts/faces.py faces/spec.json faces/out
python <roblox-cutscene>/scripts/upload_images.py faces/out faces/ids.txt --prefix <Proj>_face_
```

Look at `faces/out/sheet.png`, then set each actor's default decal (`hhead.face.Texture` or
`Head.face`). Spec fields: `references/faces.md`. Uploads need `ROBLOX_API_KEY` and
`ROBLOX_USER_ID` and go through the roblox-3d-model skill's `upload_asset.py`.

When the USER supplies the faces (a grid sheet of characters x expressions, often flattened onto a
grey), cut it into transparent whole-face decals with `scripts/cut_sheet.py` (see its docstring),
upload, `sc.load_ids(...)`, and leave `sc.face_layers` empty (each expression REPLACES the face).
Then render every face on its real head: hats and masks hide drawn eyes; lift the accessory's weld
C0 a few tenths of a stud rather than redraw the face. If you have a skill that turns a picture into
a face decal with an expression set, use it for faces that come from a picture. Never hand-draw a
named franchise character's face: use faces the user has the rights to, or design an original.

### 4. Effects, sound, overlays

- **Signature moves = roblox-vfx Studio KITS you build.** Every move that matters (a beam, an
  energy orb, a slam, a summon, a domain) can be a whole kit built with the roblox-vfx skill in
  this pack: own Blender meshes and maths-made textures, its polish pass, RULE ZERO (no stand-ins),
  and its gates passed. A NEW original move goes through roblox-vfx REFERENCES FIRST (a real still
  per move, `ref_board.py`) and STORYBOARD FIRST (approved before any builder runs), and the
  caster's own move animation is part of the move. Export it with
  `node <roblox-vfx>/sim/studio_kit.js sim/effects/<e>.json <project>/kits`. A kit you already
  built for another project is reused rather than rebuilt:
  ```bash
  python <roblox-cutscene>/scripts/kits.py list --from <src>          # duration, hit times, caster anim
  python <roblox-cutscene>/scripts/kits.py add --from <src> --to <project> my_beam my_ground_slam
  python <roblox-cutscene>/scripts/kits.py check --to <project>       # every id present?
  ```
  `add` copies the kits into `<project>/kits/` and merges their uploaded asset ids; anything it
  reports MISSING is uploaded the roblox-vfx way (never invented). In the timeline:
  `sc.load_kits(kits_dir)`, then `k = sc.fxkit(t, kit, caster=H, target=R)`; `k["hits"]` are the
  kit's hits in cutscene time: put the target's `ragdoll`, the `impact` flips, `shake` and the
  signature sound there. The cutscene keeps the camera (kits spawn with `screen=false`), so frame
  the move and author its impact frames yourself. A kit with a caster plays the move's OWN body
  animation for DURATION + 0.7 s; hand the body back on a cut. Traps: `references/traps.md`,
  "roblox-vfx kits in a cutscene" and "Porting a kit move into a real place".
  - **Kits of unlit drawn frames (flipbooks):** pass `neutral_grade=True` (their colours are chosen
    exactly; the cutscene grade would shift them; fxkit warns on any kit with 100+ textures). Sprites
    that ride the body are fitted to ONE caster, so the actor must be that rig. Hundreds of frame
    textures make the engine's preload (up to 20 s with kits) and warm pass matter, and every frame
    must be uploaded as an image (`kits.py add` lists what is missing; uploading needs the user's
    go-ahead). A kit authored with its caster facing sideways fires along X: `turn=` lines it up.
  - **Dim the world, not the effect.** A kit may dim Lighting.ExposureCompensation itself (its
    `world` keys). Current roblox-vfx exports do this relative to the scene's exposure; older ones
    are made relative when you bring them in with `kits.py add`. The engine eases exposure back
    when the kit ends and puts back the place's value at cleanup. `fxkit(dim=False)` skips them for
    a scene already dark. `k["dims"]` gives their times; a kit with NO hit events has its climax at
    the darkest dim: time the target's reaction to it.
  - **A kit's own bloom plays** in place of the place's blooms for the move (`bloom=False` keeps the
    place's). White bodies plus glow under a low-threshold bloom go to mush.
  - **Stage a fight here, not in the kit.** A kit is one move. Export each move's own definition
    and stage the exchange in the timeline: wide side shots at 22-30 studs, close-ups on a fighter
    with aura and big hair at 8-12.
- **Small recipe bursts (VFXKit)**, for dust, poofs and sparks that are a layer, never the move
  itself: with roblox-vfx, `find_vfx.py` candidates per role, `audition.py` them side by side in
  the place, `curate.py` the winners with `@loop`/`@burst`, then
  `emit_luau.py --lib vfx/recipes --nocheck runtime/VFXKit.lua`. Carry the audition's printed
  scale into `sc.vfx(scale=)` (audition normalises to 7 studs: scale = target/7 * printed).
  Harvested pack recipes are a reference set (roblox-vfx RULE ZERO): fine in a private study,
  replace them with own-made effects in anything published.
- **SFX (roblox-sfx)**: spec of roles -> find -> probe -> report -> pick. Read the picked TITLES;
  the picker scores listings, not sound (it picked "ocean waves" for wind). Override bad picks in
  `sc.load_sounds(..., override={role: id})`. Budget 40-60 roles for a minute of action: every
  signature move gets its OWN sound (search by the move's name: "punch barrage", "anime aura",
  "teleport whoosh"), and generic hits/booms/collapses go through a variant cycler with pitch
  jitter so nothing repeats identically (traps 53).
- **Keep a shared sound bank.** `sc.load_bank()` loads `<roblox-cutscene>/assets/sfx/bank.json`
  (or `load_bank(path=...)`). The pack ships no bank: build yours once with roblox-sfx (same format
  as its `manifest.json`, every id probed in Studio) and grow it from project to project. Give it
  signature sounds (aura_burst, aura_hum, barrage, sword_clang, poof, teleport_zip, car_crash...)
  and the variant families `sc.sfx_var` and the impact kit use: `Scene.HITS`, `BOOMS`,
  `COLLAPSES`, `GLASS`, `RUBBLE` and `ground_slam`/`ground_slam_b` (role names in
  `scripts/cutscene/dsl.py`). With no bank the build prints a note and plays without those sounds.
- **Dust**: make `DustCloud`, `DustRing`, `HitShards` and `Poof` recipes with roblox-vfx in the
  project's `vfx/recipes` before emitting the VFXKit (Toon smoke layers only, LightEmission 0:
  emissive smoke bloomed white). `sc.dust_cloud`, `sc.slam` and `sc.contact` use them.
- **Speed lines**: `python <roblox-cutscene>/scripts/make_lines.py lines` once per project, upload
  with `upload_images.py lines lines/ids.txt --prefix <Proj>_lines_`, then `sc.load_lines("lines/ids.txt")`.
- **Destruction (physics, never tweened)**: for every building that gets hit,
  `python <roblox-cutscene>/scripts/fracture/fracture.py --kit "<folder of your building GLBs>" --assets name:N,... --out fractures`
  (Blender Voronoi, uploads one Model per asset), then run `install_fractures.lua` (BASE set) in
  Studio. In the timeline: `sc.gravity(t, 70)`, `sc.fracture(t, asset, near, at=<point ON the
  measured facade>, dir=<flight dir>, power, radius, slump=16, loosen=0.6)`, and
  `sc.physics_prop(...)` for cars, buses and signs. Test numbers in a live client first
  (traps 40-44).

### 5. Timeline (build/timeline.py)

Write it beat by beat against design/cutscene.md. The DSL (`scripts/cutscene/dsl.py`, docstring
at the top lists everything) gives actors, cameras, overlays, props and beams, events, env
presets, and:
- **physics**: `gravity`, `fracture`, `physics_prop`, `ragdoll(t, actor, vel)` at the contact and
  `unragdoll(t, actor)` on a later cut for a fighter who gets back up;
- **impact kit**: `slam(t, at)`, `contact(t, at)`, `dust_cloud(t, at)`, `sfx_var(t, roles)`;
- **crowds**: actor names like `"Hero#3"` reuse the Hero rig (clones);
- **continuity**: `sc.match_cuts(dur, max_deg)` once (every cut opens collocated), `sc.whip_cut(t,
  dir)` for cuts too big to collocate, `sc.nomatch(name)` for deliberate jolts;
- **powers**: `sc.flare(t, image, at=, px=)` for sparkles (light-speed teleports);
- **kits**: `sc.fxkit(t, kit, caster=, target=)` (or `at=`, `face=`, `yaw=` for an effect with no
  caster) plays a whole roblox-vfx move; it warns when the target is not where the kit's hits land;
- **pacing**: `sc.gap(at, dur)` opens time for a connective beat; `scripts/cutscene/retime.py`
  (its docstring says when) slows one passage or inserts follow-through shots.
Poses: `scripts/cutscene/poses_r6.py` (mechanics notes at its top); add new poses there, or as
dicts in the timeline, and use `mirror=True` for paired moves.

Rules that keep it readable:
- decide screen sides from the camera RightVector (looking +Z, +X is screen LEFT);
- put signature moves on the camera-side limb;
- eye close-ups through `sc.ecu` (head-local), with `sc.cam_side` set per actor;
- every shot names its size/angle/move in its name or a comment, and serves a beat;
- shots 1-1.8 s in action, 2-5 s for establish/standoff/aftermath, never under 0.25 s;
- hit-stop 0.08-0.2 s; impact frames 0.1-0.24 s, several styles for several flips, on the hits
  that matter;
- after a ragdoll its keys are ignored: aim later shots at `A(actor, ...)`, never at the spot,
  and never use a head-local ECU on a ragdoll (the head may face the ground).
- **Limbs** (review note: "thats literally not even a r15 rig"): every joint stays in human range
  (elbows/knees one way, 0-150) and no limb goes through its own head, torso or other limbs. The
  engine does not check this for you: add a limb audit to your build that refuses to write a
  failing timeline. traps.md "Limbs" has the rules and what to measure.

`python build/timeline.py` prints the shot table and refuses gaps between shots.

### 6. Install and preview frames

Serve the project folder (`python -m http.server <port> --bind 127.0.0.1`, background; one port
per project), copy `scripts/luau/install.lua` and `preview.lua` into `work/` with `NAME` (the
cutscene's display name) and `BASE` (the port) set, and run both through execute_luau. When the
timeline uses kits, also copy `scripts/luau/install_kits.lua` with `NAME` and `BASE` = the project
ROOT url and run it after install.lua (it reads `runtime/kits.json`, builds every template in edit
mode and prints missing ids / unsettable properties per kit: fix those before Play).
**When Studio cannot reach localhost** (the official Roblox_Studio MCP blocks that HTTP, seen
2026-11-08: a `GetAsync` to 127.0.0.1 fails), skip the server and both scripts:
`python <roblox-cutscene>/scripts/make_bundle.py <project> --upload` packs runtime + kits into one
PRIVATE Model on the user's own account (ask first; needs ROBLOX_API_KEY / ROBLOX_USER_ID and
Lune), then run `scripts/luau/install_bundle.lua` with NAME and BUNDLE = the printed id. Re-bundle
after every timeline or kit change. Each cutscene lives in `ReplicatedStorage.Cutscenes.<NAME>`;
the boot autoplays the latest install and shows a replay button per cutscene, so several cutscenes
share a place safely. For each key beat: `_G.CSF(t)` -> screen_capture with the returned cam/look.
**Numbers first, pictures second**: check feet heights and spacing numerically over many t (cheap),
then screenshot only the beats that matter (clash, power-up, ECUs, reversal). Run `_G.CSO()` too:
it lists every shot whose camera is blocked by scenery, and `_G.CSA()`: every shot where an ACTOR
crowds the lens or stands between it and the subject (idle characters wait wherever their last key
left them). Call `_G.CSF(t)` right before each capture (the audits leave the rig at their last
sample). Then:
- `scripts/luau/cut_audit.lua` (copy to `work/`, run after `_G.CSR()`): per-cut subject jump,
  direction flips and size change, plus a NON-WHIP summary; anything over ~0.2 is a teleport;
- `python <roblox-cutscene>/scripts/facing_audit.py build/cutscene.json`: fails if any actor walks
  backwards (its facing against its direction of travel);
- every `sc.impact`: measure the striking limb's tip to the target's surface at that time.
Fix, `_G.CSR()`, re-check. **`_G.CSX()` before every Play**: a preview cast left in the place is
copied into the playtest as frozen ghosts (the engine now deletes it, but clear it anyway).

"Camera not inside geometry" and "head in frame" are not composition checks. Every shot is gated on a
still from its real camera, judged by eye against its storyboard panel: one subject, off-centre,
nothing in front of the lens, 180 line, eyelines, the angle and lens its beat asks for, a move. A shot
passes only when the ray from the camera to the subject hits the subject FIRST and it has been looked
at in PLAY (the edit preview's player is a bald block, the real avatar has hair; the preview skips the
engine's end-of-scene hand-back). Fix failures before recording; do ONE scene first and get the
user's verdict before the rest. Details: `references/traps.md`, "Review gates".

**In a game with its own camera controller** (a RenderStepped camera script), the controller rewrites
the camera every frame and the cutscene plays on the default view while letterbox, cards and sounds all
fire. Hand the camera off: have the controller stop writing the camera before `player:play` and resume
in its done callback, and judge the first take on a contact sheet.

**After ANY Studio work** (previews, captures, playtests), check `workspace.CurrentCamera.CameraType`
in Edit is `Fixed`: `screen_capture`, previews and scripted cameras leave it `Scriptable`, and then the
user cannot right-drag to rotate. Fix it from a `task.delay(1.5, ...)` inside `execute_luau` (a direct
write can be reverted by Studio's assistant), confirm with a separate read-only call, FOV 70; do it
after the last capture; put it in every Studio agent brief.

### 7. Playtest, record, review

**A review is a recorded VIDEO of the whole cutscene, never a sheet of stills** (a still sheet hid
that 12 shots in 9 s were unreadable). A brief's mid-way stop still gets a video at that stop. **Do
not bring Studio to the front unasked**: record without foregrounding it where possible, and ask
before the record.py route takes focus. Judge in Play with the Roblox_Studio MCP's `screen_capture`
plus data checks (a minimised Studio captures blank: say so). Never send a video you have judged
below standard.

**Before sending any take, run the review gates** on the recorded play take (`references/traps.md`,
"Review gates": each passed its own checks while the reviewer saw the fault; write the probes for
your project):
- **No teleports:** every actor's root position and visibility per step, projected into frame; flag
  on-screen speed over ~40 studs/s outside a smear, pop-in / pop-out on screen, and position breaks
  across cuts ("they all like teleport weirdly").
- **No interpenetration, no jitter:** a contact probe on every pair of actors and the props they touch
  (flag > 0.1 stud), a per-joint snap / reversal check; strikes stop at the surface and the struck body
  reacts; never alternating "twin" motion ("There should be collisions").
- **The recording matches the stills:** sample mean RGB of the take against the approved edit-mode stills
  (a play-only grade and lights turned one take orange), and look at 10 fps strips of every fast move.

```bash
python <roblox-cutscene>/scripts/record.py --title "<Place> - Roblox Studio" --seconds <dur+15> --out work/rec/takeN.mp4   # background
# start_stop_play(true); if record.py printed "foreground: False", the user clicks the Studio title bar
# (or you do, with screen control and their permission); never grab focus while the user is working in another app
python <roblox-cutscene>/scripts/sheet.py work/rec/takeN.mp4 --times 4.2,15.02,... --out work/rec/sheetN.jpg
```

`record.py` and `sheet.py` need ffmpeg on PATH (record.py is Windows-only: gdigrab). `sheet.py`
finds cutscene t=0 from the opening fade from black (keep a black fade-in at t=0).
Read one sheet per half of the cutscene at 400 px tiles; look for: wrong screen sides, hair or
bodies filling frame, effects swamping the subject, overlays missing on first use, dark shots,
interpenetration, dust or effects whiting out a frame. Then judge the shots that matter at
FULL size (a 400 px tile hides soft faces and washes). When a frame is wrong and the cause is not
obvious, PROBE the live scene (execute_luau on the "Client" datamodel during the playtest: list
emitters near the camera, read a ragdoll's position AND velocity) instead of guessing and
re-recording. Physics numbers (fracture, physics_prop, ragdoll) are tuned the same way, in a live
client, before a full take. Two to eight takes is normal.

### 8. Deliver

Review takes are gdigrab (silent). For the FINISHED videos with sound, record with OBS (only
with the user's permission for OBS): a "Cutscenes" scene holding a window capture of the
Studio window (title match, priority 2, cursor off) plus an Application Audio Capture of the same
window, desktop audio muted, so another Studio's playtest or the PC's own sounds never reach the
track; set `workspace:SetAttribute("CutsceneCapture", true)` (hides SKIP), record every cutscene
in one take by switching the Autoplay folder between playtests, find each t=0 from its black
fade, and cut each one out with ffmpeg (crop away the Roblox menu-icon strip Studio cannot hide,
cinema bars on 1080p60, loudnorm -14 LUFS / -1 dBTP). Put OBS back afterwards (original scene,
desktop audio on). Send the videos and the storyboard-vs-ours sheet: each approved panel from
step 0b next to the same moment in the build. Tell the user to save the place; never publish.

## References

| File | Read when |
|---|---|
| `references/storyboard.md` | step 0b: the shot table format, sketch conventions, the pre-build check, approval, sharing on a board |
| `scripts/storyboard/sketch.py` | drawing panels (docstring); `examples/example_panels.py` is a full 6-shot example with its shot table |
| `references/shot-grammar.md` | planning shots: sizes/FOV/distances, angles, moves, cutting, beat map, anime toolkit, chase flow (9), cut continuity (10), readability (11: tag shots F/S, frame the key poses, silhouette test, camera fixes) |
| `references/traps.md` | before staging, and when anything looks wrong |
| `references/engine.md` | data tracks, events, physics (fracture, physics props, ragdolls), target specs, what lives where |
| `references/faces.md` | writing faces/spec.json |
| `scripts/cutscene/dsl.py` | the authoring API (docstring) |
| `scripts/cutscene/poses_r6.py` | pose conventions, body mechanics, the library |
