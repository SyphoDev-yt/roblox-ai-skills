# Effects on a character

Rules for every effect that sits on, comes out of, or stands in for a body: fist fire, auras, smears and
afterimages, fire from a hit, summoned human-like figures, and the caster's own rig. Each one came from a
correction on real work.

## The rig is Roblox's real rig

- Characters, dummies and casters use the rig Roblox itself makes:
  `Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R6 or R15)` (or Studio's Rig Builder).
  Read joint positions and C0/C1 from that rig. Never box GLBs, a self-cut copy or retyped Motor6D values, not even
  for a test: they drift from what plays in game.
- The motion you show plays on that rig in Studio (Roblox's Animator playing a KeyframeSequence, or an
  edit-mode pose strip of frozen copies). A Blender render is for your own numbers only.
- R6 or R15 is the game's choice (Roblox favours R15 for new games). Ask before switching a project that already
  uses R6. Say plainly what a rig is built from before presenting it.

## Human-like figures a move summons are rigs

Guardian spirits, giant armoured figures, clones, other characters: build each as an animated Roblox rig posed by
the kit (`def.actors` with `rig.model = "<Name>"`, see `sim/studio_kit.js` `M.ACTORS`), never loose meshes or
particles shaped like a body. One spec per figure keeps them rebuildable.

## Locked to a body part, judged from the game camera

- An effect on a character is anchored to a named body part: an Attachment in the hand, `LockedToPart` particles.
  No per-frame camera maths for placement: no BillboardGui `StudsOffset` toward the camera, no line-of-sight pushes,
  no `AlwaysOnTop`. Camera-relative offsets drift on screen and a viewer sees it at once. If a push is the only way
  to stop a limb slicing a card, gate it on a camera-to-part visibility ray.
- It must read from every angle, above all from the game camera behind the player. Before showing, check it from
  behind (walking and in stance), from both sides and mid-move. It stays on its part (the middle of the fist, not
  its back), uses that part's real on-screen colour, and is hidden when a nearer body part is in the way. Idle
  effects stay locked to the part; particles trail only during fast moves (fire that ended up "on the back of the
  fist" or "at the back" was the defect this fixed).
- Fixing WHERE an effect sits never changes how it looks: size, drawing, colours and layers stay identical. If the
  same look cannot be kept, say so and ask before changing it. A half-tuned test frame on screen reads to a viewer
  as the result.

## Fire or aura that covers a body part (fists, cloaks)

Build it as a drawn shroud rather than loose particles:
- a drawn shroud made from the part's distance field, with a boiling outline whose lobes swell, rise and pop, a rim
  band, and more see-through over the body itself;
- a separate soft glow layer (an additive flame washes to white on a bright stage);
- played as a drawn loop locked to the part (rules above), on the part for the whole move, partly transparent with
  a visible glow, never covering the character's face.
Flat cel "sticker" flames and particle-only fire were rejected. Colour drawn fire with a heat ramp (white-yellow
core, orange body, red-brown edges), not a single flat colour.

## Fire from a hit goes at the target

Fire born at a hit is fixed in the world where the blow landed and aimed from the attacker toward the target. It is
never parented to a limb that then retracts: a kick's fire fan rode the foot back to the attacker's own body. The
limb that strikes is the one that burns for the move; on a kick the fists go out.

## Drawings that stand in for limbs take the player's avatar colours

A smear, a run whirl or an afterimage that replaces body parts matches its reference in shape, timing and layers,
but its colours come from the avatar the player has on, never from the reference's avatar. Build it from the
player's own limbs (ViewportFrame pictures of the real limb, torn bars in the limb's own colour read at run time),
never from a hand-set colour table, or a different avatar breaks it.
