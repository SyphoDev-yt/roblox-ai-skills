# Runtime playback traps

Everything else in this skill is about AUTHORING a clip. This file is about PLAYING it in a live
game: loading tracks, priorities, blending, replication, LOD, markers, hit-stop, and the leaks
that end with "new animations will not be played". Read it before writing the code that plays
clips on characters (the combat controller, an NPC service, an emote wheel).

Facts marked (docs) were checked on create.roblox.com on 2026-12-02 (Animator, AnimationTrack,
"Using animations"). The rest says where it came from.

---

## 1. Load once per Animator, reuse the track

- `Animator:LoadAnimation` **always creates a new AnimationTrack** (docs). A combat script that
  loads on every punch piles tracks onto the Animator.
- The engine warns **"AnimationTrack limit of 256 tracks for one Animator exceeded, new
  animations will not be played."** The number is 256, not 64: every DevForum report of the
  warning (searched 2026-12-02) quotes 256, and the docs pages checked do not state a number.
  Once over it, NEW plays silently do nothing - the move "stops working" mid-session.
- Cache tracks per Animator: `cache[animator][animationId] = track`, built on first use. Clear
  the entry when the character is removed (`CharacterRemoving`, or the Animator's `Destroying`);
  do not rely on a weak-keyed table of Instances to clean itself up.
- A respawn makes a NEW Animator. Tracks cached on the old one are dead: rebuild on
  `CharacterAdded`, never keep the old track.
- Debug a suspected leak with `#animator:GetPlayingAnimationTracks()` logged per Animator; it
  includes tracks still fading out (docs).
- A one-shot track you will never play again: `Destroy()` it in its `Ended` handler (the docs'
  own sample does this).

## 2. Use Animator, never Humanoid:LoadAnimation

`Humanoid:LoadAnimation` is deprecated; roblox-code's type gate FAILS on it. Use
`humanoid:FindFirstChildOfClass("Animator"):LoadAnimation(anim)` (an `AnimationController`
with a child `Animator` for non-humanoid rigs, docs).

## 3. Who loads it decides who sees it

- A player's own character: load and play on THAT client. It replicates to the server and to
  everyone else (docs).
- Anything else (NPCs, props): load and play on the SERVER (docs).
- The Animator must be **created on the server** for replication to work; one created by a
  LocalScript never replicates (docs). The default character's Animator already is.
- The Animator must be **in the Workspace** before `LoadAnimation`, or it throws (docs). Loading
  in `CharacterAdded` before the character is parented is the usual way to hit this.

## 4. Length is 0 until the clip has loaded

`AnimationTrack.Length` returns 0 until the animation has fully loaded, and
`GetTimeOfKeyframe` needs a loaded clip (docs). Anything that divides by `Length` (a playback
speed that fits a clip to a move's timing, a marker time as a fraction) gets infinity or NaN.
Wait for `Length > 0`, or preload the Animation with `ContentProvider:PreloadAsync`, and guard
the division (roblox-code `CombatWindows.playbackSpeed` returns 1 when Length is 0).

## 5. Priority masks, same priority blends

- Seven priorities, lowest to highest: Core, Idle, Movement, Action, Action2, Action3, Action4
  (docs). A higher-priority track overrides lower ones on every joint it poses; that is how an
  authored idle kills the default walk (see SKILL.md, "An authored clip breaks the ones you did
  not author").
- **Two tracks at the SAME priority blend by weight** (docs). In a combo, jab still fading out at
  Action while cross starts at Action gives a 50/50 mush for the fade. Stop the previous step
  (short fade) before playing the next, or put the follow-up a priority higher.
- `WeightCurrent` moves toward `WeightTarget` over the fade; both are floats, so compare with a
  tolerance, not `==` (docs).

## 6. The default fade eats a fast move's start

`Play(fadeTime, weight, speed)` and `Stop(fadeTime)` default to a 0.1 s fade (docs). A jab whose
whole anticipation is 0.12 s spends most of it blending in from the previous pose, and the
strike reads soft. A player move changes pose on its first frame (`r6-force.md`): play attacks
with `Play(0.03)` or 0; hit reactions with `Play(0)` (they cut in hard, already displaced); only
the way OUT of a move blends (0.1 to 0.15 s).

## 7. Small API surprises (docs)

- After `Stop()`, further `Stop()` / `AdjustWeight()` calls may not behave as expected until
  `Play()` sets `IsPlaying` again.
- Changing `Looped` during playback takes effect only when the current loop finishes.
- `TimePosition` can only be set while the track is playing.
- `DidLoop` may also fire at the end of a NON-looped track; do not rely on it either way.
- `Stopped` fires when playback stops; `Ended` fires later, when the fade-out is done and the
  track no longer moves anything. Clean up on `Ended`.
- `KeyframeReached` only fires for keyframes with a non-default name; markers
  (`GetMarkerReachedSignal(name)`) are the tool for events.

## 8. Markers: connect once, and never as the gameplay clock

- Connect `GetMarkerReachedSignal("Hit")` ONCE per cached track, not on every `Play`. Each Play
  that connects again adds a listener, so the third swing spawns three hit effects.
- Markers are client-side cosmetic triggers (sound, smear, VFX). Whether a hit COUNTS comes from
  the move's data on the server: `roblox-code/references/combat-timing.md`. A marker is late on a
  throttled remote character (section 9) and can be skipped by a frame drop.

## 9. LOD: remote characters may animate at a lower rate

- `Animator.PreferLodEnabled` (default true): the engine may evaluate remotely simulated
  characters less often, by distance, screen coverage and frame budget (docs). False forces full
  rate on that Animator; doing it on many Animators costs performance (docs).
  `Workspace.ClientAnimatorThrottlingMode` turns throttling on or off for all of them.
- `Animator.EvaluationThrottled` is true on a frame where the Animator reused the previous pose;
  skip procedural offsets that frame or they fight the stale pose (docs).
- So: a far-away opponent's swing may step visibly, and its markers fire late. Do not drive
  another player's gameplay from their track on your client.

## 10. Hit-stop is AdjustSpeed(0), and the speed is saved once

`AdjustSpeed(0)` pauses a track; positive plays forward, negative backward (docs). Game hit-stop
freezes the attacker's and victim's tracks and restores the saved speed. Two overlapping hits
must save each track's speed only when it is first frozen, or the second hit saves 0 and the
character never unfreezes. `roblox-code/references/game-feel.md` and its `Juice` controller do
this; do not hand-roll a second hit-stop.

## 11. Procedural joint offsets go after the Animator

The Animator writes `Motor6D.Transform` every frame, so a procedural look-at or recoil written
earlier is overwritten. Write it after animation has stepped and before physics (the
Motor6D docs say `RunService.Stepped`, now `PreSimulation`). **Measured 2026-12-03 for Bone.Transform:** a
RenderStepped write never showed (the Animator resets every bone after it) and a PreSimulation write did
(`traps.md` 45). In edit mode only the Animator's own step moves parts
(`traps.md` 33 and 42).

---

## Checklist for the code that plays clips

- [ ] One `LoadAnimation` per (Animator, clip), cached, rebuilt on `CharacterAdded`.
- [ ] `Animator:LoadAnimation`, never `Humanoid:LoadAnimation`.
- [ ] Own character on its client; NPCs on the server; Animator server-created and in Workspace.
- [ ] No division by `Length` before it is > 0.
- [ ] Combo steps do not blend 50/50 at one priority; attacks start with a near-zero fade.
- [ ] Marker connections made once per track; gameplay timing from data, not markers.
- [ ] Track count per Animator logged in the first playtest (it should stay flat).

Sources: create.roblox.com Animator, AnimationTrack and "Using animations" pages (2026-12-02);
the 256 figure and the load-once fix from DevForum reports of the engine warning. 2026-12-02.
