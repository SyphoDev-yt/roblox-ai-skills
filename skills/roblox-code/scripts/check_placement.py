#!/usr/bin/env python3
"""Find instance files that try to place a part with a `Position` or `Orientation` property.

DEFECT IT EXISTS FOR (2026-10-31, a physics game's map section): a generated Map.model.json gave every
part "Position": [x, y, z]. Position does not serialize, so Rojo dropped it without a word and the whole
blockout stacked at the origin. rojo build, lune, selene, stylua and a live play all passed: dummies walked,
disasters caught them, the economy ran. One screenshot showed a single slab. Use the CFrame property:
    "CFrame": {"CFrame": {"position": [x, y, z], "orientation": [[1,0,0],[0,1,0],[0,0,1]]}}

    check_placement.py [src_dir ...]      # exit 1 on any finding
    check_placement.py --self-test
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DROPPED = ("Position", "Orientation", "Rotation")
# Only 3D parts are placed this way: a GUI object's Position and Rotation are real, serialized properties.
PARTS = ("Part", "MeshPart", "WedgePart", "CornerWedgePart", "TrussPart", "SpawnLocation", "Seat", "VehicleSeat")


def walk(node: dict, path: str, out: list[str]) -> None:
    name = node.get("name") or node.get("Name") or "?"
    here = f"{path}/{name}"
    props = node.get("properties") or node.get("Properties") or {}
    is_part = (node.get("className") or node.get("ClassName")) in PARTS
    for key in DROPPED if is_part else ():
        if key in props:
            out.append(f"{here}: {key} is dropped by Rojo, set CFrame")
    for child in node.get("children") or node.get("Children") or []:
        walk(child, here, out)


def scan(text: str, name: str) -> list[str]:
    out: list[str] = []
    walk(json.loads(text), name, out)
    return out


def self_test() -> int:
    bad = '{"className":"Folder","children":[{"name":"A","className":"Part","properties":{"Position":[1,2,3]}}]}'
    good = '{"className":"Folder","children":[{"name":"A","className":"Part","properties":{"CFrame":{}}}]}'
    assert len(scan(bad, "bad")) == 1, "must catch a Position property"
    gui = '{"className":"ScreenGui","children":[{"name":"A","className":"Frame","properties":{"Position":[0,0]}}]}'
    assert scan(gui, "gui") == [], "a GUI Position is a real property, not a defect"
    assert scan(good, "good") == [], "must pass a CFrame property"
    print("self-test ok")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--self-test" in args:
        return self_test()
    roots = [Path(a) for a in args] or [Path("src")]
    found: list[str] = []
    for root in roots:
        for path in sorted(root.rglob("*.model.json")):
            found += scan(path.read_text(encoding="utf-8"), str(path))
    for line in found[:20]:
        print(line)
    print(f"{len(found)} placement finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
