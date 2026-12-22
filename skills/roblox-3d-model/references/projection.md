# The projection route (stage 4b, texture_bake.py): what broke, the fixes, the limits

### Stage 4b was broken, and how it was fixed

The first version ran, reported healthy numbers, and produced a map that was
**visually wrong**: a cow with its face smeared across its flank, a pig dark grey
over most of its body. Its own report said `looks_projected: true`, colour
variation 2.95, alignment IoU 0.62, `alignment_trustworthy: true`.

**Those statistics measured that SOMETHING was projected, not that it landed in
the right place.** That is the lesson worth carrying; the four defects behind it
are worth carrying too, because three of them are shaped like bugs you will write
again.

| # | Defect | How it showed up |
|---|---|---|
| 1 | the subject mask covered **90.4%** of the concept and its bbox was the whole frame | a concept has a **vignette**, so a corner-sampled background colour with a global threshold reads the lighter centre as subject. Every silhouette score was then the mesh compared to **a filled square**, which is why all eight views tied within 0.02 |
| 2 | nothing ever checked the mask | the failure was silent and confident |
| 3 | the projector was framed on the **mesh** (`radius * 2.2`) and not on the concept | about 0.10 frame off in x, hanging 0.055 below the pig, so **31% of the pig's front-facing surface sampled background**. That is the grey |
| 4 | one camera cannot texture an animal | a surface edge-on to the projector gets a colour stretched along the view axis. All eight single-camera trials put a snout across the flank |

**Defect 3 is the one to remember.** The old code already knew framing was the
problem: `_normalise()` crops both silhouettes to their bounding boxes before
comparing, with a docstring explaining exactly why. **The fix had been applied to
the measurement and never to the thing being measured.**

The fixes, in `scripts/texture_bake.py`:

- **border flood fill with a local tolerance** for the mask, so it follows a
  gradient instead of fighting it. Pig: fill 0.275, correct bbox
- **`check_mask()`**, which refuses a mask over 60% or under 3%, or one whose
  bbox spans the frame. Six lines, and it converts a silent wrong answer into a
  loud failure
- **`fit_projector()`**, which moves and zooms the camera in a measured loop
  until the mesh silhouette bbox sits on the concept subject bbox. Measured in a
  loop rather than solved in one step, because the sign conventions for an ortho
  shift are easy to get backwards and a wrong sign is invisible in the output
- **a second projector**, camera A spun 180 degrees about the object's vertical
  axis, sampling the concept **mirrored in u**, blended by which way each surface
  faces. On a bilaterally symmetric animal that is the correct far side for free.
  **The mirror is load-bearing**: without it the second projector paints the face
  onto the rump. Camera B is **derived** from camera A rather than fitted
  separately, because two independent fits both scored 0.992 and still disagreed
  about which end was the head
- **a confidence fade**: where `|normal . view axis|` is near zero neither
  projector knows anything, so the shader falls back to the subject's median
  colour instead of painting a stretched sample
- **view selection scored AFTER fitting.** Unfitted silhouette IoU is dominated
  by framing: the pig spread only 0.066 across all eight candidates. Fitting
  first takes the cow's spread from 0.11 to 0.25

**Measured after the rebuild:**

| | pig | cow |
|---|---|---|
| subject mask fill (was 0.904) | 0.275 | 0.235 |
| projector bbox IoU | 0.988 | 0.810 |
| surface landing on the subject (was 69%) | 81% | 76% |

**What still cannot be done here.** A silhouette cannot tell a mirror pair apart:
the pig's top two candidates scored 0.7523 and 0.7515, and `+X` and `-X` produce
byte-identical bounding boxes. Do not try to solve that statistically. The run
sets `ambiguous_view` and prints the command to render the pair; **look at it.**
That is this stage's version of the 2D gate, applied to the one decision no
number in it can make.

```bash
"$BLENDER" --background \
  --python scripts/pair_sheet.py -- --mesh work/out/low.glb \
  --color work/out/color.png --concept work/concept.png --view=-X+Y --out pair.png
```

The report no longer carries a boolean claiming the texture is good. It carries
`pct_landing_on_subject`, which measures whether the colour landed in the right
place, and `requires_visual_check: true`, which is always true.

**Thresholds are provisional.** They rest on two assets and **no measured
failure**: pig 0.988 and cow 0.810 both look right, so the hard fail sits at 0.70
with a warning band above it. Do not tighten either number without a measured bad
case, and never tighten one to make a run go green.

**Still baked in, and not fixed:** the concept's specular highlights. The maps
carry the concept's shine, which is wrong for a `SurfaceAppearance ColorMap` and
reads as a light streak along the back. Acceptable at Roblox scale, worth fixing
if these ever get used close up.
