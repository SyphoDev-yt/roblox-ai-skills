# Storyboard (step 0b): approved before any timeline

A storyboard is the cheapest place to find a staging mistake. The first one this skill made caught
three in minutes that would each have cost a build round:
- a finger spin on an R15 avatar, whose hands are blocks with no fingers;
- a water blast thrown at a player who faced away from the thrower, so it would have hit the back of the head;
- the water standard (realistic physics) was only implied, and it decides the hardest technical work.

The flow that works: the user describes the beats in their own words, the storyboard turns them
into shots, they correct it in a few rounds, and only then is anything built.

## 1. The shot table (design/storyboard.md)

One row per shot. Every column is filled, even if the answer is "None". `new_project.py` writes an
empty table to start from.

| # | Time (s) | Camera | Action | Effects | Sound |
|---|---|---|---|---|---|
| 1 | 0.0 to 1.2 | Medium wide from behind, slow push in | What the body does, in plain words | What the effects do | What we hear |

- **Camera** names the size, angle and move with the words in `shot-grammar.md` (medium close-up,
  low angle, orbit 180, push in, pull out, insert). One move per shot unless it is a deliberate
  combined move.
- **Time** follows the shot-length rules in `shot-grammar.md` section 5. Total length goes in the
  header. A beat that needs a hold says so ("held 0.3 s").
- **Action** says who faces whom. Anything thrown, shot or splashed names what it hits.
- **Sound** leads picture: write the silences ("3 frames of silence, then a clunk").

Under the table, write the **rules that hold in every shot**, each with its reason. Examples:
"realistic water physics in every shot", "any R15 avatar at 90-105% height", "manga only".
A standard that is only in the sketches gets lost in the handoff.

## 2. The sketches (design/storyboard/)

`new_project.py` copies the worked example (`scripts/storyboard/examples/example_panels.py`, a
6-shot duel with its shot table in the docstring) to `design/storyboard/panels.py`. Replace its
panels with yours, then:

```bash
python design/storyboard/panels.py
python <roblox-cutscene>/scripts/storyboard/render.py design/storyboard
```

`render.py` needs Microsoft Edge or Google Chrome (headless). `sketch.py` holds the primitives
(mannequin `fig`, `hand_block` for R15 close-ups, `water`, `ripples`, `burst`, `arrow`, `push_in`,
`pull_out`, `orbit`, `cam_icon`, `label`). One 800x450 panel per shot. Its conventions:
- **red is the camera:** the top-left label names size, angle and move; arrows show the move;
- **blue is magic, water and effects**, gold is the hero prop, ink figures are people;
- low fidelity on purpose. Staging, eyelines and the camera are the point, not looks.

Look at `sheet.png` before showing it. Labels crossing arrows, a prop hidden behind a figure and
two panels that read the same are all fixed at this stage.

## 3. The pre-build check (go through it before asking for approval)

- **Rig:** do the sketches match the real rig? R6 or R15; R15 hands have no fingers; the
  avatar may be the player's own at any body scale (height 90-105%, width 70-100%).
- **Facing and eyelines:** in every shot, who faces whom, and does every thrown or fired thing
  hit the side it should? Read the shots in pairs: a cut that changes who faces the camera needs
  an action that turns them.
- **Canon:** for a licensed IP, does every character, move and condition exist in the licensed
  source, and does it look right there (a licence may cover only one medium, such as the manga)?
  Anything you add must not contradict canon.
- **Engine reach:** which shots need something the engine does not do yet (R15 posing, a
  simulated water surface, a new physics type)? List them; they become the build's first checks.
- **Phone budget:** mark the shot with the most effects. That is the one to measure first.
- **Reuse:** if the cutscene is a template (one per key, per boss, per spirit), say which shots
  are shared and which values change.

## 4. Approval, then hand-off

Show the sheet and the table, and wait for approval. Corrections go into BOTH the table and the
panel (redraw the panel, don't just edit the caption). When it's approved:
- the table goes into the build brief verbatim, so a fresh session needs nothing else;
- the panels are the left half of the storyboard-vs-ours sheet at the end (step 7 and step 8).

## 5. Sharing it on a board (optional)

If the user keeps an online whiteboard, the panels go up as images inside one frame, with the
captions as shapes under each panel (`png/pNN.png` are 1600x900). A redrawn panel goes on top of
the old one; ask before deleting the old one. Never put private links (chat artifacts, drafts) on
a shared board.
