# Traps (each one cost a pass on a real cutscene)

Measured on several cutscenes (a shrine duel, a flight and space fight, a city fight with physics
destruction, a rooftop chase, story scenes) and their review rounds. The fix for each is already in
the scripts unless it says otherwise; read this before staging or debugging. Items 39-60 are the
review rounds: faces, pace, physics, sound, ragdolls.

## Staging
1. **Looking +Z, world +X is screen LEFT.** `RightVector = LookVector x Up`. Decide screen sides
   from the camera's RightVector, not intuition. Characters too: a rig facing +X has its right
   hand on +Z. One edit-mode frame before authoring a whole fight settles it.
2. **Which hand faces the camera** decides whether a punch, beam or kick reads. Put signature
   moves on the camera-side limb (work it out from facing + RightVector).
3. **Spacing**: fighters closer than ~3.3 studs interpenetrate on any kick. Fist-to-fist clash at
   ~2.4 from centre each.
4. **A right punch twists the torso LEFT** (Root y > 0). Guards, charges and clashes follow the
   same rule (poses_r6 has the corrected signs).
5. **R6 sinks**: crouches, kneels and landings push limbs into the floor. Check the lowest point
   of every part numerically (preview helper) and lift the root; kneel root y about -0.55.

## Camera
6. **Eye close-ups must be framed in head-local space** (`Scene.ecu`). World offsets aimed at the
   head centre land on the mouth as soon as the head tilts (roar, looking up).
7. **Over-the-shoulder and crane-end shots too close** fill the frame with hair. Keep OTS cameras
   ~5-6 studs back and 1.5+ above the shoulder; end cranes ~6 studs out.
8. **screen_capture cannot roll** and uses the edit camera FOV (set by `_G.CSF`). Dutch angles
   preview level.

## Overlays and effects
9. **A white flash drawn over an impact frame washes it out**: impact frames sit above flashes
   (ZIndex 34 vs 30).
10. **Overlay images only download once displayed**: the first speed-line burst came up blank.
    The engine warms every overlay image and face in hidden labels at setup.
11. **A light in the hand blows the arm out to white** at brightness 6; use ~1.6, range 7.
12. **Harvested VFX with Beam layers** draw grey bars on the ground (WindLines); audition every
    effect in the place before it goes in the kit.
13. **Big auras swamp the subject**: an aura dome at scale 0.9 was a yellow ball over the whole
    character; 0.45 and switched off when the signature move starts.
14. **Tint keeps luminance**: a near-white texture tinted (120,190,255) stays almost white. Use a
    saturated tint (40,120,255) for a colour that reads.

## Runtime
15. **Never WaitForChild without a timeout in play()**: a place without the default PlayerModule
    yielded forever inside a pcall and the cutscene never bound its loop.
16. **Studio throttles an unfocused playtest** and gdigrab needs the window up. record.py fronts
    the window; if Windows refuses (foreground false), the user clicks the Studio title bar (or you
    do it with screen control, only with permission).
17. **Selection outlines appear in recordings**: install.lua clears the selection.
18. **Edit mode draws Attachment gizmos** on preview rigs; the preview strips Attachments.
19. **No loopback audio device**: gdigrab takes picture only. For sound, record with OBS (the
    user's) or a WASAPI loopback library; never claim the cutscene is silent because the video is.
20. **Lighting.Technology** cannot be set from a plugin; ask the user to set Future by hand.
21. **ModuleScript Source caps at 200k chars**; the DSL warns past 190k (split the data if hit).

## Learned on a flight and space fight
24. **An actor's y is its FEET.** The root sits 3 above, the head ~4.5. A camera aimed at y+0.8
    framed knees and the letterbox cut every head off in a paired dance. Aim at y+2.8..3.
25. **Auras swamp fights.** A gold aura flame at scale 5 turned every exchange into a yellow blur.
    Flare auras at power moments (transformation, beam charge, reveal) at scale ~3 and switch
    them off for exchanges; keep trails for motion.
26. **Steep low angles hide heads behind chests**, worse with lean-back poses (laugh, roar).
    A big character read as headless. Keep low-angle cameras within ~1-2 studs below the head and
    override Root/Neck lean for that shot.
27. **Thick Atmosphere washes everything out**: Density 0.34 + Haze 1.6 turned an alien sky into a
    teal fog. Coloured skies at Density ~0.2, Haze <= 0.8.
28. **A planet seen from space**: Parts cap at 2048 per axis, and a camera INSIDE a part sees
    nothing of it (back faces are culled), so a sphere can stay "on" the whole time and only
    appear once the camera climbs out. Put it ahead and below (R ~600 at ~1100 studs out) so its
    limb curves; a sphere directly underneath reads as a flat floor.
29. **Tracking shots must stay actor-relative until the cut**: blending an actor-relative key
    into a fixed key lost both fighters mid-ascent.
30. **Several cutscenes in one place**: each lives in ReplicatedStorage.Cutscenes.<Name>; the
    boot plays the Autoplay one and offers a replay menu. Sets for different cutscenes go side by
    side with roblox-map's `worldOffset`.
31. **sheet.py fade detection** measures the frame centre (Studio side panels are bright) over
    the first 30 s (play can take 10+ s to start); the fade may be a single dark sample.
32. **Interior-perspective check**: a rig gallery or other user content may sit inside your set;
    move it to ServerStorage only if the user has not put it back (they may be using it).

## Learned on a city fight (physics destruction)
33. **Buildings block cameras.** In a city, any camera outside the street corridor sat inside or
    behind a building (4 of 53 shots). Run `_G.CSO()` (preview.lua) after every timeline change:
    it raycasts each shot camera -> target and names what is in the way.
34. **Map props can act**: `sc.map_move(asset, near, keys)` topples towers, flips cars, caves
    shops in, and restores them exactly at cleanup. Imported models may nest a same-named
    `__baked_Node`; either one moves the mesh.
35. **Terrain has no Concrete/Asphalt** in roblox-map's list: use Limestone (pavement) and Basalt
    (road), tinted with SetMaterialColor, materials no other set uses.
36. **faces.py base styles merge into expressions**: an expression overriding a `dot`-style base
    must set `"style": "anime"` or it renders as two black ovals.
37. **StreamingEnabled hides the set.** The first take played to an empty void: the player spawned
    far from the city and nothing streamed in. The engine now parks the (hidden) character at the
    stage origin and calls `RequestStreamAroundAsync` before t=0, and restores it at the end.
38. **Hero-from-below shots need a long lens, not distance.** A hero at 46 studs up read as a dot
    at FOV 36 from the street; a FOV 15 -> 12 push from the same spot fills the frame. Close-ups
    of a gold-haired, aura'd character need ~5-6 studs and FOV ~22-26, or hair fills the frame.

## Learned on the city fight's second review ("faces blurry, too slow, moves not cool, the stretched arm broken, contacts and destruction fake")
39. **Blurry faces were TEXTURE RESOLUTION, not depth of field.** Shirts stayed sharp while the
    512 px face went soft in every close-up. faces.py now renders 1024 (Roblox's upload max) at 8x
    supersampling. A SurfaceGui is not a way round it: on a SpecialMesh head the box face it draws
    on sits inside the mesh. Judge faces on a FULL-SIZE frame, never a sheet tile.
40. **Tweened destruction reads as fake.** `map_move` rotates an intact building as one block.
    Real destruction is pre-fractured: `scripts/fracture/fracture.py` (Blender Voronoi on the
    building's GLB, chunks keep its UVs) -> `install_fractures.lua` (each chunk wears the placed
    prop's SurfaceAppearance) -> `sc.fracture()` swaps the prop for chunks at the impact and Roblox
    simulates. GeometryService CSG cannot do it at runtime: imported meshes are often non-manifold (-33).
41. **Voronoi chunks stack stably.** Without `slump` a hit punched a hole (shop: 9/24 chunks moved);
    `slump=16` drops the floors above the hit (23/24). Test fracture numbers in a live client
    (execute_luau datamodel "Client") before a 90 s take: count chunks moved and still standing.
42. **Gravity 196 makes buildings toys.** Client `sc.gravity(t, 70)` from the first big hit: the
    100-stud tower falls in ~2 s instead of under one.
43. **Physics props get pinned by the terrain they sit in**, and a prop pushed into the wall behind
    it just rebounds (the billboard 5 studs in front of the shop). Lift first (`lift`, default
    0.35) and push it where it has room to fall (into the street).
44. **Contact means the impact point is ON the measured facade.** Raycast each target building
    from the avenue, end the flight there, fire the fracture there with the flight direction.
45. **Stretched limbs start where the real limb ends.** A stretching fighter's arms floated 1 stud
    off his body in v1 (the "broken" look): measure the arm tips in the preview (Right Arm CFrame *
    (0,-1,0)) and use them as the stretch origin (`actor.stretch` now lengthens the real arm). A
    held weapon meeting a hand: measure blade-axis vs hand-tip distance and move the attacker until
    it is ~0.
46. **Idle actors stand where their last key left them**, in the next shot's lens. `_G.CSA()` (cast
    audit) flags actors within 2 studs of a camera or between it and its subject; give knocked-
    back or waiting characters explicit hold keys somewhere else (a shockwave stagger is a good
    excuse). Its subject test is "torso within 2.5 of the look point", so a body right beside the
    real subject can hide from it: still eyeball multi-character shots.
47. **The audits leave the rig at their last sample.** Call `_G.CSF(t)` immediately before every
    screen_capture, or the frame is from the end of the cutscene.
48. **A camera can be clear on its centre ray and still half-blocked.** For a big subject (a
    100-stud tower) probe a grid of points over its silhouette AND its landing zone from candidate
    cameras, and pick a side-on view so a topple crosses the frame instead of falling away.
49. **Fast does not mean every effect at once.** Afterimages + scale-4 hit rings + speed lines
    washed a close OTS frame to cyan. Close cameras need small effects; ration afterimages.
50. **Pace**: the second cut alternates fast blocks (0.25-0.7 s cuts: arrival, assault, KO chain)
    with held beats (standoff on the hero's face, 2 s slow-motion convergence, 1.5-3 s physics
    collapses, aftermath crane). Let the physics shots run long: the collapse IS the payoff.
51. **Burst VFX used to live forever and in the wrong place** (engine bug, fixed): every un-id'd
    burst of an effect reused the FIRST burst's holder, and recipe layers left continuous kept
    streaming. A mint hit ring from a hit 1.7 s earlier washed a later close shot cyan, and three
    guessed fixes failed until a live probe listed every enabled emitter within 20 studs of the
    camera. Bursts now get their own holder, switch off after firing and are removed after
    `linger` (5 s). When a frame is wrong and the cause is not obvious, PROBE the live scene
    (execute_luau, datamodel "Client") instead of guessing and re-recording.

## Learned on the city fight's third review ("faces blurry when they first change", "same sounds over and over", "hits need more impact")
52. **A face swap came up blurry for a moment** even at 1024 px: Roblox streams a texture's
    resolution by its on-screen size, and the old warm-up drew every expression on a 0.2-stud
    hidden part, so each loaded at a tiny mip. The engine now stacks every expression an actor uses
    as its own Decal on the head from setup (inactive ones at 0.99 transparency) and a swap only
    flips which is opaque; play() also waits (max 6 s) for ContentProvider to fetch every face.
53. **Sound variety is a design pass, not a manifest.** The second cut reused ~15 sounds 40 times,
    so it read as repetitive and generic. Give every signature move its own sound (a real barrage
    for a punch flurry, a transformation sting for a power-up, a sword clang for a catch, poofs for
    clones, a spinning-energy loop for an orb, car crash + scrape + alarm for a car), and route
    generic hits through a variant cycler with pitch jitter (`sc.sfx_var`): never the same sound
    and pitch twice in a row. roblox-sfx search by the move's NAME ("punch barrage", "anime aura",
    "teleport whoosh") finds far better than generic words ("rapid punches" found guns).
54. **A slam needs several impact-frame flips** (`impact(t, 0.24, ("wb","bw","red","bw"))`), a
    crater, and a billowing dust cloud where the body lands; a body into a wall needs a short flip
    and a cloud AT the contact point (`dust_cloud` = DustCloud burst + a second one rising + a
    ground ring). Build DustCloud from Toon smoke layers only, LightEmission 0 (packs stack Toon,
    Pixel and Realistic variants: curate `|layers` in roblox-vfx); emissive smoke blooms white.
55. **A thrown body that stays upright reads as fake** (a fighter hit the bus and stood there). Use
    `sc.ragdoll(t, actor, vel, spin)` at the CONTACT: keyframe the flight so it lands on target,
    then the engine swaps the limb Motor6Ds for limited BallSocketConstraints, makes the limbs
    collide, stops the Humanoid (EvaluateStateMachine false, PlatformStand) and carries the
    throw velocity, so the body crumples on the bus, tumbles off the taxi, falls with the rubble.
    After that its keys are ignored: aftermath shots must aim at the actor (camera
    `A(actor, "Torso", o=...)`), and never use head-local ECUs on a ragdoll (the head can face
    the ground). Verified live: all six KO'd fighters came to rest lying (up.y near 0).
56. **Client physics only runs near the player's character.** A space scene's ragdolls (1350
    studs above the parked character) had their velocity set and never moved. The parked
    character now follows the camera (120 studs above it) every 0.2 s, which also keeps
    streaming centred on what is being filmed. Probe with a live client read of position AND
    velocity: a velocity with no change in position means nothing is simulating it.
57. **A fighter who gets knocked down and back up** = `sc.ragdoll` at the contact, `sc.unragdoll`
    on the next cut (a fighter in a crater, one thrown against a lantern).
58. **A ragdoll needs something solid to land on.** Props are non-colliding by default; pass
    `collide=True` (the space rock). In space use gravity ~60: at 30 a body bounced off the rock
    and drifted away. Ragdoll limbs are grippy with zero bounce (friction 0.9, elasticity 0).
59. **Anything aimed at a ragdoll must follow it**: a detonation, debris or camera at a fixed
    point missed the tumbling body by several studs; target `A(actor, "Torso")` instead.
60. **A tall stone prop does not tip from a push** (lantern, billboard): give it `vel` plus an
    `ang` spin (world axes: -Z spin tips the top toward +X, +X spin tips it toward +Z).

## Skills it leans on
22. **Poses are R6 joint tables the engine drives itself** (`Motor6D.C0`), not Animator clips,
    which is what lets any frame preview in edit mode (an Animator only plays in play mode). Clips
    made with roblox-animation play in play mode only.
23. **roblox-map serve_map crashed on barrier parts** (meshScale None), fixed in the map skill.

## A preview cast left in the place records as ghosts
`_G.CSR()` builds `workspace.CutscenePreview`; if Play starts before `_G.CSX()`, Studio copies that
posed cast into the session, and frozen duplicates stand in the take (take 9 of a chase: a ghost
actor filled the "surrounded" shot, reading as an occlusion bug). `P:play` now destroys it, but
still run `_G.CSX()` before every recording. If the play view disagrees with edit frames, log
actor positions from the Client first; a model that never moves is a ghost.

## A sparkle billboard: screen size, preloaded, drawn toward the camera
`sc.flare` is a BillboardGui. Sized in studs, a close camera got a star bigger than the frame and saw
only a gold wash; use `px` (fixed screen pixels). At a body's centre it renders INSIDE the body:
the engine offsets it 2.5 studs toward the camera (StudsOffset Z). Its image must be preloaded
(the DSL now puts event images first in `data.images`), or the first flare plays blank. Needle-thin
star arms vanish in bloom and video compression: give the arms body (superellipse p ~0.55).

## An impact must land on the impact frame
Measure limb tip to target surface at the `sc.impact` time (foot = leg CFrame * (0,-1,0)). One take
had a kick 7 studs short (the victim flew off before contact) and a punch that finished 0.35 s
before its impact frame. Place the attacker from the measured limb offset, hold the victim until
contact, and key the strike to ARRIVE on the impact time.

## Pitching a whole running body drops the head
A run cycle's neck is authored for its own lean; add a body `pitch` and the head stares at the
ground. Register leaned variants of the run poses with Neck x raised by the same amount.

## roblox-vfx kits in a cutscene (fxkit; carried over from the vfx skill's Studio measurements, so add what your first recorded take teaches)
- **Distance decides whether the move lands.** A kit's hits are timed for a target at `TARGET_AT`
  (often 16-34 studs in front). fxkit() warns when the keyed target is off by more than 2.5 studs:
  re-key the target, or the beam ends in the air.
- **The kit owns the caster for DURATION + 0.7 s.** Its driver writes Transform on top of C0, so the
  engine resets C0 to rest and stops posing that actor. Keys inside the window are ignored; the
  first key after it snaps the body: hand back on a cut, or key the pose the move ends in.
- **The camera stays the cutscene's** (`screen=false`): the kit's own camera cuts, FOV punch, focus
  lines, bloom and impact-frame rig are dropped. Re-author them with `sc.impact`, `sc.shake`,
  `sc.speed`, `sc.grade` at the hit times fxkit() returns.
- **Kits are not in edit-mode previews.** Judge the move in the vfx sim (`sim/snap.js` at its beats),
  frame the shots around where it WILL be, then judge it on a recording.
- **Quick warm, never a hidden play-through.** A fresh MeshPart + SurfaceAppearance shows "being
  generated" or draws pale for ~1 s on its first use. Draw every template mesh (scaled to <= 4 studs)
  and one `Emit(1)` per emitter texture in a grid in front of a Scriptable camera for 8 RenderStepped
  frames, behind a title card ("<MOVE NAME> / loading"), then destroy it: roblox-vfx
  `references/warm_kit.luau`. The 3D still renders behind an opaque GUI frame, so the warm works under
  a cover. A full hidden play-through behind black was ~13 s of nothing and read as "a black screen
  shows". End the take with a 0.3 s fade, not a hard black hold.
- **A kit source over 200,000 characters** only installs through ScriptEditorService (install_kits.lua
  does that). Keep the kit count per cutscene to what the story needs.
- **`retime` / slow passages do not slow a kit**: it plays in real time from its event.
- **Kits that spawn actor copies of another rig** look in `ReplicatedStorage.Showcase.Cast`; caster
  clones and `"@target"` copies work as they are.

## Porting a kit move into a real place
- **Join the place's own cutscene system; never add a second runner.** The place had `CutsceneBoot`
  playing `ReplicatedStorage.Cutscenes.<Name>` (Autoplay, then a PLAY menu). A separate runner started on
  the same frame and the two fought over the camera and character ("the cutscene is broken because you're
  fighting the other cutscenes"). Read-only look first; install as an entry with the same
  CutscenePlayer / CutsceneData / VFXKit interface (`.new(data)`, `:setup({folder})`, `:play(onDone)`), and
  restore camera, character, other ScreenGuis, core GUI, lighting and post effects before `onDone`.
- **SimPath names must be unique across the whole kit.** A Highlight and the crater mesh were both
  "Rim"; `byPath` kept the last, so the Highlight's tweens errored ("no property named
  FillTransparency for object Rim") and its white outline stayed on the caster.
- **A `set` on the same instant a tween ends loses to the tween's last frame.** Fire it ~0.03 s after.
- **The kit drives R6 joints** (RootJoint, Neck, shoulders, hips via Motor6D.Transform). A Creator Store
  character that is R15 gets rebuilt as R6 from its own Shirt, Pants, face decal and body colours (drop
  its Animate script, parts non-collide, HRP anchored). Keep the old caster in ServerStorage as a backup.
  Insert the model into ServerStorage first: it arrives wrapped (`<Wrapper>.<Model>`), so find the rig
  inside it.
- **Body-attached sprites are fitted to ONE body.** Sprites fitted to the sim's dummy smeared as a cream
  band across a different caster's chest. Choose the caster BEFORE fitting anything that rides the body,
  and refit if it changes.
- **An untextured set reads as "buggy".** Flat-colour placeholder blocks and cone trees next to finished
  effects made the user call the whole take buggy. Dress the set (roblox-map) before anyone watches a
  Studio take.
- **Never bring Studio to the front unasked.** Verify by data: in-Play `screen_capture`, positions,
  joint values, fetch status. A minimised Studio draws nothing, so Edit captures come back blank; say
  so instead of foregrounding it. The review itself is still a recorded video (see "Review gates").
- **Fetch-status noise:** `PreloadAsync` on raw `rbxassetid` strings logs "Asset content representation
  is being generated" / "Asset type does not match" for new uploads even when the images load
  (`ImageLabel.IsLoaded` true). Check with `ContentProvider:GetAssetFetchStatus` and a direct load.
  Open: 7 SurfaceAppearance ColorMaps on explosion meshes stayed `None` all take while loading fine as
  images, so the renderer never requested them; unsolved.
- **Kits of unlit drawn frames (flipbooks) need `neutral_grade=True`** (exact unlit colours) and the
  rig they were fitted to as the caster: a sprite fitted to another body smears across this one. The
  engine preloads kit templates for up to 20 s and warm-draws each under a black cover before t=0; a
  fresh upload can still take minutes before Roblox serves it.
- **Studio cannot fetch from localhost under the official MCP** (2026-11-08): install with
  make_bundle.py + install_bundle.lua instead of the http.server route.
- **Kits that dim the world.** Kits exported by older roblox-vfx versions tween
  Lighting.ExposureCompensation to a FIXED value (-2.2 x dim) that `screen=false` does not drop: it
  overrides the scene's env exposure, and one beam kit ended at -0.66 and never tweened back.
  `sim/studio_kit.js` now exports them relative, gated and eased back. In game mode they need
  `h.dim = true`, which the engine sets from `fxkit(dim=True)`. For older kits, `kits.py add` rewrites
  the dims to `(h.exposureBase or 0) + x` with an `h.dim == false` switch; the engine sets both per fxkit, eases
  back at the kit's end (`undim`), and cleanup restores the place's exposure before `_restoreEnv`. An
  env preset change during a dimming move sets exposure absolutely and cancels the dim: change env
  before or after the move.
- **A kit's bloom and painted impact frames are screen pieces.** `screen=false` drops both. The engine
  replays the bloom as `CutsceneKitBloom`, turning off the place's blooms in Lighting and the camera
  until DURATION + 0.3. The impact frames are painted for the sim's camera and pose, never the
  cutscene's: author the cutscene's own `impact` at the climax.

## Limbs: jointed bodies, joint limits, a limb gate
Review note on two story cutscenes: "look at these arms", then "thats literally not even a r15 rig at
that point". Two causes:
- **The BODY (only if you build your own jointed character meshes): blocks cut into pieces with long
  overlaps.** The upper arm ran 0.5 stud past the elbow (and the upper leg past the knee): on a bent
  elbow that stub stayed straight beside the forearm (at 121 deg, 72 % of it showed, up to 0.69 stud),
  a stack of boxes. Every piece must END AT ITS JOINT PIVOT; a block's jointed end is a ROUNDED END (a
  half cylinder about the bend axis through the pivot, shared by both neighbours), which fills the
  outside of any bend with no gap and no corner. Into a hand or a foot (shorter than the limb is thick)
  it is a half ellipse, never past the hand's own end. Test every hinge at 0/45/90/135 deg on a
  contact sheet before export.
- **The POSES: limbs through the body and joints past human range.** A contact check that only
  measures one actor against ANOTHER passes a forearm through the face (a wipe-the-mouth pose: RS
  110/-30, elbow 120) and forearms 0.22 into the chest (arms crossed). Add a limb audit to your build
  (this skill does not ship one): FK through the rig's real pivots, an oriented box per segment, and
  two failures: LIMIT (a joint outside human range: elbows and knees bend one way, 0-150) and SELF (a
  limb inside the same body's head, torso or other limbs by over 0.05 stud, a hand or forearm within
  0.1 of the face). Have the build refuse to write a timeline that fails, and clamp the same limits
  wherever motion is generated.
- Block arms cannot fold across a block chest: crossed arms always interpenetrate. Use a hand raised at
  the chest, hands on the hips clear of the body, or one hand behind. A gesture at the face goes to the
  FAR hand from the camera, 0.2 off the face.
- Accents: a breakdown key left forearms 75-80 % of a big move for its last 0.08 s (1000+ deg/s, then a
  dead stop: a pop). Cap each joint's speed (about 350 deg/s) through that window.
- **Z-fighting on jointed limbs** (blotchy patches flickering frame to frame round both elbows and on
  the forearm): two pieces with faces on ONE plane that overlap; the depth buffer cannot order them. On
  a jointed body this happens by construction unless prevented: coaxial rounded ends of the same
  radius, the flat sides of a limb that stay on one plane through any bend, a rounded end landing on a
  neighbour that narrows below it, and cloth of the two legs meeting between them. Fix by construction:
  the CHILD owns the joint cylinder, the PARENT's end sits ~0.06 inside it, each piece down a chain is
  0.01 narrower per side, and the legs' cloth stops just short of the centre line. Judge flicker on
  CONSECUTIVE full-size frames of every limb close-up, never on one still: a z-fight looks like a
  texture detail in a single frame.

## Effects attached to a caster must ride the limb
Review note: "its weird how the spell bit is going through him arm. that feells like its not place or
angled correctly". A magic circle (a `disc` layer hooked to the caster's right hand) had its offset AND
rotation in the SCENE frame (turned toward the lens): the hand moved, the circle did not turn with it,
and it cut straight through his forearm. Rules:
- A circle, seal or any flat effect on a caster's hand rides the hand: offset and rotation in the
  PART's frame, every frame, about (hand half height + 0.3..0.5) past the fingertips, its plane square
  to the forearm and its drawn face looking where he casts (draw it on both faces). Same for an effect
  funnelling into a mouth: hook it to the head so it follows when the head throws back.
- Check it like the limb gate: a disc hooked to an actor's part that cuts that actor's own body
  (points over the disc against the posed segment boxes, the hook part excepted) deeper than 0.05 at
  any 1/30 s it is drawn fails; so does a disc on an actor part that does not ride it.
- A disc square to the forearm is seen edge-on when the arm points across the lens: pick the shot so
  the arm points toward or away from the lens, rather than turning the circle back into the arm.

## Review gates: what reviewers saw that every numeric check passed
These gates come from story cutscenes. The probes they name are checks to write for your project
(execute_luau scripts and small Python tools); this skill's engine and audits (`_G.CSO`, `_G.CSA`,
`cut_audit.lua`) cover only part of them.
- **Send a video, readable beats, real motion.** A still sheet hid that 12 shots in 9 s were
  unreadable ("Everything is too quick and its not obvious what is going on"). Stretching the whole
  timeline slowed every move and 437 of 439 transitions became 0.6 s ease-inout: "floaty and slow".
  Make moves 0.08-0.22 s ease out/in with anticipation, travelling moves and throws 0.2-0.35 s, walks
  8 studs/s, and put the spare time into holds. A mover keyed "linear" was silently inout: check the
  emitted ease. On blocky R15 arms never turn the hand block against the forearm: solve the arm as one
  line to the hand's end (aligned reach), elbows toward a steady pole. Cameras: low angles,
  off-centre framing, a move in every shot, a long lens for inserts.
- **Composition is judged, not counted** ("the cutscene camera angles and placements look HORRIBLE.
  Did you even look at it to verify?"). Six scenes were sent after one sheet showed cluttered framing;
  the only camera check was "camera not inside geometry". Gate every shot on its real-camera still
  against its storyboard panel before recording; one scene first, the user's verdict, then the rest.
- **Play-only looks**: edit stills passed and the recording went orange, because the timeline grade
  and the FX PointLights apply only in play. Sample the recording's mean RGB against the approved
  stills before sending; pin lighting, keep the grade near neutral and cap scene lights.
- **Teleports.** A joint-angle check said 0 jumps while an actor vanished for 1 s and reappeared
  mid-air and a body popped in at the frame edge. Probe every actor's root position and visibility
  per step, projected into frame: on-screen speed over ~40 studs/s outside a smear frame, pop-in or
  pop-out on screen, continuity breaks across cuts. Fix each by showing a real move, covering it
  (smoke, smear), moving it off screen or cutting around it.
- **Interpenetration and jitter.** Keyframed rigs have no physics. Probe contact with sphere sets per
  actor and prop (EditableMesh vertices work), flag body / prop / floor contact, snaps, spikes and
  jitter, and penetration over 0.1 stud. Strikes stop at the surface and the struck body reacts;
  re-space or re-time the rest. Alternating "twin" offsets (+-9-12 deg on knees and elbows to stop
  frozen limbs) read as jitter: use smooth secondary motion. Measured causes: planted-foot IK on walks
  snapped knees 25-59 deg a frame at push-off; a hit-stop that freezes everyone makes any pose
  mid-transition snap at its end; a pose switch one frame before a cut is a visible snap; two arms
  crossing through a gap collide mid-swing (a lunge with the fists already out does not). A clean
  contact can still read wrong: solve two-person hits on what the LENS sees (each face and each
  landing fist visible) over the whole swing, not just the hit frame. A probe run restarted part-way
  never compares the pair at the restart: run the whole range in one sequence before claiming 0.
  Studio MCP can drop about half the replies of a long run of probe calls; the work still runs.
- **Occlusion and play-mode framing.** Shots that passed contact, teleport and head-in-frame checks
  were broken in play: the camera inside a hand, the subject's own arm over its face, the player's
  hair filling the frame, 4.5 s of white. A shot passes only when the camera-to-subject ray hits the
  subject first and it was looked at in play (freeze the playtest at that t, then `screen_capture`).
  Causes: the preview's Player stand-in is a bald block (the real avatar is bigger and has hair); the
  preview never runs the end-of-scene hand-back, so the last second of play can show the place
  instead of the scene (end on black); letterbox bars sized for 16:9 hid 25% of Studio's 2.42:1 view
  (size them from ViewportSize); an unknown face name blanked the whole head. Put cameras near the
  player's own body at 4+ studs, relative to the hand with `l=`.
- **Action beats on the face** (approved after a round of "just look like hes smiling and the flammes
  are dissapearing"). A face per stage of the action, the camera low and in front for the inhale;
  effect ribbons that taper and curl into the mouth corners and are eaten from the far end (soft
  ribbons, not shard meshes); eyes and mouth uncovered in 100% of samples (measure it); an attached
  circle 0.4 stud past the fingertips, square to the forearm, following the hand. A face drawn on a
  block head reads only at the right camera angle.
