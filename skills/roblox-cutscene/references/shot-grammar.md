# Shot grammar for Roblox cutscenes

Condensed from film-editing and animation practice (sources named in each section).

## Contents
1. Lenses and Roblox FOV
2. Shot sizes (with stud distances)
3. Angles
4. Camera moves (and how the DSL builds each)
5. Cutting rules
6. A fight is a story (beat map)
7. Anime toolkit -> engine feature
8. Game cutscene rules
9. Chase and action flow
10. Cut continuity: why cuts look like teleports, and the engine tools
11. Readability: fast/slow pacing, key-pose framing, silhouette, camera fixes

## 1. Lenses and Roblox FOV

`Camera.FieldOfView` is vertical (default mode). Full-frame lens -> FOV: `2*atan(20.25/(2*f))`.

| Lens | FOV | Use |
|---|---|---|
| 14 mm | 71.7 | Roblox's DEFAULT camera (70). Gameplay look, not cinema |
| 18 | 58.7 | huge establishing, worm's eye |
| 24 | 45.7 | energetic close fights, foreshortening |
| 35 | 32.3 | full/medium-wide coverage, most exchanges |
| 50 | 22.9 | mediums, dialogue |
| 85 | 13.6 | close-ups, ECUs |
| 135 | 8.6 | compressed, eye close-ups from distance |

Cinematic shots live between FOV 6 and 46. Distance to frame `h` studs tall: `d = h / (2*tan(FOV/2))`.

## 2. Shot sizes (R6 character ~5 studs)

| Size | Frame height | Lens | Distance | Says | Use |
|---|---|---|---|---|---|
| Extreme wide | 60 | 18 | 53 | place, scale, isolation | opening, aftermath, arrivals |
| Wide | 14 | 24 | 17 | where everyone is; sets the 180 line | first shot of a fight, re-orienting |
| Full | 6.5 | 35 | 11 | whole body, whole moves | kicks, throws, flight |
| Medium wide | 4 | 35 | 7 | body language + hands | stances, trading blows |
| Medium | 2.8 | 50 | 7 | conversational | dialogue, blade/fist locks |
| Medium close | 1.9 | 50 | 4.7 | emotion | reactions, taunts |
| Close-up | 1.3 | 85 | 5.5 | what they feel | pain, shock, resolve |
| Extreme close | 0.5 | 85 | 2.1 | one detail huge | eyes before the strike, transformations |
| Insert | object | 85 | - | a story object | a falling petal, a sheath, a cracked rock |

ECU of R6 eyes: FOV 9-12 at ~3.4 studs, framed in HEAD-LOCAL space (`Scene.ecu`).

## 3. Angles

| Angle | Says | Setup |
|---|---|---|
| Eye level | neutral | camera at eye height (~4.6 above feet) |
| Low | power, threat | 1-2 studs off the ground, pitch up 15-35 deg, wide lens |
| High | weak, beaten | 3-8 above eyes, pitch down 20-45 |
| Overhead | geography, craters | straight down; give it a look target slightly offset or it rolls |
| Worm's eye | awe | ground level, pitch up 50-80 |
| Dutch | unease, losing control | `roll` 10-25 for one beat, not a scene |
| Over the shoulder | with one fighter, facing the other | 1-1.5 studs off a shoulder; pull back so the hair does not fill frame |
| POV | through their eyes | camera at head; the head must be hidden |
| Profile two-shot | equals facing off | perpendicular to the line, both level; letterbox it |
| Inverted | the world flipped, a pursuer upside down | roll 180, or follow an upside-down actor level |
| Canyon worm's-eye | trapped between buildings | street level between two walls, pitch up 60-80, a strip of sky |
| Top-down canyon | the drop, vertigo | high above a street looking straight down; bodies fall past the lens |
| One-point corridor | no way out but forward | centred in an alley, symmetric walls, action along the axis |
| Ground plane | contact, approach | lens 0.3-0.6 studs off the ground: feet, grapple hooks, a fallen hat |
| Barrel-led OTS | aiming, the hunter's view | from behind a shooter, the gun large in the foreground, target beyond |
| Weapon at the lens | you are the target | the actor aims straight down the camera axis |
| Legs frame / between the legs | dominance, approach | low behind a standing actor's legs, the target framed between them |
| Through foreground objects | watched, hidden | bottles, rails or crates 1-2 studs from the lens, subject beyond (`blur`) |
| Doorway silhouette | an arrival, menace | backlit doorway, dark interior, actor in the frame, slow pull back |
| Dirty two-shot | allies looking at a threat | behind and between two shoulders, the target beyond |
| Victim-level low | helplessness | on the floor beside the downed actor, looking up at the captor |
| Hunter over prey | the pursuer owns the space | high OTS past the pursuer, the prey small far below |
| Deep staging | chase without cutting | prey within 4 studs of the lens, hunter 15-30 studs behind in the same frame |

**Camera height follows power**: low on whoever holds power, high on whoever is losing, and the
reversal is ONE move from high to low (a crane).

## 4. Camera moves

| Move | Use | DSL |
|---|---|---|
| Locked off | let the action perform | `static` |
| Push in / pull out | intensity / aftermath | `move` with the same look, closer/farther pos |
| Track | follow a dash or flight | `move` with an actor target as look (pos can be actor-relative too) |
| Orbit | spectacle; legally crosses the 180 line | `orbit(center, r, h, a0, a1)` |
| Crane | power shift | `shot` with a high key then a low key on the same target |
| Crash zoom | shock | `shot` keys with FOV 45 -> 15 over 0.1-0.25 s, ease `pop` |
| Dolly zoom | dread | keys where distance * tan(FOV/2) stays constant |
| Shake | impact, chaos | `sc.shake(t, dur, amp, axis)`; horizontal for ground hits, vertical for airborne |
| Locked-on track | breath inside a chase | pos AND look on the actor (`A(actor, o=...)`): the actor holds still in frame while the world streams |
| Parallel track | speed, near misses | side-on at the actor's speed (perpendicular offset that moves with them) |
| Chase cam | pursuit | behind and slightly below the actor, look ahead of them |
| Projectile follow + reverse whip | a shot fired | look follows a keyed bullet prop to impact (0.6-1 s), then whip back to the shooter at the same speed |
| Gravity-flip roll | running onto a wall | `roll` turns 90-150 deg as the actor changes surface |
| Spinning push-in | rising intensity | push in while roll goes 0 -> 25 |
| Spin-out reveal | end a burst, re-orient | start rolled 60-80 deg and tight, end level and wide |
| Threat rises into frame | ambush | OTS behind the victim; attacker keyed up from below the frame edge |
| Pass over / dive at the lens | speed, a wipe | key the actor's path through the camera position; cut as they fill frame |
| Eye pull-out | from decision to action | ECU eyes (FOV 6-9) pulling out to CU |
| Pan that lands on a face | tie the action to a reaction | look travels from the action to an actor 3-5 studs from the lens |
| Push through an arch | entering a new space | long `move` from outside to inside through a doorway or arch |
| Empty-frame hold | the subject is gone | hold 0.4-1.6 s on the spot they just left |

## 5. Cutting rules

- **180 line**: one side of the line between the fighters; cross only with an orbit, a neutral
  head-on shot or an insert.
- **30 degrees**: consecutive shots of one subject differ by 30 deg or a full size.
- **Cut on action**: cut mid-motion (OTS of the attacker -> reverse as the blow lands).
- **Pass the move across the cut**: the next shot starts where the last move ended.
- **Show the big hit twice** (Hong Kong): two angles of one impact read as one bigger hit.
- **Sound leads picture**: silence or a sting a few frames before the cut.
- **Murch**: emotion > story > rhythm > eye trace > screen plane > 3D space.
- **Shot length**: action 1.0-1.8 s (MI Fallout bathroom 42 s / 31 cuts); establish, standoff,
  aftermath 2-5 s. A single shot under ~0.25 s reads as a glitch, EXCEPT inside a burst (section
  9): 4-10 fragments of one continuous action, ended by a held face. Fast is not good by itself:
  each cut lands on a readable action.

## 6. A fight is a story

Every fight changes a value: someone goes in arrogant and comes out humbled, or desperate and
comes out triumphant. Beat map (any length):

| Beat | Shots |
|---|---|
| Establish | extreme wide / wide; sets the 180 line |
| Introduce | close-ups, name cards, status through angle |
| Standoff | profile two-shot + ECUs, silence, one small moving thing |
| Trigger | an insert and a sound (petal lands, bell, a stone drops) |
| Exchange | readable mediums/fulls, cut on action, eye level |
| Escalation | tighter, faster, Dutch, shake, debris; each exchange costs more |
| Reversal | power changes hands; set up earlier (trait, prop, environment) |
| Power-up | low push-in or orbit, aura VFX, grade shift, opponent reaction |
| Finisher | crash zoom, impact frame, hit-stop, slow motion, white-out |
| Aftermath | pull out wide, silence then ambience, the changed character |

## 7. Anime toolkit -> engine feature

| Technique | Engine |
|---|---|
| Hit-stop (both freeze on contact; shake the victim more; ration it) | `sc.hitstop([a, b], t, t + 0.08..0.2)` + `sc.shake` |
| Impact frame (silhouettes on flat colour, 2-8 frames) | `sc.impact(t, 0.07..0.13, ("wb","bw","red"))` |
| Holds and bursts (Kanada timing) | hold a key, then ease `in`/`pop` into the strike |
| Smears / afterimages | `sc.afterimage(t, actor)`, actor `trail(t, on, color)` |
| Speed lines | `sc.speed(t, dur, "radial"/"horizontal", alpha, color)` |
| Debris (Nakamura cubes) | `sc.debris(t, at, count, speed, dir)`; `sc.hide_prop` for a prop that shatters |
| Slow motion | slow keys + `sc.timescale(t, 0.35)` for particles |
| Delayed slash | cut to the attacker already past; hold in silence; then the effect |
| Power-up | aura VFX `on`, hair recolour, grade shift, radial lines, roar sting |
| Beam attack / struggle | `sc.beam` from a hand; struggle = two beams aimed at one keyed prop |
| Compositing | `sc.grade` keys (ColorCorrection), DOF via `blur` on camera keys, flashes |
| Name cards / dialogue | `sc.card`, `sc.sub` |

## 8. Game cutscene rules

- Always skippable (the engine's Skip button). BioWare's ME2: 15% of conversations skipped is
  normal; 80-90% means rethink the work.
- Play on the client; preload images and sounds; warm up overlay images (the engine does).
- Hide the player's own character for the duration (the engine does every frame).
- Restore the camera, controls and lighting afterwards (the engine does on finish or skip).

## 9. Chase and action flow

**Tempo is a wave between extremes.** Short shots (well under a second) in the chase blocks,
several seconds in the standoffs, little in between. Fast blocks run 20-40 s, then a breath (a
hide of a few seconds) or a still scene. In a standoff the camera barely moves,
and every long hold hides a coming action (a chair insert, a shotgun sliding into frame), so the
release (one muzzle flash, then 0.13 s cuts) explodes against the stillness.

**What makes it flow:**
1. Motion carries across the cut: a fall keeps falling in the next shot; a whip to the impact is
   answered by a whip back to the shooter; cut while the subject is still moving.
2. Bursts end on a held face: 4-10 fragments of 0.13-0.25 s, then a 0.5-2 s CU or reaction.
3. Foreground objects are the transitions: blade, cape, cable, smoke or a body sweeping across the
   lens hides the cut and adds speed.
4. Light is a cut: gunshots and blasts are white flash frames; black frames are beats (0.13 s
   for a jolt, 1.5 s after the biggest hit, which is then shown again).
   **Flash cap (photosensitivity, WCAG 2.3.1 "three flashes"):** no more than 3 full-screen
   white-outs, impact frames ("wb"/"bw"/"red") or black/white alternations in any 1 s window,
   and never a red flash pair inside 1 s. A burst that needs more becomes one long flash plus
   speed lines. When the game has a reduced-flash setting (Player attribute
   `SettingReducedFlash`), replace flashes with a 0.1 s dim and keep the cut.
5. Hunter and prey share the frame in depth (deep staging, shadow reveals, hunter-over-prey OTS),
   so the chase reads without cutting back and forth.
6. Use vertical space: canyon worm's-eyes, top-down drops, wall runs with a roll follow, OTS down
   from a shooter on a wall.
7. A geography wide every 10-20 s of action, before the next burst.
8. Insert -> consequence: the gun, then the bullet, then the impact; the hooks bite, then the
   swing; feet on the steps, then the silhouette in the doorway.
9. Rotation means loss of control: rolls of 30-150 deg only in fights and falls; dialogue is level.
10. Sound glues a burst: one continuous line or sound bed across all its fragments.
11. Relief beats (a comic reaction, locked camera, long hold) between blocks reset the pressure.

**Burst recipe** (DSL): 4-10 `static`/`move` shots of 0.13-0.25 s over one continuous action, each
with a different `roll` (alternate signs), a white `sc.flash(t, 0.1, 1.0)` on the gunshot or hit,
one sound bed running across all of them, then a 0.6-2 s CU. `validate()` warns under 0.2 s; at
30 fps 0.13 s is 4 frames, about the shortest fragment that still reads.

**Foreground wipes** need a prop or actor part crossing a point about 1 stud in front of the
camera in 0.1-0.25 s (key a dark panel or the actor's cape along that path), or a smoke VFX burst
at the lens. There is no camera-relative prop target yet: compute the point from the camera keys.

## 10. Cut continuity

The review note after 5 takes of a rooftop chase: "it just cuts between camera angles... it looks
like characters teleport". Measured: across 55 cuts the subject's screen position jumped a median 0.31 screen
widths (worst 8), so every cut sent the eye hunting. What films and anime do instead:

- **Eye trace / collocation** (Murch's 4th priority; eye-tracking studies of edited film find gaze
  re-finds the subject faster when it stays in the same screen area, with the fixation landing
  ~160-280 ms after the cut): the point of interest stays where the eye already is.
- **Match on action**: the movement started in one shot finishes in the next (see section 9.1).
- **Screen direction and the 180 line**: travel keeps its left/right sense across the cut.
- **30 degrees or a full size**: smaller changes read as a jump cut, not a new angle.
- **Hidden cuts**: a whip pan, a foreground wipe or a flash frame carries a big angle change; the
  whip in and the whip out go the SAME direction and the cut sits inside the blur.
- **Anime layout**: the key layout fixes each character's screen position and size first, so
  consecutive layouts hand the eye over; the camera move then continues the previous motion.
- **Don't confuse fast with chaotic**: Bordwell's "intensified continuity" is fast but keeps all of
  the above; Stork's "chaos cinema" drops them, and that is what the teleport feeling is.

Engine tools (all deterministic, so `cut_audit.lua` measures them in edit mode):
- `sc.match_cuts(dur=0.55, max_deg=32)`: every cut's incoming shot OPENS with its subject at the
  exact screen spot the outgoing subject occupied, then glides to its authored framing over `dur`
  (an operator re-framing, not a teleport). Anchor = the part nearest the incoming look (head for
  a close-up, torso otherwise), and the SAME part on the outgoing side; if it is out of the
  outgoing frame, the part the outgoing shot was framed on; if the subject is not in the outgoing
  frame at all, the outgoing look point (the eye is there). Mixing parts (torso one side, head the
  other) undid half the gain: median 0.01 -> 0.17 until fixed.
- `sc.whip_cut(t, direction)`: for angle changes too big to collocate (reverse angles, a cut to the
  other side of the action, a cut to another character far away): a matched whip pan + speed lines.
- `sc.nomatch(name)`: opt a shot out (deliberate jolts, impact frames, a hard reveal).
- Result on that chase: non-whip cuts mean jump 0.03 screen widths, median 0.002 (from 0.31
  median); the only remaining outliers were a flash cut and a physics ragdoll.
- Run `work/cut_audit.lua` after `_G.CSR()` on every pass; any non-whip jump over ~0.2 is a
  teleport the viewer will feel. Sources: artlist.io (eye trace), Wikipedia "Continuity editing",
  univie TVX 2014 (gaze after cuts), arXiv 2102.13378, Stork "Chaos Cinema" (scalar.usc.edu).

## 11. Readability

Practitioner guidance for fight animation, not a measured study, so use it as review checks;
where it overlaps sections 5-10 those sections still decide. Readability: a sequence is easy to
follow because of its pacing, clear composition, strong poses and sensible choreography.

**Pacing is slow in / slow out at the scene level.** Split the sequence into fast and slow shots
and keep switching between them. All fast reads as noise; all slow is boring. A slow shot AFTER a
fast one gives impact; a slow shot BEFORE a fast one gives anticipation. The model is a
rollercoaster: chaotic fast bounces, slowing to slow motion at the catch (the top of the hill),
then speeding up into the slam.
- Storyboard check: tag every row of the shot table F or S. No run of more than about 3 F
  without an S; every finisher has an S (hold, slow-mo, freeze) right before or right after it.

**Frame the key poses; the in-betweens can be loose.** Treat camera work like key poses and
in-betweens. While the camera or subject moves, the frames in between can be imperfect, but the
frame at each key pose must be composed. So preview frames at the key-pose times, not at
evenly spaced times.

**Composition at a key pose:**
- Put the subject on a focal point: a rule-of-thirds intersection, dead centre, or the golden
  ratio. Slightly off centre but not on a third reads as a mistake. Fix it by moving them onto the
  third, or turning the torso toward camera so it fills more of the centre.
- Make the subject stand out with contrast and visual noise: they stand out from the background,
  or background lines lead the eye to them.
- Negative space (an area with no visual noise) must be on purpose. A blank band across the top
  while the fighters are cut off at the bottom edge feels cramped and wastes the frame. Tilt or
  lift the camera so the subjects use that space.
- Silhouette test: black out the characters; the action must still read. Overlapping limbs and
  poses that are not pushed far enough make it vague (pose fixes: roblox-animation
  `references/readability.md`).

**Common camera fixes:**

| Problem | Fix | Here |
|---|---|---|
| A dash forward feels floaty because it has no startup | camera pulls back; hold the dash a beat while the character keeps drifting back with the camera (the silhouette shrinks), then dash so they grow toward the lens | actor keys: a short backward drift before the dash key, ease `in` then `pop` |
| A cut lands a few seconds BEFORE the strike that the last shot was building to; the impact goes nowhere | the next shot starts on the strike (or use the delayed slash, section 7), not before it | shot table: the outgoing shot's build and the incoming shot's first frame are the same moment |
| Snapping back to full speed straight after a freeze frame jars | insert a short shot of the character readying the next attack, or carry the speed with a transition; a cut should keep information from the shot before it | add a prep shot after any `hitstop` / freeze |
| The camera sits still while things move; feels stiff | move with the motion in the frame | `move` / track instead of `static` |
| Leaving a freeze frame of a kick | flick the camera left then right at the end, into the next cut | `sc.whip_cut` |
| A shockwave after a hit has only a subtle zoom out | exaggerate the pull-out | camera keys: bigger distance and FOV change over the shockwave |
| The camera is welded to a knocked-back body, so the distance and silhouette never change | gradual push-in while the FOV widens: forward movement | `move` closer + FOV keys going up |
| Wall breaks are hard to notice | stronger camera shake on each break | `sc.shake` with a bigger `amp` at each wall hit |
| A thrown kunai sits in one screen area, then flies off; it looks self-propelled and teleports | ease it out: stretch it slowly along its path (a fake FOV change) and drift it across the frame, speeding up exponentially until it leaves | `sc.prop` keys with growing `size` on the long axis and `pos` moving across frame, ease `in` |
