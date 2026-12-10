# Open-source Roblox VFX packs: what the files actually contain (measured 2026-11-28)

`<library>` = your harvested library (LOCAL.md has its path). Paths like `<library>/os-packs-2026-11-28/` are where
`harvest_files.py` writes when you harvest your own copies of these files; they are not shipped. The packs are a REFERENCE set: their textures, meshes
and values are other artists' work, never shipped or sampled. Re-measure with `scripts/offline/harvest_files.py`.

Source: 22 open-source `.rbxl` / `.rbxm` files downloaded on 2026-11-28 (Marcid: Double Fire Slash, Lotus Slash,
Star Struck, Artemis Arrow Rain; Jaxelos: Cosmo, Star; slash blue, fancyslash, redcube, VFX Water, a character skill
remake, flame spell, water wheel, mesh flip, acid crescent, lava mesh wall, forces and reactors presets, others)
plus two `.blend` files. Read OFFLINE with Lune (no Studio): 2,955 ParticleEmitters, 182 Beams, 52 Trails,
345 MeshParts, 239 SpecialMeshes, 12 character animations, 1,327 texture ids, 190 mesh ids.
Every number below is counted from those files (`scripts/offline/stats.py`, `stats2.py`), not remembered.

## 1. The emitter settings pros use (2,955 emitters)

| Property | Measured | What it means for us |
|---|---|---|
| `LightInfluence` | 0 on 94% | Effects are self-lit. Always 0 unless the layer is meant to sit in world light |
| `Brightness` | median 10, p90 40, max 500; above 1 on 74% | **The colour is pushed with Brightness, not with additive stacking.** Our layers at Brightness 1 are 10x under |
| `LightEmission` | 0 on 50%, 1 on 28%, in between 12%, **negative on 10% (295)** | Half the layers are NOT additive. Body colour = LightEmission 0 + Brightness 10-40 (saturated, blooms, cannot wash to white by stacking) |
| Brightness by blend | LE 0: p50 10, p90 40. LE 1: p50 5, p90 12 | Additive layers get LESS brightness than alpha ones |
| Negative LightEmission | -1 (205), -2 (40), -5 (14), -10 (6); mid-grey to coloured, Brightness p50 25 | A darkening / contrast layer: flames ("Fir" x78), ground burn, halftone "Extra", specs. It is how fire gets a dark edge without a black sprite |
| Dark colour layers | 196 emitters with colour luminance < 0.12; 90% of them LE <= 0, Brightness 1, ZOffset 0 | The "dark copy under every bright stroke": same texture, black, non-additive, behind |
| Same-texture dark + bright pairs | 53 sibling pairs; same size (ratio p50 1.0, p90 1.25) | The outline is the SAME sprite in black, up to 1.25x bigger |
| `ZOffset` | non-zero on 63%; p50 0.2, p90 4, range -5 .. 40 | Layer order is authored, never left to chance |
| `Lifetime` (max) | p10 0.1, median 0.4, p90 1.15 s | Short. Most of a hit is over in under half a second |
| Emit model | `Enabled` true on only 4%; `EmitCount` attribute on 91% | Everything is a timed burst |
| `EmitCount` | median 1; 57% emit exactly 1; 82% emit 3 or fewer; p90 5; max 50 | **One big authored sprite per layer, many layers**, not many particles per layer |
| `EmitDelay` | non-zero on 30%; of those p50 0.4 s, p90 1.3 s, max 2.15 s | Cascades are authored per layer |
| `EmitDuration` | non-zero on 15% (p50 0.5 s) | A burst spread over a window |
| Orientation | FacingCamera 42%, **VelocityParallel 31%, VelocityPerpendicular 26%** | Over half the sprites are NOT billboards: stretched along travel, or lying flat (ground rings, slash discs) |
| `Squash` | non-zero on 34%; common Start -> End pairs: 1 -> 2, 0 -> 1, -1 -> 1, 2 -> 0 | Stretch is animated over life |
| Flipbooks | **50% of emitters** (1,485): Grid4x4 682, **Custom 678** (4x4 430, 4x2 78, 8x8 52, 3x4 39, 3x2 39, 2x2 36, 6x4 4), Grid2x2 65, Grid8x8 60; 94% OneShot; `FlipbookBlendFrames` left on (99%) | Half of all sprites are animated drawings that play once across the particle's life. Non-square sheets (4x2, 3x4) are normal. Lune 0.8.9 cannot read the Custom layout: `flipbook_fix.py` reads it from the raw chunks |
| `Shape` | Box 82%, Disc 17%, Sphere 0.1% | |
| `Drag` | non-zero on 38%, median 5, p90 10 | Fast out, hard stop |
| `Size` curve | grows over life 46%, rise-fall 24%, flat 16%, shrink 14%; median 4 keys, p90 20 keys | Size curves are baked easing curves (20 keys = an exported ease) |
| Size peak | median 5 studs (10 wide on screen), p90 26, max 76 | Big. A hit ring is 20-50 studs across |
| `Rotation` random | 60%; `RotSpeed` non-zero 34% | |
| `LockedToPart` | 27% | |
| Textures | 547 unique particle textures across 2,955 emitters; most-used one x82 | A personal kit of ~50-90 textures per effect set, reused with different settings |

Off-centre spec trick: 71 emitters named "OffCentered Spec": a tiny dot drawn AWAY from the centre of its
texture, RotSpeed about 250 deg/s, life 1.2 s, speed 70. Rotation makes each dot orbit, so straight-flying specs
curl like embers with no script.

## 2. Meshes (330 VFX MeshParts, 100 unique mesh ids)

- Material: Neon 68%, Plastic 32%. TextureID on 34%; SurfaceAppearance on 4%; resting Transparency 1 on 77%
  (templates are hidden and tweened in).
- **Start / End pairs: 202.** A Model holds a part named `Start` and a part named `End`; the runner tweens one
  mesh from Start's CFrame + Size to End's. End / Start size ratio: p10 0.6, median 1.9, p90 7.4. Rotation between
  them: median 90 deg, p90 180 deg. Model attributes: `EffectDuration` (0.45-0.7 s typical), `EmitDelay`,
  `EmitCount`, `EmitDuration`, `MinInitRot` / `MaxInitRot` (random start rotation, e.g. 0..360 on one axis),
  `Mesh_Scale_Curve`, `Part_CFrame_Curve`, `DestroyDelay`.
- The mesh vocabulary (see `<library>/os-packs-2026-11-28/sheets/meshes_top.jpg`): hemisphere dome (x86, the most used), half-sphere bowl,
  flat annulus ring, cone frustum (a shockwave wall), tall cylinder shell, **broken shard rings** (a ring cut into
  3-6 tapered blade fragments: the "wind" that spins round a slash), spike crowns (splash / burst), a tornado
  funnel of torn strips, crescents, a lotus flower.
- **Mesh flipbooks**: a mesh whose texture is swapped per frame (frames named 2, 3, 4 ... 10 in the files: an
  ink ring that erodes). "VFX Water" and "MEshFlipOpenSource" are built on it (folders `MeshFlipbooks`,
  `RenderTemplate`, `PartIcleProperties`).

## 3. Beams (182) and trails (52)

- Beams are slash ribbons and wind, not lasers: Width median 8.3 studs (p90 25), Segments median 20, curved
  54%, FaceCamera only 40% (flat ribbons that sit in the world), TextureMode Stretch 93%, TextureLength 0.5,
  TextureSpeed median 1.
- **Stacked: 2-5 beams between the same two attachments** (5 beams on 11 attachments, 4 on 10). A slash in
  "slash blue" is: `Clipping outlines` + `Chromatic Thick` (the dark / fringe back pair) and `Filled wind` +
  `Slight shards` + a detail ribbon (the coloured front).
- Blend: LightEmission 1 on 54%, 0 on 26%. Brightness median 10, p90 30.
- Animated by attributes, not by a script per effect: `EffectDuration` median 1.0 s (p90 1.4),
  `Width0_Start/End` (shrinks on 40, grows on 24, steady on 96), `Transparency_Scale_Start/End` (1 -> 2 on 105 of
  160: the whole ribbon fades by scaling its transparency curve), `Speed_Start/End`, `CurveSize0/1_Start/End`,
  `Length_Scale`, `Length_Texture`.
- Beam textures are DRAWN ribbons (see `<library>/os-packs-2026-11-28/sheets/tex_beam.jpg`): hard two-tone slash shapes with a dark outline,
  flat-colour chromatic stripes (pink + green), cel water with an ink line, torn fog. Not soft gradients.
- Trails: lifetime median 0.2 s, FaceCamera 81%; they ride a small invisible part flown along a bezier
  (`beambezier` attachments with `Points`, `Duration`, `Easing_Curve`).

## 4. The texture vocabulary (see `<library>/os-packs-2026-11-28/sheets/tex_particle_top.jpg`)

Hard-edged white shapes, tinted by Color: 4x4 cel flame sheets ("Fir"), 4x4 torn blob sheets, swirl-ring sheets
("winds"), spinning petals, crescents and thin arcs, shard starbursts ("Impact"), 4-point and many-point flares,
a narrow light-ray cone, soft round glows (the only soft things), thick and thin rings, a **halftone dot
sheet** ("Extra"), low-res pixelated smoke with chromatic fringing baked in, 8x8 ground-burn sheets.
Layer names tell the stack of a big hit: vignette lens circle, flower, circle flipbook, light ray, flare,
shockwave, chromatic fading circle, wavy smoke 4x4, shaded slash, wind, impact, lens flare, then a `specs`
group: specs, off-centred specs, low-res smoke, butterflies / petals, pronged stars, grey smoke, smoke hole.

## 5. How one move is laid out

One invisible anchored Part per beat (`PreExplosion`, `slash`, `slice`, `impact`, `explosion`, `ground`,
`step`), 4-30 emitters on attachments under it, every emitter carrying its own delay / count / duration. A big hit
is 25-30 emitters, about 230 particles in total, 2 s long. The character rig carries attachments on the limbs
(`Right Arm/charge`, `Torso/right`) so effects ride the body. Camera work is a keyframed camera rig (`Cam` model
with `CamPart` + `FovPart`), baked at 60 keys per second.

## 6. What this changes in our process

1. **Colour from Brightness.** Body layers: LightEmission 0, LightInfluence 0, Brightness 8-25. Additive
   accents: LightEmission 1, Brightness 3-8. This is the fix for "stacked additive glow washes cel colour to white".
2. **Every bright stroke gets its backing**: same texture, black (or the darkest palette tone), LightEmission 0
   or -1, up to 1.25x size, lower ZOffset.
3. **Negative LightEmission is a tool** for flame edges, ground burn and halftone shade.
4. **Few particles, many layers.** EmitCount 1-3 per layer, 20-30 layers for a big hit, each with its own delay.
5. **Non-billboard orientation for anything with direction or a ground plane**; animate Squash.
6. **Meshes as Start -> End tweens** from a small set of shapes (dome, bowl, annulus, frustum, shard ring, spike
   crown), random start rotation, 0.45-0.7 s.
7. **Slashes are stacked curved beams** with drawn ribbon textures, faded by a transparency scale.
8. **Off-centre specs** for curling embers.
9. **Harvest offline.** `.rbxl` / `.rbxm` files are read with Lune directly: no Studio, no insert, no ownership
   problem, and the packs' own EmitCount / EmitDelay attributes replace the guessed emit counts.

## 7. The animations (12 character clips + 4 camera clips, all R6)

Baked at 60 keys per second by Moon Animator (Linear between keys), 1.5-6.1 s long. Measured per clip
(`<library>/os-packs-2026-11-28/anims/_index.json`): strike peaks of 4,700-10,800 deg/s (a 90 degree swing inside one or two frames),
25-50 "snap" steps (over 900 deg/s) per clip, and almost no true holds (hold share 0-0.23): poses drift instead of
freezing. Root dashes reach 200-430 studs/s for a frame or two (teleport-style dashes). Only one clip carries
KeyframeMarkers (`Start`, `ShootCharge`, `ShootMesh`, `CurvedArrow`): effects are cued by time, from the VFX
timeline, not from markers. The camera is a rig (`Cam` model: `CamPart`, `FovPart`) animated like a character, peak
turn 600-800 deg/s. The two Blender files are two more R6 practice clips (see `<library>/os-packs-2026-11-28/report_blend.md`).

## 8. Replaying a pack effect in the sim

`scripts/offline/os_to_sim.py <effect.json>` turns a harvested effect into a sim effect with the pack's own delays,
counts and beam tweens (textures are the 420 px previews; meshes and bezier trails are not carried). Five were
replayed on 2026-11-28 (`<library>/os-packs-2026-11-28/sheets/sim_os_combined.jpg`). What it showed:
- The layering reads at once: a hit is a white-hot core for the first 0.15 s, coloured shapes round it, rings by
  0.4 s, specs alone from 0.7 s, empty by 1.6 s.
- Without the stage option `"brightness": "studio"` the sim clips Brightness above 1 to white (the replays on the
  sheet were made before the calibration). With it, pack values render close to Studio: see section 9.

## 9. Calibration against Studio (run 2026-11-28 in a blank Baseplate)

| Brightness | purple (0.66, 0.37, 1), LightEmission 0, dark backdrop | orange (1, 0.42, 0.12) |
|---|---|---|
| 1 | 34, 27, 80 | 80, 40, 25 |
| 3 | 85, 52, 154 | 155, 71, 30 |
| 5 | 128, 76, 195 | 190, 94, 36 |
| 10 | 178, 112, 230 | 228, 134, 46 |
| 25 | 227, 168, 251 | 251, 190, 68 |
| 40 | 243, 196, 254 | 254, 214, 84 |

(Displayed sRGB at the core of a soft stock particle whose alpha fits to 0.32; default Baseplate lighting, bloom
intensity 1 / size 24 / threshold 2, Atmosphere density 0.) LightEmission 1 on the same cells is only slightly
brighter (63, 49, 118 at Brightness 1). LightEmission -1 is slightly darker on the dark backdrop (42, 24, 82) and much
darker on a pale one (93, 74, 152 over a backdrop of 129, 153, 187, where LightEmission 0 gives 144, 135, 201).
Fit and sim option: SKILL.md, "Brightness is CALIBRATED against Studio". Still open: Neon mesh brightness, and a
fully opaque test texture to pin the gain / alpha split (the fit ties them together).

## 10. How the packs are driven (their scripts, read as text; full report `<library>/os-packs-2026-11-28/report_scripts.md`)

- **Two runtimes.** ForgeVFX / EmitModule (zilibobi's VFX Forge plugin; redcube and slash blue carry the older
  copy, fancyslash the newest) and Part-Icles (VFX Water: a CPU particle engine that clones a `RenderTemplate` mesh
  per particle). 10 packs with no script still carry ForgeVFX attributes: the attributes ARE the format.
- **Emit attributes.** `EmitDelay` = wait, `EmitCount` = one `:Emit(n)`, `EmitDuration` = keep `Enabled` on for that
  long after the burst. In the newest ForgeVFX an emitter with no `EmitCount` is skipped.
- **Two timing styles.** Script-timed packs keep `EmitDelay` 0 and fire each beat part from code (fancyslash,
  redcube, slash blue, Lotus); self-timed packs put the whole cascade in `EmitDelay` (Star Struck median 0.35 s,
  flame spell 1.1 s, Cosmo 2.0 s).
- **Chaining is event-relative:** child folders `EmitOnFinish` and `EmitOnImpact` fire when the parent ends or a
  projectile lands, not at a timeline offset.
- **Mesh tween = two poses, six channels, one curve per channel**: CFrame offset, size, transparency, rot speed,
  SpecialMesh scale, and per decal transparency / colour / flipbook frame, all over `EffectDuration`
  (p10 0.2, median 0.5, p90 1.95 s), always ending at transparency 1. Plus random spread and random initial rotation.
- **Easing** is a multi-point cubic bezier stored as a binary attribute `<Channel>_Curve`; the default is ease-out
  cubic (0.215, 0.61, 0.355, 1).
- **Beam fade formula.** The authored transparency sequence is kept and scaled as a whole: for scale s and key v,
  `v' = v + (1 - v)(s - 1)` when s > 1. So s = 2 is invisible everywhere and the soft ends keep their shape while it
  fades. `TextureSpeed`, widths, curve sizes and texture length are plain lerps over `EffectDuration`.
- **Retime rule** (play an effect f times faster): speed x f, lifetime / f, acceleration x f^2, drag x f, rate x f.
- **Flipbook rates:** 16 frames typical at 12-18 fps (40 in fancyslash); 30 fps in Part-Icles.
- **Pools:** ForgeVFX shares 150 parts and pre-pins textures on 360 decals so nothing pops in on first use.
- **Ground effects** raycast the floor and inherit its colour (`UseGroundColor`, `GrassColor`, `MaterialIgnore`).

### Licences found in the files (they decide what may be used where)

| What | Licence text in the file | Consequence |
|---|---|---|
| ForgeVFX / EmitModule code | VFX Forge Developer License 1.0 / 1.1, (c) 2025 zilibobi: use only inside the runtime of a Roblox experience, not in a plugin, tool or test harness; derivatives keep the licence | Port the ideas and attribute names. Never copy its code into this skill's generators or kits |
| Marcid Lotus Slash | CC BY-NC 4.0, "for educational and study purposes only", credit required, no revenue | Study only. Nothing from it goes into a monetised game |
| Promise, Shake modules | MIT | Reusable with the notice |
| Part-Icles, Jaxelos, the skill remake, the other Marcid packs, the rest | no licence text in the files | Unknown: treat as reference only until the creator's terms are read |

Safety check of all 154 script files: no `require(<id>)`, `loadstring`, `getfenv`, HTTP calls, marketplace or teleport
calls, remotes or obfuscation found.
