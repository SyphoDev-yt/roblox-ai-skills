"""__TITLE__ - the cutscene as data. Run:  python build/timeline.py  -> runtime/CutsceneData.lua

Intent and beats: design/cutscene.md. Shots: design/storyboard.md (approved before this file grows).
Screen time throughout. Positions relative to ORIGIN (on the ground at the stage centre). Check
which world side is screen-left for your cameras before staging (traps.md #1).

The starter below is a placeholder 6 s beat with two actors, "Hero" and "Rival", so the build runs
on a fresh project. Replace the actor names with the rigs you put in
ReplicatedStorage.CutsceneActors, and the beat with your storyboard.
"""
import os
import sys

SKILL_SCRIPTS = r"__SKILL_SCRIPTS__"   # filled in by new_project.py
if not os.path.isdir(SKILL_SCRIPTS):
    SKILL_SCRIPTS = os.path.expanduser("~/.claude/skills/roblox-cutscene/scripts")
sys.path.insert(0, SKILL_SCRIPTS)
from cutscene.dsl import Scene, A, P  # noqa: E402,F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = (0, 0, 0)  # measure the ground: raycast at the stage centre in Studio

sc = Scene("__TITLE__", ORIGIN)
FACES = os.path.join(ROOT, "faces", "ids.txt")      # faces.py + upload_images.py write this
if os.path.exists(FACES):
    sc.load_ids(FACES)
# sc.load_lines(os.path.join(ROOT, "lines", "ids.txt"))      # make_lines.py + upload_images.py
sc.load_bank()                                  # your shared sound bank (roblox-sfx); skipped if absent
# sc.load_sounds(os.path.join(ROOT, "sfx", "manifest.json"))   # project sounds on top
# sc.cam_side = {"Hero": 1.0, "Rival": -1.0}   # head-local x that faces your cameras

hero = sc.actor("Hero", yaw=-90)     # yaw 0 faces -Z; -90 faces +X (toward the rival)
rival = sc.actor("Rival", yaw=90)    # faces -X

# Impact kit (see the DSL docstring):  sc.slam(t, at) . sc.contact(t, at) . sc.dust_cloud(t, at)
#   sc.sfx_var(t, sc.HITS) . sc.ragdoll(t, actor, vel) / sc.unragdoll(t, actor) on a later cut
#   sc.gravity(t, 70) . sc.fracture(...) . sc.physics_prop(...)

# --- Establish: wide, both fighters, sets the 180 line ---------------------------
sc.letterbox(0, 6.0)
sc.flash(0, 1.2, 1.0, (0, 0, 0), shape="out")          # black fade-in at t=0 (sheet.py finds t=0 from it)
hero.key(0, "idle_ready", -4)
rival.key(0, "stance", 4)
sc.move("wide_establish", 0, 2.4, (0, 6, -22), (0, 3, 0), 34, (0, 5, -18), (0, 3, 0), 30)

# --- Exchange: medium on the hero, cut on the strike --------------------------------
hero.key(2.4, "punch_wind", -3.2, ease="out")
hero.hold(2.9)                                         # anticipation hold
hero.key(3.05, "punch_hit", -1.6, ease="in")           # the strike ARRIVES on the impact frame
sc.static("medium_hero_low", 2.4, 3.05, (-6, 2.2, -6), A("Hero", "Torso"), 30)

rival.key(3.05, "hit_head", 3.2, ease="pop")
sc.impact(3.05, 0.1, ("wb", "bw"))
sc.shake(3.05, 0.4, 1.6)
sc.sfx_var(3.05, sc.HITS)
sc.move("reverse_rival_push", 3.05, 4.4, (7, 3.2, -5), A("Rival", "Torso"), 28, (6, 3.0, -4), A("Rival", "Torso"), 24)

# --- Hold: the rival looks up; the value change shows on the face -----------------
rival.key(4.4, "stance", 3.4)
sc.static("close_rival_hold", 4.4, 6.0, (4.2, 4.6, -3.2), A("Rival", "Head"), 22)

if __name__ == "__main__":
    sc.emit(os.path.join(ROOT, "runtime", "CutsceneData.lua"), os.path.join(ROOT, "build", "cutscene.json"))
