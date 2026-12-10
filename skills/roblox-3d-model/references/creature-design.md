# Creature design and form: rules to apply before and after a creature mesh

Distilled 2026-12-01 from two MIT-licensed skills by Scenario Inc. (github.com/scenario-labs/skills @0a105d2):
`scenario-zbrush-character-creature` (critique.md, expert-notes.md, procedures.md) and
`scenario-blender-sculpting` (critique.md, SKILL.md, expert-notes.md), themselves ported from edemaistre's
expert-skills. The ZBrush skill itself was not installed (needs ZBrush 2026 on macOS and an unreviewed bridge).
These are the parts that transfer to a low-poly Roblox creature. Paraphrased, not copied.

Use them at TWO points of this skill: when writing the concept prompt (stage 1) and when judging
`render_check.py` / the orient sheet (stage 4b onward). They are craft rules, not measured facts about Roblox.

## Design (before any mesh exists)

1. **Story, then biology, then appeal.** Every feature needs a reason in the creature's life (what it eats,
   how it moves, what hunts it). Cut a pretty feature that breaks the story.
2. **Blend 2-3 real animals with no visible seam.** Keep the big masses earthly and believable; put the alien
   detail only where the camera gets close.
3. **The head is the focal point and sets the body.** Design it first, starting from the skull.
4. **Plan rest zones and rich zones** before detail: large quiet areas so the few detailed ones read.
5. **One or two exaggerations, and the neighbours follow.** Stylise by pushing one or two proportions (a huge
   jaw, tiny legs) and adjusting the parts next to them. Never just stretch everything.

## Silhouette and readability (judge on the render)

6. **Read it as a silhouette first.** Fill it black: is it still this creature? It must survive repetition:
   tile a thumbnail to see a herd or a mob of it.
7. **"Say it or don't" at thumbnail size.** Look at the 128 px version: anything that does not read there is
   noise in a Roblox game.
8. **70/30, never 50/50.** Unequal splits of mass, length and colour. S and C curves, no parallel lines.
   Flare at the top, taper toward the ground.
9. **The blockout is 90-95% of a low-poly creature.** Fix the mass before anything else; surface detail only
   restates it. Subdivided cubes and plain ellipsoids read as balloons: give masses planes and a direction.
10. **A part attached at only two points floats in profile.** Give it a side wall where it meets the body.
11. **No detail smaller than the game camera resolves.**

## Anatomy details that read at Roblox scale

12. **Asymmetry goes into the big forms, not into scars:** one orbit rim higher, a jaw corner, one nostril, one
    horn's angle. A perfectly mirrored creature reads as a toy.
13. **Horns and tusks grow from the skull,** taper and twist, and are not obvious copies of each other. Model
    them straight, then bend. Cracks run from large to small.
14. **Scales follow the muscles; skin folds lie across each bend** (throat, jaw hinge, joints).
15. **Eyes are two aimed eyeballs, never one mirrored copy.** About 19-21 degrees of lid over the eye reads
    relaxed, about 14 sleepy; the brow angle sets the mood. Expression lives in the eyes and brow.
16. **Resolve the mouth both open and closed** if it will animate. A mouth move of about 1/8 of the mouth width
    reads; smaller ones vanish.
17. **Wear and dirt** (for the paint spec): dirt from the ground up, chips at the first
    point of contact.

## Review order (each pass, stop at the first failure and fix that)

Silhouette -> big planes with cavity/AO off -> from below and from above -> a long lens (85-95 mm) -> lines and
flow -> the 128 px thumbnail -> blurred -> upside down. Approve anatomy in grey before any colour. **The render
beats the metric:** fix the single weakest thing, re-render, look again. Touching the same region twice means
re-plan it, not add more strokes.
