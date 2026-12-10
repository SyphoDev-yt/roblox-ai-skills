# The creature route: built in Blender from volumes, painted from the reference (DEFAULT for creatures)

Built and measured on a test creature (a horned forest beast): 9,000 triangles, outline IoU 0.863 against the
reference from its own camera, reproduced from a clean copy of this skill the same day. A starting spec is in
`examples/forest_beast/params.json`.

It needs no GPU, no quota and no paid service: everything runs in headless Blender and Python.

## 1. Reference
One picture of the creature, whole body, plain background, side or slight three-quarter view (the forest beast was
side-on, facing left, turned about 24 degrees toward the viewer). Read `creature-design.md` first if you are
designing it: story -> biology -> appeal, head first, 70/30 masses.

```bash
python -P scripts/creature/measure.py ref reference.png W          # ref_mask.png + ref.json (subject box)
```

## 2. Find the camera (once)
Render the first blockout at az 0/12/24/36 x el 0/8/16 (`view.py ... sil <box>`) and keep the pair whose outline
matches best and whose near/far leg spacing matches the picture. Write az/el down: every later render uses them.

## 3. Build, measure, fix: at most 6 iterations
Copy `examples/forest_beast/params.json` and edit it. The spec (units are the build's; the beast used 1 = 100 px of
its reference, x = (px - 500) / 100, z = (ground_px - py) / 100, head toward -X, the camera side is -Y):

| key | what |
|---|---|
| `torso`, `head` | lists of ellipsoids `{"c": [x,y,z], "s": [sx,sy,sz], "rot": [rx,ry,rz], "k": stiffness}` |
| `snout` | capsule chain `[[x,y,z,r], ...]` (a trunk, a muzzle, a neck) |
| `legs` + `leg_w` | per leg `{"y": -1 or 1, "dx": stride, "pts": [[x,z,r], ...]}`, top to ground; each bone is 3 sub-capsules so it tapers |
| `tail` | capsule chain `[[x,z,r,(stiffness)], ...]` on the midline |
| `locks`, `spikes`, `tufts` | fur locks (soft ellipsoids), cones fused by the remesh, extra ellipsoids. Use sparingly (see lessons) |
| `horn` | `{"pts": [[x,y,z], ...], "r0", "r1"}` swept tube; the right horn is offset so they are not mirror copies |
| `ear`, `eye`, `hoof` | optional parts; hooves are cloven (two halves per leg) |
| `voxel`, `scale`, `xstretch`, `name` | remesh size (0.06), metres per unit (0.3), length stretch, object name |

```bash
blender -b --factory-startup --python-exit-code 1 --python scripts/creature/build_creature.py -- spec.json W 9000
blender -b --factory-startup --python scripts/creature/view.py -- W/creature.blend W/sil.png AZ EL sil X0,Y0,X1,Y1
blender -b --factory-startup --python scripts/creature/view.py -- W/creature.blend W/shade.png AZ EL shade X0,Y0,X1,Y1
blender -b --factory-startup --python scripts/creature/view.py -- W/creature.blend W/tq.png 60 15 shade centre
python -P scripts/creature/measure.py it W W/sil.png W/shade.png W/tq.png      # IoU, row/col runs, compare sheet
```

Each iteration: read the row and column runs, write the mismatch down in PIXELS ("head 35 px low, tail 30 px
low"), move masses, rebuild. Look at the compare sheet once. Most of the gain is moving big masses (forest beast:
0.75 -> 0.87 in 4 iterations); stop when it stops improving.

## 4. UV it and paint it with this skill's painter

```bash
blender --background --python scripts/mesh_pipeline.py -- --input W/creature.glb --outdir W/out --target-tris 9000 --no-bake
blender --background --python scripts/paint_texture.py -- --mesh W/out/low.glb --concept reference.png --describe   # read the regions
# write W/creature.paint.json: body, belly, horns, hooves, eyes... (stage 4b of SKILL.md)
blender --background --python scripts/paint_texture.py -- --mesh W/out/low.glb --spec W/creature.paint.json --outdir W/out
```

Render it beside the reference (`render_check.py`) and judge by eye. If a region came out wrong, name that
region's colour in the spec and paint once more. Fur and fine markings belong in the paint, not the geometry.

## 5. Into Roblox
Upload `W/out/low.glb` as a Model and `W/out/color.png` as an Image with `scripts/upload_asset.py`,
then insert and set the SurfaceAppearance (this skill's stage 5/6 and "TWO IDS PER ASSET").

**A creature the player controls** (rigged, clothed, animated) goes on from here to `playable-character.md`.

## Lessons from the build (all measured on the forest beast)
- Metaball surface radius = 0.574 x element radius at stiffness 2, threshold 0.6 (the script divides by it, so
  spec sizes are real surface sizes). Measure again if you change threshold or stiffness.
- Fur as geometry failed twice: cones read as THORNS, metaball locks hung off the chest as LUMPS. Fur belongs in the
  paint; keep geometry to masses, a few mane/tail locks at most ("say it or don't" at thumbnail size).
- Decimate is fine for a STATIC creature. For a rigged one, test `quadruped_rig.py` on it first (not tried on this
  route); a deforming mesh may need retopology.
- Workbench writes RGBA with alpha 254 unless `color_mode = 'RGB'`; a relative `render.filepath` lands on the drive
  root in a headless run. view.py handles both.
- measure.py does not depend on alpha, so an opaque render measures correctly.
- Same reference, same limits, built with and without anatomy and form rules (`creature-design.md`): outline IoU
  0.862 vs 0.847, but the version built with the rules looked clearly better by eye (hooves, horn roots, form). The
  number does not see form.
