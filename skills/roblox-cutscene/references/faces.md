# Face spec (scripts/faces.py)

```json
{
  "<character>": {
    "skin": [234, 184, 146],
    "base": {"eyes": {...}, "brows": {...}, "mouth": "flat", "extras": []},
    "expressions": {"<name>": {"eyes": {...}, "brows": {...}, "mouth": "...", "extras": [...]}}
  }
}
```

Expressions override `base` one level deep (`eyes`/`brows` keys merge; `mouth`/`extras` replace).
`new_project.py` writes a sample spec for one original character (`hero`, five expressions)
to start from. File names are `<character>_<expression>.png`; the DSL looks them up as
`actor.face(t, "<expression>")` for actor `<Character>` (case-insensitive).

## eyes
| Field | Default | Meaning |
|---|---|---|
| iris | [[20,20,28],[70,70,90]] | top and bottom colour of the iris gradient |
| lid | 0.15 | 0 wide open .. 0.5 heavy-lidded (cold, tired, angry) |
| tilt | 6 | raises outer corners (sharper look); negative droops (hurt, sad) |
| w, h | 96, 100 | eye size (narrow, cold eyes: h 90) |
| pupil | round | round, small (shock, rage), slit (beast mode) |
| lash | 13 | upper lash weight |
| iris_scale | 1.0 | < 1 = shrunken iris (shock) |
| closed | - | "happy" (^ ^) or "squeeze" (> <) both eyes; closed_left / closed_right for one |
| dy | 0 | vertical nudge |
| style | anime | `dot` = gag-style blank oval eyes; `none` = no eyes (covered by an accessory) |
| left / right | - | a dict of eye fields for one eye only (two different eyes) |
| lash_color | - | pale lashes (white-haired characters), drawn with a grey edge |

## brows
`angle` (+ angry, inner end down; - worried), `angle_left`/`angle_right`, `thick` (12),
`y` (72 above the eyes), `raise`, `show` (false hides them).

## mouth
flat, frown, smirk, smile, grin, wide_grin (villain), shout, snarl (fangs), clench, gasp.

## extras
whiskers, whiskers_heavy, blush, sweat, vein (anger mark), cheeks (round blush), freckles,
scar_left (stitched scar under an eye), scar_eye (vertical scar through an eye), tear_lines.

## Rules
- Draw 4-5 expressions per character, chosen by story beat: calm/attitude, shout, hurt,
  power-up eyes, ending. The swap at the power-up IS the reversal made visible.
- Judge on `sheet.png`, then on a real head in an edit-mode ECU frame (the decal stretches over
  the R6 head mesh; features sit slightly above centre).
- Upload as Image with `upload_images.py` (idempotent).

## Resolution and swaps (measured over two review rounds)
- faces.py renders 1024 px (Roblox's upload max) at 8x supersampling. 512 px faces read soft in
  every close-up while clothing stayed sharp: judge faces on a full-size frame, never a tile.
- The engine stacks every expression an actor uses as its own Decal on the head at setup and a
  swap only flips which one is opaque. Swapping `Texture` on one decal came up blurry for a moment
  (texture resolution streams by on-screen size), so do not "simplify" that back.

## Fixed faces with mood overlays (faceLayers)

When a rig already comes with a face (a rig pack's faces folder, or a Creator Store decal the user
picked) use it as-is and layer generic mood marks over it instead of drawing new faces:

    sc.face_layers = {"Captain": True, ...}       # set BEFORE any actor.face() call
    CP.face(t, "menace")                          # overlay on; "neutral" = no overlay

The rig's own `face` decal stays on; each expression is an overlay image (ZIndex 3) toggled on top.
Overlays are universal shorthand only: shadowed eyes, the four-arc anger mark, gloom lines + sweat
drop, strain sweat, a power-glow rim. Draw each once as a transparent 1024 px PNG named
`<character>_<expression>.png` (any image editor or a short Pillow script) and upload them with
`upload_images.py`.
Store decal ids wrap a different image id: load the decal with `game:GetObjects("rbxassetid://ID")`
and use its `Texture`. Never hand-draw a named franchise character's face from reference: use the
user's pack or store decals they choose, or design an original character.

## Faces the user supplies (a grid sheet)

`scripts/cut_sheet.py sheet.png faces/expr --rows a,b --cols neutral,angry,...` cuts a characters x
expressions sheet into 512 px transparent decals (grid auto-detected; alpha recovered from the flat
background; white line fringes and, with `--white-fill`, a white face fill removed). Cut neutral
from the same sheet as the rest, so a swap never changes the drawing underneath. Upload, load the
ids, keep `face_layers` empty. Then render every face on its real head at close-up distance:
caps and masks cover drawn eyes, and lifting the accessory's weld C0 (0.1-0.25 studs) fixes it
without touching the art. Check close-ups after: a hat brim hides eyes from any camera above the
eye line, and a running arm crosses a side close-up (keep cameras on the established side; accept
a brief crossing over breaking the 180 line).
