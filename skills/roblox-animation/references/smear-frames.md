# Smear frames: a one-frame 2D drawing in place of a fast limb

An anime technique (built in Blender and tested in Studio 2026-11-11). On the
single fastest frame of a move, the limb is hidden and a flat, unlit 2D drawing is shown where it travels. The eye
reads it as speed and snap; nobody sees the drawing itself. Use it on punches, kicks, slashes and pose swaps. It is
OPTIONAL: offer it when a move reads soft or the user asks for an anime look.

## The rule set

- **One animation frame (1/30 s), on the in-between.** Key the wind-up and the landed pose 2 frames apart; the
  smear sits on the frame between them. The frame after is the clean landed pose.
- **Hide the limb, keep its shadow.** In Blender make it invisible to the camera only. In Roblox set the limb's
  parts Transparency 1 for the hold and put them back.
- **Every drawing is a strip stack:** the limb's outline cut into thin strips along its direction of travel, each
  strip its own length, so the ends are torn and stair-stepped. Body end of the stack in the body's colour, the
  rest in the limb's colour. Flat, unlit. Optional ink line for a cel look, same width as the body's ink.
- **Three drawings:**
  - *Streak* (punch, kick): the limb stretched along its own axis, from behind the shoulder to past the fist.
  - *Swirl* (pose swap, spin): 3 ghosts of each fast limb spread over its swing, plus thin pointed arcs along the
    measured paths of the foot and hand. Head and torso stay 3D.
  - *Fringe* (the frame after): the limb stays 3D; short teeth on its trailing edge only, where background shows
    behind that edge.
- **Known looseness:** the swirl and fringe are looser than the streak (ghosts bunch under the hips; teeth are
  short). Say so when delivering those two.

## In a game (v2, tested in a Studio playtest 2026-11-11)

`references/SmearFX.luau` (client ModuleScript). The streak is built from the limb ITSELF, so it matches any
avatar with no setup: skin, shirt sleeve and anything riding inside the limb part.

```lua
-- spec: "markers": [{"name": "Smear", "t": <time of the in-between frame>}]   (to_roblox.py writes the marker)
local smear = SmearFX.prepare({ limb = character["Right Arm"], character = character })  -- when the move starts
track:GetMarkerReachedSignal("Smear"):Connect(function()
    smear.play()        -- yields for the one frame; smear.destroy() when the move is over
end)
```

**Prepare early, play on the marker.** A GUI built on the marker itself first draws 1-3 render frames late, and
for those frames the limb was hidden with nothing in its place (seen only by tiling every recorded frame at 60
fps; the fired/frames/armBack numbers all passed). `prepare()` builds the stack invisible and keeps it on the limb
each frame; `play()` only flips it visible and hides the limb. `SmearFX.streak(o)` still exists as a one-call
version but shows the smear 3 frames late. For a new tear each punch, destroy and prepare again after each play.

How it is built:
- An invisible card Part faces the camera and is turned IN 3D to the streak's angle; a SurfaceGui on it is never
  rotated, so `ClipsDescendants` works (Roblox does not clip rotated GUI).
- Each strip is 3 clipped rows; each row holds a ViewportFrame showing a copy of the limb STRETCHED along its
  length (Size.Y x (1 + trail + lead)), seen by a 3 degree camera along the real camera's direction. Rows of one
  strip are cut shorter toward its edges: the stepped, torn tip. The model in the viewport gets the character's
  Shirt / Pants / BodyColors and a Humanoid, so classic clothing draws on the stretched limb.
- Ink: a dark Frame behind every row, grown by the ink width (0.04 studs). Together they outline the whole stack.
- Strip numbers are the Blender drawing's: thickness 0.07-0.17 of the limb's width, trail 0.4-1.15 limb lengths,
  lead 0.02-0.26. `cframe` lets the caller draw it at the nearly-landed pose (0.83 of the way), as the study does.

Measured (60 fps playtest): on the player's own avatar as R6 (patterned shirt, 2 accessories) the marker fired
every loop, the smear was up 0.036 s (3 render frames = one 30 fps animation frame), 21-33 rows, the arm was back
after every one, and the held frame shows the sleeve's pattern stretched along the streak. The same on the grey
block dummy, which matches the Blender cel frame (grey sleeve into white, ink line, stepped ends).

What the tests taught:
- **A ViewportFrame draws NOTHING in a SurfaceGui parented in the world** (not even its background). Parent the
  SurfaceGui to PlayerGui with `Adornee = card`. Plain Frames drew either way, which hid the cause.
- **The Studio MCP `screen_capture` does not draw GUIs.** Verify with a background window capture (ffmpeg
  `gfxcapture`, no fronting) and with numbers written to an attribute (fired, frames shown, limb restored).
- **To look at a one-frame effect, freeze it:** on the marker `track:AdjustSpeed(0)` and hold the smear for some
  seconds (the test's `SmearHold` attribute). When something does not draw, change a third of the rows each way in
  one live call and take ONE capture.
- Standard R6 joints carry a rotation in C0/C1: a pose written in the parent part's axes is converted with
  `C0.Rotation:Inverse() * R * C0.Rotation` (the test does this, and runs on the block dummy and a real avatar).
- Not covered yet: 3D layered clothing and accessories welded outside the limb part are hidden with the limb but
  not drawn in the streak; R15 (three parts per arm) needs the streak built from the three parts; only the streak
  exists for Roblox (swirl and fringe are Blender-only). The viewport's lighting is its own, a little darker than
  the scene.
- 21-33 ViewportFrames live for one frame. Fine for one fighter; pool them before using it on many at once.
- It runs on the client that sees it. For other players' characters, fire it from the same marker on each client.

### Teeth, ghosts and arcs in a game (the run; tested in a Studio playtest 2026-11-11)

`SmearFX.stack({limb, character})` and `SmearFX.arcs()`; the worked example is `references/SmearRun.client.luau`
(the study's 18-frame run on the block dummy or the player's avatar; attributes `SmearRig`, `SmearSlow`,
`SmearHoldFrame`). One stack per limb half, built once.
- `stack.show{mode="teeth", cf, dir, y0, y1, trail, th, drop}`: the limb stays 3D; pointed flat bars behind its
  trailing edge. `mode="ghost"`: the limb is hidden and ONE ViewportFrame shows a picture of the real limb at a
  sample pose, with torn bars on both edges and ink rows behind. Bars are flat colour (`limb.Color`,
  `upperColor` for a sleeve); only the ghost's body carries the real texture.
- `arcs.show{ {points, width, color, ...} }`: thin pointed arcs along a measured path (foot, hand, knee).
- **Ink only against the background**: the black outline must not paint where the drawing is over the character,
  so the smear blends into the body seamlessly. Pass `cover` (the torso, head, limbs still on
  screen, and for a swirl every OTHER ghost): the ink is cut wherever a drawing lies over them, so the swirl is
  one shape with one outline. `SmearFX.prepare` (the streak) takes `cover` too. Never ink a drawing over the body.
- Cards sit in the world at the limb's depth (not always-on-top), so nearer body parts cover them.
- The caller gives the sample poses (the test computes them by forward kinematics from its own pose table).

What this test taught (each one cost a wrong take):
- **~100 small ViewportFrames changed in one frame do not all redraw**: they showed empty, leaving black ink
  slabs. One ViewportFrame per ghost redraws on the frame. (The streak's 21-33 were fine.)
- **`PoseEasingStyle.Constant` shows the NEXT keyframe's pose** between two keyframes. For a stepped animation
  store frame s's pose on the keyframe at the END of frame s. Until this was found everything looked a frame late.
- **Do not time a one-frame drawing off the marker signal**: it fires a step after the pose has changed.
- **Let the script own the clock** for frame-exact work: `track:AdjustSpeed(0)`, and on each new animation frame
  set `track.TimePosition` first and make the Transparency / GUI changes ONE render frame later; a scrubbed pose
  reaches the screen a render frame after a property change made on the same step.
- **At 60 fps a 30 fps frame is exactly 2 renders**: add 0.25 before flooring the frame number, or frames last
  1 or 3 renders.
- **A window capture (gfxcapture) drops about 1 frame in 6** at full speed, which reads as "the smear lasted one
  frame". Record at quarter speed (`SmearSlow = 4`), tile the RAW frames, and make the real-time cut from every
  4th frame. Engine-side counters all read correct while the picture was wrong, and the reverse.
- Not covered: torso patches of the Blender swirl, specks, R15, layered clothing; the small teeth on frame 7
  did not show in the final take (speed threshold); the swirl ghosts use sample poses the caller supplies.

### M1 / M2 combos (tested in a Studio playtest 2026-11-11)

`references/SmearCombo.client.luau`: M1 string jab -> cross -> body hook -> front kick; M2 heavy = uppercut (idle
or after 1 M1) or roundhouse (after 2-3 M1s). Mouse buttons drive it; `SmearDemo = true` plays a loop of combos.
- **Which drawing:** a THRUST (jab, cross, hook, front kick: the limb travels along itself) gets the streak; a
  SWEEP (uppercut, roundhouse: the limb travels across itself) gets three ghosts of the limb plus arcs along its
  end. The frame after every hit gets teeth on whatever moved.
- One track holds every move end to end and the script scrubs it, so cancelling into the next move is just a
  jump to its wind-up frame. One press is buffered until the move's `cancel` frame.
- A streak is BUILT (`prepare{manual = true}`) three frames before its hit, `arm()`ed so it follows the
  nearly-landed pose, `show()`n on the frame, then `hide()` + `destroy()`. Do not keep one per limb alive:
  with ~120 ViewportFrames in existence (even in disabled GUIs) the sweep ghosts rendered faint and see-through
  in motion, though a frozen frame looked solid. Keep the live count near the 12 stack viewports.
- `SmearInk = 0` (or `ink = 0` on stack / prepare / arcs) draws no outline at all.
- **A Highlight outline draws THROUGH world GUIs**: switch it off for the frame a sweep is drawn over the body.
- Poses are written as in rig_anim.py (lean/roll/yaw, per-limb forward/outward/inward) and converted in the file.
- Not covered: no target, hitboxes, damage, hit-stop or sound; R6 only; each limb's streak has one fixed tear.

**Drawn flipbooks tinted by colour** (for the swirl, the fringe, or any hand-drawn smear): draw the frames in
white with the ink baked in, upload them, show one per frame as an ImageLabel and set `ImageColor3` (or a
UIGradient along the streak) from the limb's colours. Ink stays dark because tint multiplies. It gives the exact
drawn shapes but only flat colour, not the sleeve's pattern, and it needs an image upload. Not built yet.

## In Blender (renders for b-roll or cutscenes)

The Blender pipeline that drew the original drawings is not shipped with this skill. How it worked, if you build
your own: list the smear events per shot; measure each limb's projected corners over sub-steps of the motion; draw
the strip stacks from those outlines; show each drawing on a camera-locked card for its one frame. Cel look =
emission bands from normal . light plus an inverted-hull ink shell. (The Luau files mention `rig_anim.py`, the
study's pose table; their poses are already converted inside each file.)

- **Render with no animation data.** Keys baked before rendering are re-evaluated by `render()` and moved the body
  0.38 studs off its cards, exit code 0. Set each frame's pose directly; bake keys only when saving the .blend.
- When a 2D card looks detached from its limb, draw the measured outlines over the render before changing the
  drawing code.
- Cycles on the CPU while Roblox Studio is open.
