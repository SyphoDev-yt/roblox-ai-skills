# Playable custom character: Blender mesh -> rigged, animated StarterCharacter

The route that made a playable cartoon animal (a rat in a vest and scarf, with a tail) in 2026-12. It was built,
rigged, animated, given clothes and a tail, colour-styled and played in Studio. The project's own build files are
not shipped with this skill; the steps and the measured traps below are the reusable part.

## 1. Build in Blender
- A-pose (arms about 56 degrees out), facing -Y, in studs, one baked texture atlas shared by every piece.
- **Split before rigging**, one GLB each:
  - body;
  - ears (the auto-setup's face rig folds them, so classify them **Rigid**);
  - a vest or other thin clothing shell (the body pokes through once the arms drop, so classify it **Layered**
    to get a WrapLayer);
  - scarf or other stiff accessory (Rigid);
  - tail (a skinned GLB with its own armature chain; keep it out of the auto-setup).
- **Fingers and toes:** use tapered segments with flattened tips and claws, not spheres. Round ones read as too
  round.
- **Gloves must be true mirror images**, with the thumb on the FRONT edge. The cross product of the arm direction
  and the side axis flips between the left and right arm, so multiply it by -s
  (`up = (d.cross(side) * -s).normalized()`). Without that, one palm faced up and the other down, and the thumbs
  pointed down.
- Write the body and clothing vertices to a file after every rebuild (for the arm check in section 3).

## 2. Upload and rig
- Upload the GLBs as **Model** and the atlas as **Image** (`scripts/upload_asset.py`), insert them with
  GetObjects, then run Studio MCP `auto_setup_avatar`. Use setup_type Development and align_front_angle true, and
  classify the pieces Body, Layered and Rigid as above.
- It takes 3-5 minutes and the tool call times out. Poll the workspace for `<name>_autosetup`.
- **The tool returns Rigid and Layered pieces as loose MeshParts** directly under the rig, and Rigid ones fall
  off. Wrap each one in an Accessory:
  1. Make the piece the Handle.
  2. Add an attachment named like the body attachment (HatAttachment, NeckAttachment, BodyFrontAttachment,
     WaistBackAttachment for the tail), with `CFrame = handle.CFrame:Inverse() * bodyAtt.WorldCFrame`.
  3. Call `Humanoid:AddAccessory`.
- **The auto-setup turns Rigid pieces around** (the ears came back facing backward and the scarf knot moved).
  Place them yourself from the source mesh. On the rat, Blender (x, y, z) mapped to (-x, z - 2.185, y) relative to
  the rig's HumanoidRootPart; the 2.185 is that character's own offset, so re-measure it for yours.
- **Every SurfaceAppearance needs matte maps.** The auto-setup's SurfaceAppearances have no roughness map, so the
  character comes out shiny and washed out. Add a white RoughnessMap and a black MetalnessMap.
- The rig drives its joints with **AnimationConstraints**, not Motor6D (roblox-animation trap 29). Joint frames
  are axis-aligned with the root, and the rest pose is the A-pose.

## 3. Animate it (roblox-animation has the traps: 44-48)
- Author in a virtual arms-down frame and convert each joint with `T = Qparent^-1 * R * Qchild`.
- Locomotion speed: the Animate script plays the run at `1.25 * (speed / 16) / heightScale`, where heightScale is
  HipHeight / 2. For the rat (HipHeight 1.18) that is 2.12x at WalkSpeed 16, so the run is authored for
  7.55 studs/s and the walk for 3.78.
- Rules for the arms:
  - Rest them relaxed at the sides, slightly bent. Paws-up in front is an occasional idle variant (weight 1
    against idle 4), never the default.
  - With hands at the sides the thumbs point forward. With paws raised in front, the palms face in and the
    thumbs point UP.
  - No elbow or arm may pass through the body or the clothing on any frame. Check it against the real mesh.
- **How the arm check works:**
  - Build a radial torso profile per height slice from the body and clothing vertices. Leave out anything
    wider than the torso proper (on the rat, |x| above 0.95, the elbow tufts), or it counts as torso.
    Interpolate across gaps instead of propagating the maximum.
  - Sample spheres down each arm: shoulder, upper arm, elbow, forearm, hand and fingers. Check them against the
    profile with a margin of 0.06, and check the samples near the shoulder against the scarf's point cloud only.
  - Where an arm still touches, raise its abduction for that frame and smooth the curve. On arms swung forward
    the nudge lifts the hand into the face, so for the run search for clean arm parameters instead.
  - Every clip should report zero arm overlap (allow 0.001 on a variant that holds the paws close).
  - Ellipsoid stand-ins for the torso missed elbows sinking in and arms crossing the scarf. Use the real
    vertices.
- **Tail:** drive the bones in `RunService.PreSimulation`. Each bone gets a spring yaw wave from base to tip, a lag
  against the turn rate, a pitch that streams out with speed, and a flick on jumps.
- **Point the character's Animate at your clips** from a LocalScript in StarterCharacterScripts (roblox-animation
  trap 44): Roblox replaces the character's own Animate at spawn.

## 4. Colour styles are a ColorMap swap
Every style baked onto the same UV atlas (max UV difference 0), so a style is just a ColorMap swap per
SurfaceAppearance: no re-rig and no new mesh. Compare styles on the character in Studio, standing and animating,
before choosing.

Measured lessons from that comparison:
- Light bands baked into a texture (a cel look) stay put while Roblox lights the model again on top, so on fur
  they read as blotches as the character turns. Cloth with hard folds carries baked bands well; fur does not.
- Hands as their own MeshParts under a glove give no seam at the wrist when the body and the clothes use
  different styles.

Cel ink outline in Roblox:
- A `Highlight` with FillTransparency 1 and a near-black outline gives a silhouette line that follows the
  animation. It costs nothing, but it has no inner lines, and Roblox draws at most 31 Highlights per client.
- A Blender inverted-hull ink (vertices pushed about 0.028 along the normals, faces reversed) would need a skinned
  hull mesh to deform with the rig. That has not been built.
- **Rendering an ink shell in Cycles** came out black twice. What fixed it:
  - Wire the Backfacing mix with Emission on input 1 and Transparent on input 2.
  - Set `transparent_max_bounces` to 128.
  - Make the shell visible to the camera only, not to shadow, diffuse, glossy, transmission or volume rays. While
    it cast shadows, the whole character rendered dark.

## 5. Showing a custom character
- **Studio edit mode draws joint and bone gizmos** on a rig made with AnimationConstraints, and deleting the
  constraints does not remove them. Show the character in play mode instead.
- In play mode, clone the rigs on the CLIENT, so the client simulates them, with HRPs unanchored. Then:
  - Drive them with `Humanoid:MoveTo` and pick idle, walk, run, jump or fall from their velocity, as the Animate
    script does.
  - Use `RunService:BindToRenderStep(..., Enum.RenderPriority.Last.Value)` for a fixed camera.
  - Set JumpHeight about 3 for the shot only; the default 7.2-stud jump throws a 4-stud character out of frame.
- `video_capture` stops at 30 s and its clip starts a few seconds BEFORE the call. Log your own timeline marks
  and cut one full loop out with ffmpeg; don't try to time the recording start.
- `screen_capture` does not show BillboardGuis. Put the labels in the recording with ffmpeg drawtext.

## Still open
- The animations used session-local KeyframeSequenceProvider ids. Upload them as Animation assets before
  publishing.
- The generated FaceControls have no expressions.
- The cel ink as a skinned hull mesh.
