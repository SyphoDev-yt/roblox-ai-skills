# Readability: easing, anticipation, strong poses, silhouette

Review checks for "does it read", built on the classic animation principles (slow in / slow out,
anticipation, staging, silhouette). Practitioner checks, not a measured study. `pose-recipes.md`
holds the numbers; this file holds the checks.

## Easing is a principle, not a keyframe type

"Easing" here means slow in / slow out as one of the 12 principles, not the Linear / Cubic
setting on a key. Apply it to the whole sequence: alternate fast and slow passages. Slow after
fast gives impact, slow before fast gives anticipation. Keep switching between them: all fast
cannot be read, all slow is boring.

## Anticipation

Before an action there is a preparation: a wind-up, or a small move the opposite way.
- A dash with no startup looks floaty. Give it a beat of drifting the other way first (back,
  away from where it is going), then go.
- A projectile that sits still and then shoots off looks like it teleported. Ease it out:
  stretch it along its path and drift it, speeding up exponentially, instead of 0 to full speed
  in one frame.

## Strong pose vs meh pose (an R6 punch)

| Meh pose | Strong pose |
|---|---|
| limbs and torso not fully extended | the arm's extension is clear |
| torso not rotated far enough toward the punch | torso fully rotated, for range |
| offhand unclear | offhand counterbalances |
| head staring down | head facing forward, toward the target |

A meh pose is not wrong in itself and can be fine when it is a deliberate choice.
For a contact key, check all four rows. `pose-recipes.md` gives the twist and lean numbers for
"fully rotated" (contact torso +20 to +26 and UpTorso +30 to +44, then overshoot in the
follow-through).

## Silhouette test

Black out the details (flat fill the character) and look at the key poses:
- you should still be able to tell what is happening;
- overlapping limbs (the arm in front of the torso from this camera) and under-exaggerated poses
  make it vague, so push the pose or turn it to the camera;
- across a shot, a silhouette that never changes size or shape reads stiff; change the pose or
  the camera distance through the shot.

Cheap check on a preview frame: threshold the character to black on a white background and look
at that, not the shaded render.
