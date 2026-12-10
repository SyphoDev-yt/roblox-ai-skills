#!/usr/bin/env python3
"""Create the workspace a build runs in, and the one document it runs from.

    new_game.py "Coin Dash" --dir ~/Projects/CoinDash

Lays down the roblox-code scaffold (by calling that skill's own scaffolder, so
there is one definition of a project and not two), then adds:

    design/game.json     THE CONTRACT. Every later stage reads a slice of this.
    design/*.json        one stub spec per stage, pre-filled from game.json
    assets/              where worker output lands
    BUILD.md             the stage checklist, with the exit criterion for each

game.json ships full of TODO markers on purpose. `validate.py` fails while any
remain, so the design stage cannot be skipped by accident - which is the failure
this whole layout is built to prevent, because every downstream skill silently
does something plausible when handed a vague spec.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

CODE_SKILL = Path.home() / ".claude" / "skills" / "roblox-code" / "scripts" / "new_project.py"

TODO = "TODO"

BUILD_MD = """# {title} - build checklist

One core loop. Every stage has an exit criterion that can be checked, not
eyeballed. A stage is not done because it produced files; it is done because its
criterion passed.

| # | Stage | Exit criterion | Done |
|---|---|---|---|
| 0 | preflight | every REQUIRED row green | [ ] |
| 0b | save the place | `place_state.py` says SAVED. **File > Save to File As, NEVER Ctrl+S** (that publishes) | [ ] |
| 1 | research | a findings file naming the genre with sources opened; roblox-market-research deep scan + `lifecycle.py` stage (INFANCY / early GROWTH); game-feasibility scorecard in `design/` | [ ] |
| 2 | design | `validate.py` passes: no TODO left, every referenced spec exists | [ ] |
| 3 | code | `roblox-code/scripts/check.py` every gate green | [ ] |
| 4 | map | `prove.py --json work/map/report.json` returns PASS, not UNVERIFIABLE; `check_contract.py` green | [ ] |
| 5 | meshes | manifest lists MEASURED bounds and tri counts, all under budget; templates installed | [ ] |
| 6 | ui | PNG and .model.json emitted from the same tree; `verify_ui.py` green; icons uploaded | [ ] |
| 7 | animation | verification renders exist AND were looked at against `_intent`; clips uploaded before publish | [ ] |
| 8 | vfx | roblox-vfx critic_gate and sim/tools gates pass; one sim sheet per effect looked at | [ ] |
| 9 | sfx | roles filled == roles requested, zero unfilled | [ ] |
| 10 | assembly | build stamp in Output, no duplicate modules, map + assets placed | [ ] |
| 10b | **wiring** | `verify_wired.py` green on the STATIC and the LIVE pass. Nothing generated is still a placeholder | [ ] |
| 11 | playtest | a human played it and reported back | [ ] |
| 12 | publish | place published and joinable | [ ] |

Re-save the place (File > Save to File) at every stage boundary. An unsaved
place cannot be reopened after a crash, and Studio does crash.

Stages 4 to 9 are the asset block and are mutually independent. They are the only
part of this list that may ever be fanned out, and only after a measurement says
so. Stages 10 to 12 are single-threaded by law: one thread touches Studio.

## Ledger

Every run is logged from the start, not reconstructed afterwards:

```
python ~/.claude/skills/roblox-build-orchestrator/scripts/run_log.py init --dir <absolute game folder>/build-runs --run {slug} --mode fanout
```
"""

GAME = {
    "title": "",
    "slug": "",
    "pitch": TODO + ": one sentence. What the player does, and what is at stake.",
    "core_loop": [TODO + ": step 1", TODO + ": step 2", TODO + ": step 3"],
    "win_condition": TODO,
    "lose_condition": TODO,
    "players": {"min": 1, "max": 4},
    "session_minutes": 8,
    "out_of_scope": [
        "progression",
        "shop",
        "datastore",
        "anything that is not the one core loop",
    ],
    "stages": {
        "map": {"spec": "design/map.json", "status": "todo"},
        "meshes": {"spec": "design/meshes.json", "status": "todo"},
        "ui": {"spec": "design/ui.json", "status": "todo"},
        "animation": {"spec": "design/animations.json", "status": "skip"},
        "vfx": {"spec": "design/vfx.json", "status": "skip"},
        "sfx": {"spec": "design/sfx.json", "status": "todo"},
    },
    "systems": [
        {
            "name": TODO + "Service",
            "side": "server",
            "owns": TODO + ": the one piece of state this service is authoritative for",
        }
    ],
    "config": {TODO + "Tunable": 0},
    "publish": {"universe_id": None, "place_id": None},
}

STUBS = {
    "design/map.json": {
        "name": TODO,
        "theme": TODO,
        # Added 2026-11-09: every roblox-map blockout emitter reads `layout` (section 2).
        "layout": {"kind": TODO + ": plots|groves|line|road|islands (see each blockout_*.py docstring)"},
        "note": "roblox-map spec. Build from a REFERENCE IMAGE, never from imagination. Reuse the game's "
                "own models first. `layout` drives the section-2 blockout; list the parts the game finds "
                "by name in `game_names` so check_contract.py can hold the dressed map to them.",
    },
    "design/meshes.json": {
        # batch.py reads a top-level preset and per-asset preset/seed/studs (studs 0 = no scale target).
        "preset": "prop",
        "assets": [
            {"name": TODO, "prompt": TODO + ": a shaded 3D toy render of ...", "tris": 6000,
             "studs": TODO + ": the asset's longest side in studs"}
        ],
        "note": "roblox-3d-model. Route by SHAPE CLASS first (existing model / organic batch / Kiln for hard "
                "surface / a hair skill if you have one; no Kaggle). preset creature|prop. Colour: PAINT "
                "it (paint_texture.py), never project it. Pass this file to batch.py with --manifest.",
    },
    "design/ui.json": {
        "screens": [{"name": TODO, "elements": []}],
        "note": "The list of screens. roblox-ui builds each page from a generated ui_build spec "
                "({name, theme, resolution, children}); one tree emits the PNG, the .model.json and the Luau.",
    },
    "design/animations.json": {
        "rig": "R15",
        "clips": [{"name": TODO, "reference": TODO}],
        "note": "roblox-animation. Match a reference by ANGLE and fraction-of-reach, not distance.",
    },
    "design/vfx.json": {
        "effects": [{"name": TODO, "trigger": TODO, "look": TODO}],
        # Was "harvest, never generate" until 2026-10-29: a harvested pack is a study set, not something to ship.
        "note": "roblox-vfx. Build by its authoring route (\"HIGH-QUALITY VFX, every time\"): our own textures and meshes "
                "through the sim, fxpolish.polish() on every effect, the sim/tools gate. Never ship harvested textures.",
    },
    "design/sfx.json": {
        "name": TODO,
        "roles": [
            {
                "name": TODO,
                "query": TODO,
                "kind": "SoundEffect",
                "min_len": 0.1,
                "max_len": 5.0,
                "volume": 0.5,
            }
        ],
        "note": "roblox-sfx. One role per thing the game needs a sound FOR.",
    },
}


def slugify(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", name.title()) or "Game"


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(json.dumps(data, indent=1) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("title")
    ap.add_argument("--dir", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    root = Path(a.dir).expanduser()
    slug = slugify(a.title)

    if not CODE_SKILL.exists():
        raise SystemExit(f"roblox-code skill not found at {CODE_SKILL}. Run preflight.py.")

    cmd = [sys.executable, str(CODE_SKILL), a.title, "--dir", str(root)]
    if a.force:
        cmd.append("--force")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout + result.stderr)
        raise SystemExit("scaffold failed - nothing else was written")

    game = json.loads(json.dumps(GAME))
    game["title"] = a.title
    game["slug"] = slug
    write_json(root / "design" / "game.json", game)

    for rel, body in STUBS.items():
        write_json(root / rel, body)

    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "assets" / ".gitkeep").touch()
    with open(root / "BUILD.md", "w", encoding="utf-8", newline="") as fh:
        fh.write(BUILD_MD.format(title=a.title, slug=slug))

    print(f"\ngame workspace ready at {root}")
    print("  design/game.json   the contract - fill it in before any stage runs")
    print("  BUILD.md           the checklist, with an exit criterion per stage")
    print("\nnext:")
    print(f"  cd {root} && aftman install && wally install")
    print("  # design stage: replace every TODO in design/*.json")
    print("  python ~/.claude/skills/create-roblox-game/scripts/validate.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
