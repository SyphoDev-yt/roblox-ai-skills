"""Scaffold a cutscene project, or refresh its engine copy.

    python new_project.py "<your projects folder>/MyCutscene" --name "Title"
    python new_project.py <project> --update-engine      # copy the latest engine + boot into runtime/

Layout:
  design/cutscene.md   intent: why these characters, value change, geography, beats
  design/storyboard.md shot table + rules; design/storyboard/ panels.py, svg/, png/, sheet.png (step 0b)
  build/timeline.py    the cutscene (from templates/timeline.py) -> runtime/CutsceneData.lua
  runtime/             CutscenePlayer.lua, CutsceneBoot.client.lua, CutsceneData.lua, VFXKit.lua
  faces/spec.json      faces.py input (a sample original character to start from); faces/out/*.png; faces/ids.txt
  lines/               speed-line images (make_lines.py) and lines/ids.txt
  sfx/                 roblox-sfx spec/candidates/manifest
  kits/                roblox-vfx Studio kits (<name>.luau) + asset_ids.json, via scripts/kits.py add
  vfx/recipes          small bursts only (DustCloud, DustRing, HitShards, Poof): emit_luau.py -> runtime/VFXKit.lua
  work/rec             playtest recordings and sheets
The engine is COPIED into each project so a later skill change never alters a finished cutscene.
Existing files are never overwritten (only the engine copy in runtime/).
"""
import argparse
import json
import os
import shutil

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# An original sample character (not based on any existing one): edit it, add your own characters.
SAMPLE_FACES = {
    "hero": {
        "skin": [234, 184, 146],
        "base": {"eyes": {"iris": [[30, 60, 120], [110, 170, 240]], "lid": 0.15, "tilt": 6},
                 "brows": {"angle": 10}, "mouth": "flat", "extras": []},
        "expressions": {
            "neutral": {},
            "determined": {"eyes": {"lid": 0.3}, "brows": {"angle": 24}, "mouth": "frown"},
            "shout": {"brows": {"angle": 28}, "mouth": "shout", "extras": ["vein"]},
            "hurt": {"eyes": {"tilt": -6, "closed_left": "squeeze"}, "brows": {"angle": -14}, "mouth": "clench",
                     "extras": ["sweat"]},
            "powered": {"eyes": {"iris": [[200, 120, 20], [255, 220, 90]], "lid": 0.3, "pupil": "small"},
                        "brows": {"angle": 26}, "mouth": "smirk"},
        },
    }
}

STORYBOARD_MD = """# {name}: storyboard

Total: ? s. Approved: no.

| # | Time (s) | Camera | Action | Effects | Sound |
|---|---|---|---|---|---|
| 1 | 0.0 to ? | size, angle, move | who does what, facing whom | None | what we hear |

## Rules that hold in every shot (each with its reason)

-

## Pre-build check

- Rig:
- Facing and eyelines:
- Canon (licensed IP only):
- Engine reach:
- Phone budget (heaviest shot):
- Reuse:
"""


def write_new(path, text):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--name", default="Untitled cutscene")
    ap.add_argument("--update-engine", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    for d in ("design", "design/storyboard", "build", "runtime", "faces/out", "lines", "sfx", "kits", "vfx/recipes",
              "work/rec"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    for f in ("CutscenePlayer.lua", "CutsceneBoot.client.lua"):
        shutil.copy2(os.path.join(SKILL, "scripts", "luau", f), os.path.join(root, "runtime", f))
    print("engine copied to", os.path.join(root, "runtime"))
    if a.update_engine:
        return
    src = open(os.path.join(SKILL, "templates", "timeline.py"), encoding="utf-8").read()
    write_new(os.path.join(root, "build", "timeline.py"),
              src.replace("__TITLE__", a.name).replace("__SKILL_SCRIPTS__", os.path.join(SKILL, "scripts")))
    write_new(os.path.join(root, "design", "cutscene.md"),
              f"# {a.name}\n\n## Why these characters\n\n## Value change\n\n## Geography (the 180 line)\n\n"
              "## Beats\n\n| Beat | Time | What happens | Faces |\n|---|---|---|---|\n")
    write_new(os.path.join(root, "design", "storyboard.md"), STORYBOARD_MD.format(name=a.name))
    example = os.path.join(SKILL, "scripts", "storyboard", "examples", "example_panels.py")
    if os.path.exists(example):
        write_new(os.path.join(root, "design", "storyboard", "panels.py"),
                  open(example, encoding="utf-8").read().replace("__SKILL_STORYBOARD__",
                                                                 os.path.join(SKILL, "scripts", "storyboard")))
    write_new(os.path.join(root, "faces", "spec.json"), json.dumps(SAMPLE_FACES, indent=1) + "\n")
    print("project ready:", root)
    print("next: write design/cutscene.md, then the storyboard (python design/storyboard/panels.py, then\n"
          f"      python \"{os.path.join(SKILL, 'scripts', 'storyboard', 'render.py')}\" design/storyboard)")


if __name__ == "__main__":
    main()
