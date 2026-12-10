"""Worked example: a 6-shot duel storyboard ("Hero vs Rival", ~9 s), original characters.

new_project.py copies this file into a project's design/storyboard/panels.py. Replace the panels
with your own shots, run it, then:  python <roblox-cutscene>/scripts/storyboard/render.py design/storyboard
Lessons it carries: every panel names size, angle and move in red; who faces whom is drawn, not
implied; the power shift is ONE camera move (shot 5: low orbit); the aftermath pulls out wide.

Its shot table (design/storyboard.md):

| # | Time (s) | Camera | Action | Effects | Sound |
|---|---|---|---|---|---|
| 1 | 0.0 to 2.2 | Wide profile two-shot, eye level, locked off | Hero (left) and Rival (right) face each other across a courtyard | Dust drifting | Wind, then silence |
| 2 | 2.2 to 3.4 | ECU on Hero's eyes, slow push in | Hero's eyes narrow (face: determined) | None | A single heartbeat |
| 3 | 3.4 to 4.2 | Medium, low angle on Hero | Hero winds up a right punch, held 0.3 s | Speed lines on the release | Whoosh leads the cut |
| 4 | 4.2 to 5.2 | Reverse medium on Rival, cut on action | The punch lands on Rival's jaw; Rival's head snaps back | Impact frame (2 flips), shake | Heavy hit, then a boom |
| 5 | 5.2 to 7.4 | Low orbit 90 deg round Rival | Rival steadies, rises; power-up (face: powered) | Aura burst, grade shift | Aura burst, hum |
| 6 | 7.4 to 9.0 | Pull out to wide, high angle | Hero now small and alone in frame; Rival towers | Dust settling | Hum fades to wind |

Rules that hold in every shot: R6 rigs (no elbows or fingers); Hero is always screen-left (the
180 line runs between them); the flash cap (no more than 3 flashes in any 1 s).
"""
import os
import sys

# Works from the skill folder and when copied into a project's design/storyboard/.
for _p in (r"__SKILL_STORYBOARD__", os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
           os.path.join(os.path.expanduser("~"), ".claude", "skills", "roblox-cutscene", "scripts", "storyboard")):
    if os.path.exists(os.path.join(_p, "sketch.py")):
        sys.path.insert(0, _p)
        break
from sketch import *  # noqa: E402,F401,F403

GROUND = 360
panels = {}

# 1. Wide profile two-shot: the 180 line runs between them. Locked off.
p = stars(2, 10, 180) + horizon(GROUND)
p += fig(220, GROUND, 170, face=True, rarm=[(0.13, 0.78), (0.2, 0.66), (0.24, 0.58)])
p += fig(580, GROUND, 180, face=True, larm=[(-0.13, 0.78), (-0.2, 0.66), (-0.24, 0.58)])
p += arrow(300, 250, 500, 250, INK, 2, "6 6", 10) + arrow(500, 262, 300, 262, INK, 2, "6 6", 10)
p += label(400, 236, "HERO", INK, 16, "middle") + label(400, 290, "RIVAL", INK, 16, "middle")
p += label(30, 52, "WIDE · PROFILE TWO-SHOT · LOCKED OFF")
panels[1] = svg(p)

# 2. ECU on the hero's eyes, slow push in.
p = '<rect x="0" y="120" width="800" height="210" fill="#e9c9a8" stroke="#222" stroke-width="3"/>'
for cx in (270, 530):
    p += f'<path d="M{cx - 90} 230 Q{cx} 170 {cx + 90} 230 Q{cx} 262 {cx - 90} 230 Z" fill="#fff" stroke="{INK}" stroke-width="6"/>'
    p += f'<circle cx="{cx}" cy="226" r="30" fill="#3d6fb3" stroke="{INK}" stroke-width="4"/><circle cx="{cx}" cy="226" r="11" fill="{INK}"/>'
    p += f'<path d="M{cx - 95} 160 L{cx + 95} 180" stroke="{INK}" stroke-width="14" stroke-linecap="round"/>'
p += push_in() + label(110, 52, "ECU · EYES · SLOW PUSH IN")
panels[2] = svg(p)

# 3. Medium, low angle: the hero winds up a right punch (held 0.3 s).
p = horizon(400)
p += fig(420, 560, 470, face=True, rarm=[(0.13, 0.78), (0.24, 0.72), (0.3, 0.8)],
         larm=[(-0.13, 0.78), (-0.06, 0.7), (0.02, 0.74)])
p += arrow(560, 200, 660, 150, INK, 3) + label(670, 140, "HOLD 0.3 s", INK, 16)
p += cam_icon(120, 410, -20) + label(30, 52, "MEDIUM · LOW ANGLE · WIND-UP")
panels[3] = svg(p)

# 4. Reverse medium on the rival, cut on action: the punch lands. Impact frame.
p = '<rect width="800" height="450" fill="#111"/>'
p += fig(470, 560, 470, face=True, fill="#111").replace(INK, "#fff")
p += burst(330, 190, 20, 120, 16, "#fff", 6, 1)
p += f'<rect x="150" y="170" width="180" height="40" fill="#fff" stroke="{INK}" stroke-width="3"/>'
p += label(30, 52, "REVERSE MEDIUM · CUT ON ACTION · IMPACT FRAME", "#ff6b6b")
panels[4] = svg(p, dark=True)

# 5. Low orbit round the rival while he rises: the power shift is one camera move.
p = horizon(GROUND)
p += fig(400, GROUND + 10, 300, face=True, larm=[(-0.13, 0.78), (-0.24, 0.66), (-0.3, 0.56)],
         rarm=[(0.13, 0.78), (0.24, 0.66), (0.3, 0.56)])
p += burst(400, 220, 150, 210, 20, BLUE, 4, 0.7)
p += orbit(400, 400, 300, 50, (180, 430), (260, 445))
p += cam_icon(110, 405, -30) + label(30, 52, "LOW ORBIT 90° · POWER-UP")
panels[5] = svg(p)

# 6. Pull out, high angle: the hero small, the rival towering. Aftermath.
p = '<path d="M0 450 L0 260 L800 200 L800 450 Z" fill="#e4ddcf"/>'
p += fig(250, 380, 80, face=False) + fig(520, 330, 230, face=True)
p += burst(520, 200, 70, 110, 14, BLUE, 3, 0.5)
p += pull_out() + label(30, 52, "WIDE · HIGH ANGLE · PULL OUT")
panels[6] = svg(p)


if __name__ == "__main__":
    out = os.path.dirname(os.path.abspath(__file__))
    print(len(write_panels(panels, out)), "panels written to", os.path.join(out, "svg"))
