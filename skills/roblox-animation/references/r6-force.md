# R6 with force: slides, commitment, honest legs

Read before keying ANY R6 combat move, guard, crouch or locomotion clip. Written 2026-12-01 after a
side-by-side test on Roblox's real R6 rig: the same jab built the old way
(rotations only, RootJoint bob) and the slide way. The old jab reached **2.47 studs** with a 40°
torso turn and a 0.20 drop, and its guard looked almost the same as its hit. The slide jab reached
**3.33 studs** with a 52° turn and a 0.43 drop, had a real hands-at-the-face guard, and read as a
punch. The slide way won by eye, so it is now how this skill does R6.

Ideas and reference numbers learned from VuxSussy/ultimate-r6-animation-design (GitHub, no
licence: nothing was copied, everything below is restated in this skill's own terms, and its clips,
code and files must not be shipped in anything sold).

## 1. The one idea: a Pose CFrame has a position, and on R6 that position is your elbow

`world(Part1) = Part0 * C0 * Transform * C1:Inverse()` and a `Pose.CFrame` IS the Transform, with
rotation AND position. The Animator plays the position every frame, so a limb can slide a short way
out of its socket. On a rig with no elbows, knees, spine or shoulder blades, that slide stands in
for all of them:

- a punch throws the shoulder forward along the punch line (the shoulder blade reaching)
- a guard pulls the arm back and in, so the fist sits at the chin instead of the whole straight arm
  sticking out in front (R6 cannot fold an arm; it CAN slide a raised arm back)
- a crouch rides the front leg up into the torso (the knee bending)

In `r6_joint.py` semantics this is the `pos` field, which already exists on every joint, not just
RootJoint: `pos = [dx, dy, dz]` in the PARENT's axes (+X right, +Y up, -Z forward). Shoulder thrown
forward 0.75 = `"Left Shoulder": {"swing": .., "pos": [0, 0, -0.75]}`. Leg riding 0.6 up into the
torso = `"Left Hip": {"pos": [0, 0.6, 0]}`.

Hit boxes are unaffected: gameplay reads the HumanoidRootPart on the server, never the drawn limbs.

### Slide budgets (keep them short: "a short way out", not a broken rig)

| Part | Max | Typical use |
|---|---|---|
| arm | 1.0 stud | punch +0.6 to 0.9 along the punch; guard 0.15 to 0.2; rear hand 0.1 inward; recoil 0.25 back |
| leg | 1.5 studs | mostly UP into the torso when the body drops; a kick 0.6 out of the hip |
| head | 0.15 stud | effectively rotation only; never slide the head off the neck |

- Slide ALONG the motion. Across it reads as a dislocated limb.
- Slides ease like angles. 0.8 stud in 2 frames pops; give it the strike window.
- Creator Store packs throw arms 1.3 to 3.9 studs (visible). That reads as broken; stop at 1.0
  unless the user asks for more.

## 2. The body commits (the "timid" check)

A straight punch is timid if the torso barely turns and the fist stops near the body. Targets,
measured from R6 punch packs on the Creator Store and confirmed in the 2026-12-01 test:

| At the hit | Minimum | Reference range |
|---|---|---|
| torso turn into the punch | 40° | 30 to 110° (typical 30 to 70) |
| fist in front of the HumanoidRootPart | 2.8 studs | 2.3 to 4.2 (typical ~3) |
| torso lean | 20° | 20 to 40 |
| body drop / lunge (RootJoint pos) | 0.4 / 0.4 stud | 0.06 to 0.97 / 0 to 0.65 |
| striking shoulder slide | 0.6 stud | 0.5 to 1.0 |

Measure it on the real rig: fist = Left/Right Arm CFrame * (0, -1, 0), read in HRP object space;
`-Z` is the reach. If the reach is under 2.8 or the turn under 40, it is not done.

Direction: orthodox jab and lead hook turn the shoulders clockwise (torso turn negative in
r6_joint terms); cross, rear uppercut and rear kick turn them counter-clockwise. Backwards gives a
hook that never crosses the centre line.

## 3. Timing: hang, then snap

The old rule here (five poses, ease in to the strike) is right but not enough. What makes a light
punch hit hard is CONTRAST:

1. Load 4 to 6 frames (60 fps), sitting back and drawing the fist in, still creeping (a frozen
   chamber reads as a stall). The load goes OPPOSITE the strike.
2. Release in 2 to 3 frames (3 to 5 for heavier moves).
3. Contact with the whole body behind it: turn 45 to 60°, lean 20 to 28°, lunge 0.4 to 0.6, shoulder
   thrown 0.6 to 0.9, front leg steps, back leg stretches long, and the REAR hand yanks back to the
   chin as the lead fires.
4. Arrive with a tiny overshoot and settle back (a lurch, not a glide).
5. Hold 6 to 10 frames, creeping. A key needs 4 to 6 frames on screen to read at all.
6. Snap home to guard over 6 to 8 frames. A slow drift back gives the power away.

- The hit lands 20 to 50% through the move: about a third for a chained M1 string, about half for a
  single heavy move (packs sit near 50% and put the weight in the recovery).
- Make a move SHORTER, never faster: cut holds and recovery, never the strike frames.
- Weight is uneven speed. One even glide reads fast and weightless; stopping dead at every key
  reads robotic. Slow wind-up, fast strike, slow heavy recovery.
- A player move changes pose on its first frame.
- Combo M1s about 0.4 s apart read; 0.35 s blur together. A string builds: hit-stop jab 60 to 75 ms
  up to a finisher 120 ms.
- Reactions cut in hard (fade 0) and start already displaced; only the way OUT of a move blends
  (0.1 to 0.15 s).

## 4. Honest legs: lower the body on one leg, never cross them

R6 legs hang from the Torso, which is chest and pelvis in one block. Turn it 50 to 60° for a punch
and the hips swing round with it: the front leg ends up on the back hip and the legs cross into an
X (from the side or the front). Fix it by putting the legs on a PELVIS that takes only ~35% of the
torso's turn:

- want each leg's world orientation = `Ry(0.35 * torsoTurn) * <your leg angles>` instead of
  `Ry(torsoTurn) * ...`: in r6_joint terms give the hip `twist = -0.65 * torsoTurn` (plus your own),
- and slide the hip socket (`pos` on the hip) from where the turned torso puts it to where the
  pelvis would: `slide = torsoRot^-1 * (Ry(0.35*turn) * hipRest - Ry(turn) * hipRest)` with
  `hipRest = (±1, -1, 0)`. (Not yet a helper in `r6_joint.py`; compute it per key.)
- Check every frame: leg centre lines at least 0.75 stud apart (two 1-stud blocks closer than that
  intersect), and hips and feet in the same left/right and front/back order (else it is an X).
  A stride (walk, run) legitimately passes the legs from the side; check those from the front only.

Lowering the body (crouch, guard, stance, landing) the way good R6 movement does it:

- feet under the hips, 0.5 to 0.82 out from the centre (spread 0 to 5); depth comes from splitting
  the feet front and back, never from a sumo splay
- the FRONT leg takes the depth: swing 10 to 20 forward, riding up to ~1.0 stud into the torso
- the BACK leg stays long (within 0.4 of no slide) and stretches behind at
  `acos(1 - drop/2)`: drop 0.35 -> 34°, 0.45 -> 40°, 0.6 -> 46°, 0.75 -> 51°
- two legs sunk together read as stumps under the body
- the chest leans into the drop, about 30° per stud (at least 20°): an upright chest over a deep
  drop is a squat, not a stance
- the head nods back up against the lean so the face looks 2 to 13° down, not at the floor
- feet stay ON the floor in grounded moves: after posing, slide each leg straight up or down so the
  sole sits at y = HRP - 3 (the "ground" trick: translation only, the angle stays yours). Do not
  telescope a visible thigh into the torso to fake a deep knee bend; use a shallower stance.

Strike legs: front leg swing 18 to 30 (steps), rear leg swing -40 to -50 (pushes), both on the
pelvis and grounded.

## 5. Path traps

- Interpolate the NAMED angles, not the rotations, when you bake in-betweens: an arm flung back
  (swing -55) coming home to the guard (swing 150) is 205° apart and a rotation blend takes the
  short way, over the head. Bake enough keys that Roblox's own CFrame blending between them follows
  your path, and keep any two consecutive exported keys under 180° apart per joint.
- The same applies to runtime fades between two clips: end every move near the pose the next one
  starts from (the guard), or fade fast.
- Reading an overhead arm back out of a clip can give swing ±179 on alternate frames; pick the
  Euler split nearest the previous frame before interpolating.
- Never key HumanoidRootPart. Travel (dashes, lunges past ~0.6) is physics.
- Roblox's default `Animate` stops every track when it starts; a custom locomotion set needs an
  empty `Animate` LocalScript in StarterCharacterScripts (see the main file's walk-cycle section).

## 6. Weapons on R6

A sword in the default RightGrip is a fixed extension of the arm, so the arm's swing aims the
blade. Measure contact from the BLADE TIP (arm space `(0, -1, -bladeLength)`), not the fist.
A weapon is swung, not punched: wind up all the way (overhead: swing 150 to 165 with the back
arched, blade 1.5+ studs above and behind the head), sweep a wide arc at full stretch (shoulder
slid 0.5 to 0.9 out mid-arc, keys every 2 to 3 frames so the tip travels the circle, not a chord;
120°+ of arc, a katana combo ~190°), carry through to the far side, and accelerate INTO contact
(ease in), never snap out of the wind-up. Two hands on one weapon stay on the grip during gripping
frames.

## 7. R15 to R6, done properly

Copying joint rotations loses the forearms and shins, so fists and feet land somewhere else. Do it
by body points instead:

1. Play the R15 clip into points: shoulders, fists, hips, soles, pelvis.
2. Torso: right = the shoulder line, up = mid-hips to mid-shoulders; the pelvis offset moves the R6
   torso (crouches carry over).
3. Head: copy the R15 head's orientation.
4. Arms: point shoulder->fist along the R15 shoulder->fist line (or along the upper arm for a
   bent-arm guard, or between), then SLIDE the arm (up to 0.8) so the R6 fist lands on the R15 fist.
5. Legs: hang from the R15 PELVIS, not the R6 torso (else a twisted chest crosses the legs), point
   at the R15 sole, slide (up to 1.5) so the soles match. A bent R15 knee becomes the R6 leg riding
   up into the torso.

Lost for good: elbow and knee shapes (re-pose guards by hand), hands and feet, spine waves (re-key
the torso twist; legs on the pelvis). R15 is a third-choice reference: look for the move already
made for R6 first, then measure the R15 one and re-animate rather than ship the conversion raw.

## 8. Reference before posing

For a new R6 move, in order: your own files and rigs' AnimSaves; Creator Store R6 animation
packs (load with `game:GetObjects`, destroy every script inside BEFORE parenting; packs labelled
"No scripts" can still carry some); an R15 version measured as above. For a move nobody has made for R6 (a cast, a summon, a bow):
emotes, still photos of the real action, and only then first principles. Measure the
reference (hit frame and share, release frames, hold, torso turn/lean/drop/lunge at contact, slides,
fist or tip reach) and imitate the numbers, then judge by eye on the real rig.

## 9a. The in-Studio R6 slide engine (`references/r6show/`)

Built and playtested 2026-12-01 on the real R6 rig: a 3.9 s showcase (run x2, plant, tucked front
flip, landing, jab, cross, head-high right roundhouse, guard), full speed with hit-stop, then 0.4x.

- `Engine.luau`: per-joint named channels (r6_joint semantics + `pos` slides), legs on a pelvis
  (`hips`, default 0.35) with `ground` (slide the sole onto y = HRP - 3), per-key eases incl.
  `auto` (monotone cubic through passing keys), `settle` (back-out), `snap`. `E.bake` writes a dense
  60 fps Linear KeyframeSequence (no >180 blend can reach Roblox) with markers; `E.check` prints max
  slides, crossed legs, per-frame turns over 30 deg, and reach / height / torso yaw at every Hit.
- `Showcase.luau`: the choreography, a worked example of every rule in this file. Root travel is a
  `root(t)` function the player script applies to an anchored HRP from `track.TimePosition`.
- `ShowPlayer.client.luau`: playtest player (KeyframeSequenceProvider, no upload, side camera,
  75 ms hit-stop on `Hit` markers, 1.0x then 0.4x). Record your own playtest with the Studio MCP
  `video_capture` to check it.
- Pose strips: clone the rig, delete Motor6Ds AND Attachments (they draw as green dots), anchor
  each part at `E.world(base, E.at(comp, t))`.

Lessons from it (numbers measured on the real rig):

- **Aim the punch through the bow.** Arm swing is relative to the torso, so with a 22 deg forward
  bow and a 0.45 drop, swing 93 put the fist at belly height (-0.84 from the HRP). Swing ~90 + bow
  + ~10 (here 122) brings it to chest height (-0.10) at the same reach (3.18 jab / 3.42 cross).
  Add a `height` target to the reach check, not just reach.
- **Head-high roundhouse on R6:** pelvis follows the torso fully (`hips = 1`), torso turn ~100 and
  lean ~38 AWAY from the kick, leg spread ~105, and a 0.5 slide OUT of the hip along the leg.
  Spread 80 / lean 30 / no slide only reached waist height (-0.16); the new values reach +1.44 at
  3.37 forward. From the side camera the high leg and the flung-back arm look alike: judge a kick
  by its numbers plus a front view.
- **Flips:** key the torso pitch straight through 0 -> 360 (`post()` adds 360 to every later key)
  and put the legs on `hips = 1` while airborne, so the pelvis wrap at 180 cannot flip the legs.
  Keep `linear` eases through the rotation keys: an `out` ease leaving a tuck key stalls the spin
  and the legs whip 55 deg in one frame. Arms thrown from behind to overhead for take-off move
  ~40 deg a frame for 6 frames; that reads as a throw, not a pop.
- **Runs: read `references/locomotion.md` first.** Two failed runs on 2026-12-01. The first sat
  low the whole time (crouch-walk). The "fix" bobbed ±0.05 and peaked at mid-stance (it read as
  speedwalking with perfect posture). A run bounces: lowest just after contact, highest in flight.
  The shoulders twist against the pelvis, the limbs never all cross on one frame, and there is an
  airborne phase. Section 4's "lower the body" rules are for guards, crouches and landings, never
  for locomotion.
- **Pointing:** aim the arm FORWARD, then out (X, then Z), never raised sideways in the screen plane. With the R6
  shoulder pivot on the arm's inner edge, a sideways raise swings the block over the face at bust framing: point-up
  read as waving hello, the side point as shielding the eyes. Roblox's own /e point goes
  forward then out. Point up = arm X 140, Z -30 (right arm); side point = arm X 105, Z +/-55, torso turned ~12 deg
  toward the target. Test any gesture from the shot's own camera before rendering.
- **Whips that are the move are fine:** the strike frames of a jab/cross turn 50-60 deg a frame by
  design (release in 2-3 frames). Fix per-frame turns over 30 only outside strike windows.

## 9. Before calling an R6 clip done

- [ ] Reference found and measured, or the fallback said out loud.
- [ ] Load opposite the strike; strike 2 to 5 frames; hit at 20 to 50%; contact held 4 to 6+ frames.
- [ ] Reach and torso turn meet section 2 (straight punches), or the weapon tip meets section 6.
- [ ] Slides inside budget and along the motion; the head only rotates.
- [ ] Legs on the pelvis, never crossed, soles on the floor while grounded; one leg takes the depth.
- [ ] Rear hand reacts; torso leads, head and free arm trail; the recovery snaps and settles.
- [ ] No pose jumps between frames outside the strike window; no >180° jumps between exported keys.
- [ ] Shown on Roblox's REAL R6 rig (SKILL.md rule), from the side and the front, and ideally at
      full speed in a playtest.
