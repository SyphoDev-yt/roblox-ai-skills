#!/usr/bin/env python3
"""Write a throwaway Rojo project that wraps a folder of .model.json files in a Folder,
so `rojo build -o x.rbxmx` + `rbxmx_apply.py --strip-root` can push them into Studio.

DEFECT IT EXISTS FOR (2026-10-08, a creature game, section 3): with Rojo's live sync
down (Creator Store plugin 7.2.1 vs CLI 7.4.1), rebuilt UI screens in src/ui had no
way into StarterGui. Building them to rbxmx and applying the property tree through
`studio_mcp.py luau --file` wrote 3,468 properties with zero failures, and kept the
IconName attributes already on the existing instances.

Usage:
  folder_project.py --src src/ui --out ui.project.json
  rojo build ui.project.json -o ui.rbxmx
  rbxmx_apply.py --rbxmx ui.rbxmx --parent game.StarterGui --strip-root --out apply_ui.luau
  studio_mcp.py luau --file apply_ui.luau
"""
import argparse
import glob
import json
import os


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, help="folder of .model.json files")
    ap.add_argument("--out", required=True, help="project file to write")
    a = ap.parse_args()
    tree = {"$className": "Folder"}
    for f in sorted(glob.glob(os.path.join(a.src, "*.model.json"))):
        tree[os.path.basename(f)[: -len(".model.json")]] = {"$path": os.path.abspath(f).replace("\\", "/")}
    json.dump({"name": "folder", "tree": tree}, open(a.out, "w", encoding="utf-8"))
    print(f"{len(tree) - 1} models -> {a.out}")


if __name__ == "__main__":
    main()
