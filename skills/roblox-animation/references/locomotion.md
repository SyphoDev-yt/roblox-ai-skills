# Natural locomotion: why runs look stiff, and the R6 recipe

Researched 2026-12-01 after two failed R6 runs:

- Run 1 read as crouching while running. The body dropped 0.2 to 0.42 and the leg
  slid 0.85 up into the torso.
- Run 2 read as speedwalking with perfect posture. The body bobbed ±0.05, peaking at mid-stance.

Run 3, built from this file, is in `r6show/Showcase.luau` (`runKeys()`).

The strength of each claim is marked:

- **[measured]** a biomechanics study;
- **[practitioner]** animation teaching or a production write-up;
- **[inference]** a translation to R6 made for this skill.

## 1. What the body actually does

- **A run is a bounce, a walk is a vault [measured].**
  - A walk vaults over a stiff leg like an inverted pendulum, so the body is HIGHEST at mid-stance.
  - A run bounces on a springy leg: it lands, squashes down, then flies, so the body is LOWEST
    just after contact and HIGHEST in the airborne phase.
  - A run that peaks at mid-stance reads as a speedwalk, which is exactly what run 2 did.
  - Sources: spring-mass running model, MIT underactuated robotics notes.
- **Bob size [measured].**
  - Recreational runners' centre of mass oscillates about 6 to 9 cm (Suunto's large-sample
    figures, a vendor source).
  - The bob shrinks as speed rises.
  - On a 5-stud R6 (1 stud ≈ 0.35 m) that is 0.17 to 0.26 studs. Animators cheat the compression
    a little deeper, because subtlety vanishes at speed [practitioner].
  - Run 3 uses −0.24 to +0.12 (total 0.36).
- **Forward lean [measured].**
  - Self-selected trunk lean in running is about 15°; 20 to 25° was tested as "more lean".
  - Lean grows with speed in recreational runners.
  - Lean from the WHOLE body (pelvis, torso and head as one mass), not by hinging at the waist
    [practitioner].
  - An upright run reads as "jogging on a treadmill" [practitioner].
- **Cadence and airborne time [measured].**
  - Recreational runners take 156 to 170 steps/min, competitive runners 170 to 180, and a sprinter
    250+.
  - Recreational runners have their foot down about 41% of the step (duty factor).
  - Miyazaki's standard anime run is one step per 6 frames at 24 fps (4 steps/s), from 3 poses on
    twos. A 4-frame step with an airborne frame reads light and fast. An 8-frame step with an
    airborne frame reads floaty, for adult or laden jogging [practitioner, Animation Obsessive].
- **Arms [measured].**
  - The arms swing opposite the legs mainly to cancel the legs' twist about the vertical axis.
    Upper-body and lower-body angular momentum are roughly equal and opposite (Hinrichs; Pontzer
    et al. 2009, J Exp Biol).
  - In running, the arms reach full extension in the AIRBORNE high point, not at contact
    [practitioner].
- **Shoulders vs pelvis [measured].**
  - The pelvis and the thorax counter-rotate.
  - Upper-trunk rotation slightly leads the pelvis.
  - Most of what changes with speed is this horizontal twist.
- **Pelvic drop [measured].** At mid-stance the swing-side hip drops (contralateral pelvic drop).
  Big drops are linked to injury, so keep it to a few degrees.
- **Knees [measured, older sources].**
  - In swing, the knee flexes about 90° in running and about 60° in walking.
  - Peak hip flexion in swing rises with speed: about 40° jogging, 60° running, 80° sprinting.

## 2. Why animation looks stiff (practitioner consensus, several independent teachers)

- **Twins.** The left and right sides move identically, or every limb crosses the centre line on
  the same frame. Offset the keys: hips lead, then the spine, head and arms follow a frame or two
  behind.
- **Mechanical regularity.**
  - Even timing makes motion read as mechanical.
  - Perfectly mirrored cycles make motion read as mechanical.
  - Every key stopping dead makes motion read as mechanical.
- **Fused spine.** A torso that never bounces or twists looks "fused".
- **The head.**
  - The head bobs a few frames after the foot lands.
  - It mostly stays level, looking where the character is going.
  - Tilted down reads as determination; tilted up reads as fear or panic.
- **Mood dials.** A head that leads reads as alert or sneaky; a head that lags reads as heavy or
  tired. Big arm swing reads as energy; small arm swing reads as caution or fatigue.
- **A run is not a sped-up walk.** The poses differ: lean, ball-of-foot contact, the push pose and
  the airborne phase.
- **Judge it in motion and in silhouette.** A run can look fine frozen and wrong in playback.
- **The uncanny valley.** The evidence that stiffness or symmetry causes it is weak. Reviews find
  no consistent support for the motion version of the valley. What IS measured is that better
  motion quality raises acceptance (Piwek et al. 2014). Treat "uncanny" as "low motion quality",
  not a separate effect.

## 2b. What R6 animators actually do (measured 2026-12-02 on free Creator Store runs)

After run 3 the legs still felt slightly off, and the question was whether R6 animators detach the
limbs or hold them slightly apart. To check, seven free hand-keyed R6 runs and sprints were taken
from the Creator Store, loaded into ServerStorage with their scripts deleted, and their poses read
through the engine's FK on the real rig. Use packs like these as measured reference only; never ship
their files. For a new R6 locomotion clip, measure a few community runs this way (the treadmill
comparison below) before inventing numbers, and start from `runKeys()` v5 in `r6show/Showcase.luau`.
They agree on:

| Feature | Measured range | What it does |
|---|---|---|
| Legs slid FORWARD under the torso | 0.3-0.7 studs (z), with 0.1-0.25 up | the legs sit under a leaning body instead of trailing it |
| Planted leg rides up into the body | 0.3-0.5 (up to 1.1) | the bent-knee read on the contact leg |
| Rear leg flung up behind | about −80° from the torso, foot 1.0-1.3 studs off the floor, little slide | THE R6 run silhouette; it replaces the bent knee |
| Front leg | at most +50-55°, usually 0-40° | compact, never a long straight stride |
| Arms dropped out of the shoulder | 0.25-0.35 studs down (y) | the "limbs slightly apart" look |
| Arm pump | about +110-136° forward to −20 to −58° back | the arms go high in front of the face |
| Feet converge | leg-centre gap 0.6-0.8 (rest 1.0), one run to 0.1 | the side-to-side swing |
| Torso | pitch 20-30°, pushed forward 0.1-0.4, sitting −0.17 to −0.30, bob ~0.13 | |
| Twist | yaw ±7-13° (one run ±27°); side lean only ±0-3° | the swing is twist plus feet crossing in, not a tilt |
| Head | no slide | |
| Timing | 0.53-0.67 s per stride (0.27-0.33 s per step); sprints 0.42 s | |

Run 3 lacked all of the leg and arm items. Side by side on treadmills, it read as a long
straight-legged stride, so a fast walk. Run 5 (`runKeys()` v5, step 0.30 s) builds them in:

- legs: z −0.45 − 0.004 × forward swing; planted leg slide 0.25-0.35; rear leg −61 → −82 → −80
  with no slide; stance spread −4 and swing spread +3;
- arms: +125/+130 and −45/−50, with y −0.25/−0.3;
- torso: pitch 23-27, z −0.15, ±14 twist, ±5 side lean with a 0.075 sideways drift over the
  stance foot.

A treadmill comparison scene (`r6show/RunCompare.client.luau`) plays ours next to two references,
front and side.

**Floor check (2026-12-02: the rig was sinking into the ground).**

- **Our clip:** feet sank up to 0.39 studs in 21 frames. This happened while a foot was lifting
  off or landing, because the `ground` slide only pins a leg in proportion to its weight. The
  engine now clamps every leg above the floor in every frame, and `E.check` reports any leg-frames
  below it.
- **Community clips:** they ship sunk too. Two of the measured runs sit about 0.2 studs
  below the floor on the standard rig, in about half their frames. In a comparison, measure that
  and say so, or lift those rigs.
- **Before showing any clip,** check the lowest point of every limb against HRP − 3.

## 2c. The R15 translation (measured 2026-12-03)

An upright run in the stock R15 style reads as "off", a treadmill jog. Bringing section 2b's v5 feel to R15 fixed
it. The generator that produced these numbers belongs to a game project and is not shipped; the numbers are the
part to reuse.

**What carried over, as the run (at speed 30 studs/s = 1.3x):**
- **Lean:** 20.5-23° from the WHOLE body, with the pelvis pitched and the legs solved in the pitched pelvis frame so
  the planted foot stays put.
- **Bounce:** 0.26 studs total. It is lowest 2 frames after contact and highest mid-flight, and the average drop is
  only 0.07, so it never reads as a crouch.
- **Legs:**
  - the foot is planted 5 frames at 60 fps and pushes off the toe;
  - R15's real knee replaces R6's leg slide: the heel is flung up behind, with the knee up to 131°;
  - the front leg is compact;
  - the feet converge toward the centre line.
- **Arms:** the forward hand rises above the chin, with the elbow at about 96°.
- **Twist:** the pelvis and the shoulders counter-rotate ±11/12°, with a side lean and the two sides asymmetric.

**The jog** (1.0x at WalkSpeed 12) is the same character at lower energy: lean 11-13°, bounce 0.135, knee to 108°.

**The pivot trap:** Roblox's R15 Root joint pivots at the hip line, while the community R15 .blend's TORSO pivots 0.4 studs
higher. Solve the legs for Roblox's pivot, or a pitched pelvis lifts or sinks the feet in game.

**The checks it passed:**
- planted-foot slip 0.3%;
- 0 stick frames;
- 0 frames below the floor;
- knee range 16-131°.

**Known limit:** the run is airborne 65% of the time (real running is about 50%). A longer plant at 30 studs/s needs
10-15% foot slip.

## 3. R6 run recipe v3 (superseded by 2b; kept for the gait mechanics. The current code is v5)

- **Timing:**
  - Step 0.25 s, so 4 steps/s, a sprint at 22 studs/s.
  - Contact 0, Down 0.04, Pass 0.08, Toe-off 0.12, Up/flight 0.17, next contact 0.25.
  - Both feet are off the ground about 25% of the time.
- **Torso (RootJoint):**

  | Pose | y | Pitch |
  |---|---|---|
  | Contact | −0.05 | 20 |
  | Down | −0.24 (lowest) | 23 |
  | Pass | −0.12 | 21 |
  | Toe-off | 0 | 19 |
  | Flight | +0.12 (highest) | 18 |

  - Lean is 2 to 4° toward the stance leg.
  - Turn is ±10 to 12°, peaking in flight, with the shoulder of the forward arm forward.
- **Pelvis:** `hips = 0.6` (the legs lean with the body). The new leg channels `pturn = −1.1 ×
  torso turn` make the pelvis counter-rotate the shoulders, and `plean = −0.6 × lean − 3 × stance
  side` gives the pelvic drop.
- **Head (Neck):**
  - Keyed 0.03 s after the torso.
  - Pitch = −torso pitch + 6, so it looks slightly down (determined).
  - It counter-turns about 85% of the torso turn, so the face points ahead.
- **Stance leg:**
  - Swing goes 34 at contact, 14, −12, then −40 at toe-off, grounded.
  - This sweep keeps the planted foot nearly still against 22 studs/s of travel (it slips under
    a third of the travel speed).
  - Hip slides forward when the leg is forward (`pz = −0.003 × swing`), which fakes the pelvis
    rotating.
- **Swing leg (the fake knee):**
  - Slides up as it recovers: 0.25 → 0.45 → 0.6 at the crossing frame → 0.5 → 0.38 → 0.25 → 0.1
    before landing.
  - Swing goes −48 → −32 → −6 → 24 → 46 → 58 (knee drive, peaks in flight) → 46.
  - The slide lifts the foot clear while the legs scissor, so the crossing frame reads as a tucked
    heel, not two parallel posts.
- **Arms:**
  - Forward 86 / 92 (left / right), back −18 / −22. The bias is forward: R6 has no elbow, and
    bent-arm runners keep their hands in front.
  - Spread −10 forward (slightly across the body), +8 back.
  - Shoulder slide −0.25 forward and +0.2 back.
  - Peak 0.035 s AFTER the flight peak, so the arms never cross on the same frame as the legs.
- **Asymmetry:** the right side's twist is 0.88 × the left's, the right leg swings 1.06 × the
  left's, and the arm extremes differ by 6°.

## 4. Checks that caught the failures (run them, they are cheap)

- **Torso y range and where it peaks.** It must be lowest just after contact and highest in
  flight. Peaking at mid-stance = speedwalk. Sitting low the whole time = crouch.
- **Stick-frame detector.** Flag frames where the feet are within 0.5 stud front-to-back AND the
  hands are within 0.5. Run 2 hit it every step: all four limbs crossed on the same frame, which
  flashes a standing pose. Run 3 has none.
- **Planted-foot slip speed** compared with travel speed.
- **Airborne frames** (both `ground` below 0.05).
- Then record your own playtest at 30 fps from the side and look at it.

## Limits

- About 15 web searches plus three pages read in full: Miyazaki on running (Animation Obsessive)
  and Zirpolo's GDC run-cycle write-up (Game Developer, 1999; about three quarters of it read).
  The Animation Mentor page refused the fetch.
- The biomechanics numbers come from abstracts and secondary summaries; I opened no full papers.
- The anime material is a single strong source (Miyazaki) plus forum-level pages I did not rely
  on.
- The R6 recipe numbers are a translation, judged on the real rig in a playtest; judge your own by eye too.
