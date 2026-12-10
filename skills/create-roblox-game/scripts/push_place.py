#!/usr/bin/env python3
"""Push a Rojo project into an ALREADY OPEN Studio place, with no Rojo plugin click and no reopen.

    python push_place.py --dir <game>            # builds, copies, prints the Luau to run in Studio
    python push_place.py --dir <game> --gui src/gui

Why this exists (2026-11-29): the user asked for the game to be built in the Place1 they had open,
from their phone. `rojo serve` needs someone to press Connect in Studio, and `reload_place.py` opens
its OWN Studio window, which is not the place they named. The route that needs neither was already
proven for meshes: build a model file into
Studio's own content folder and load it with `game:GetObjects("rbxasset://...")` from execute_luau.
Disk stays the only source of truth; this is a build-and-load, not an edit in Studio.

What it does:
  1. writes <game>/work/push/push.project.json: one Folder holding a folder per target service, each
     pointing at the same paths default.project.json serves;
  2. `rojo build` that to <Studio content>/<slug>_push/<slug>_<n>.rbxm (a new name per push, because
     rbxasset loads can be cached by name);
  3. writes <game>/work/push/load.luau and prints it. Run that text with execute_luau (Edit DataModel).
     It replaces each top-level child by name in ReplicatedStorage, ServerScriptService,
     StarterPlayer.StarterPlayerScripts and StarterGui, touches nothing else, and returns a one-line
     report with instance counts so a push that loaded nothing is visible. It never yields: execute_luau
     drops a script's return value if it yields.

The symptom of skipping this and pasting sources by hand: Studio drifts from disk, and the four code
gates stop describing what is running.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path


def studio_content() -> Path:
    base = Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "Versions"
    hits = [p for p in base.iterdir() if (p / "RobloxStudioBeta.exe").exists()]
    if not hits:
        raise SystemExit(f"no RobloxStudioBeta.exe under {base}")
    hits.sort(key=lambda p: (p / "RobloxStudioBeta.exe").stat().st_mtime, reverse=True)
    return hits[0] / "content"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True, help="the game folder (holds default.project.json)")
    ap.add_argument("--gui", default="src/gui", help="folder of StarterGui instance files, if it exists")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    proj = json.loads((root / "default.project.json").read_text(encoding="utf-8"))
    slug = re.sub(r"[^a-z0-9]+", "", proj["name"].lower()) or "game"

    tree = {"$className": "Folder"}
    src = proj["tree"]
    if "ReplicatedStorage" in src:
        tree["ReplicatedStorage"] = {"$className": "Folder", **{k: v for k, v in src["ReplicatedStorage"].items() if not k.startswith("$")}}
    if "ServerScriptService" in src:
        tree["ServerScriptService"] = {"$className": "Folder", **{k: v for k, v in src["ServerScriptService"].items() if not k.startswith("$")}}
    sps = src.get("StarterPlayer", {}).get("StarterPlayerScripts")
    if sps:
        tree["StarterPlayerScripts"] = {"$className": "Folder", **{k: v for k, v in sps.items() if not k.startswith("$")}}
    gui = src.get("StarterGui")
    if gui and "$path" in gui:
        # StarterGui served straight from a folder of instance files
        tree["StarterGui"] = {"$path": gui["$path"]}
    elif gui:
        tree["StarterGui"] = {"$className": "Folder", **{k: v for k, v in gui.items() if not k.startswith("$")}}
    elif (root / a.gui).is_dir():
        tree["StarterGui"] = {"$className": "Folder", "$path": a.gui}

    # paths in the push project are relative to work/push, two levels down
    def rebase(node):
        if isinstance(node, dict):
            return {k: (f"../../{v}" if k == "$path" else rebase(v)) for k, v in node.items()}
        return node

    push_dir = root / "work" / "push"
    push_dir.mkdir(parents=True, exist_ok=True)
    (push_dir / "push.project.json").write_text(json.dumps({"name": "Push", "tree": rebase(tree)}, indent=2), encoding="utf-8")

    out_dir = studio_content() / f"{slug}_push"
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("*.rbxm"):
        try:
            old.unlink()
        except OSError:
            pass
    name = f"{slug}_{int(time.time())}.rbxm"
    r = subprocess.run(["rojo", "build", str(push_dir / "push.project.json"), "-o", str(out_dir / name)],
                       cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr, file=sys.stderr)
        return 1

    lua = f'''local objs = game:GetObjects("rbxasset://{slug}_push/{name}")
local root = objs[1]
local targets = {{
	ReplicatedStorage = game:GetService("ReplicatedStorage"),
	ServerScriptService = game:GetService("ServerScriptService"),
	StarterPlayerScripts = game:GetService("StarterPlayer").StarterPlayerScripts,
	StarterGui = game:GetService("StarterGui"),
}}
local report = {{}}
for _, folder in root:GetChildren() do
	local target = targets[folder.Name]
	if target then
		for _, child in folder:GetChildren() do
			local old = target:FindFirstChild(child.Name)
			if old then old:Destroy() end
			local n = #child:GetDescendants()
			child.Parent = target
			table.insert(report, folder.Name .. "." .. child.Name .. "(" .. n .. ")")
		end
	end
end
root:Destroy()
return "pushed {name}: " .. table.concat(report, ", ")
'''
    (push_dir / "load.luau").write_text(lua, encoding="utf-8", newline="\n")
    print(lua)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
