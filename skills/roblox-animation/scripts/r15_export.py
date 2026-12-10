"""R15 FK specs (r15kit format, annotated with "_lt_world") -> dump.json + one real .rbxm per clip, no Studio.

WHY IT EXISTS (2026-11-06): the first headless R15 export, written inside one game project, hardcoded its four
clip names and its specs/build folders, so every new game copied and hand-edited it. This is the same exporter
with paths as arguments.

  python r15_export.py --out <build dir> <spec.json> [<spec.json> ...]

Axis map = to_roblox.map_rot (limb bones rx=-bx ry=-by rz=bz; body bones identity). The LowerTorso Pose
position is the Blender-evaluated joint displacement "_lt_world" (world dx, dy, dz) written into each key by an
annotate pass (pose the rig in Blender at each key, read the LowerTorso bone head in world space, subtract its
rest position), re-expressed in Roblox axes (dx, dz, -dy): ROOT's local axes on the community R15 rig are NOT
world axes, so to_roblox's ROOT map cannot be used for it. The annotate pass is NOT shipped with this skill;
write it for your rig, or use the to_roblox.py -> Studio dump -> upload_animation.py route instead.
Prove the result with a dump checker that redoes Roblox FK on the poses before upload.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import to_roblox as TR  # noqa: E402
import upload_animation as UP  # noqa: E402

PRIORITY = {"Core": 1000, "Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4, "Action4": 5}
CHILDREN = {}
for c, p in TR.TREE:
    CHILDREN.setdefault(p, []).append(c)
BONE_OF = {v: k for k, v in TR.JOINT.items()}


def rot_matrix(rx, ry, rz):
    a, b, c = map(math.radians, (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx  # CFrame.Angles(0,0,rz) * CFrame.Angles(0,ry,0) * CFrame.Angles(rx,0,0)


def joint_cf(key, joint):
    bone = BONE_OF[joint]
    d = key["bones"].get(bone, {})
    R = rot_matrix(*TR.map_rot(bone, d.get("rot", [0, 0, 0])))
    pos = [0.0, 0.0, 0.0]
    if joint == "LowerTorso":
        if "_lt_world" not in key:
            raise SystemExit("spec key has no _lt_world: run the annotate pass first")
        dx, dy, dz = key["_lt_world"]
        pos = [dx, dz, -dy]
    return [round(float(x), 6) for x in pos + list(R.ravel())]


def pose(joint, key):
    return {"name": joint, "cf": joint_cf(key, joint), "style": 0, "dir": 0, "weight": 1,
            "children": [pose(c, key) for c in CHILDREN.get(joint, [])]}


def clip_dump(spec):
    name = spec.get("rbx_name") or spec["name"]
    frames = []
    markers = spec.get("markers") or {}
    for i, k in enumerate(spec["keyframes"]):
        root = {"name": "HumanoidRootPart", "cf": [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1], "style": 0, "dir": 0, "weight": 0,
                "children": [pose("LowerTorso", k)]}
        marks = [{"name": m, "value": ""} for m, t in markers.items() if abs(t - k["t"]) < 1e-3]
        frames.append({"time": k["t"], "name": f"KF{i}", "poses": [root], "markers": marks})
    if abs(frames[-1]["time"] - spec["duration"]) > 1e-3:
        raise SystemExit(f"{name}: last key {frames[-1]['time']} != duration {spec['duration']}")
    if sum(len(f["markers"]) for f in frames) != len(markers):
        raise SystemExit(f"{name}: a marker did not land on a keyframe")
    return {"name": name, "priority": PRIORITY[spec.get("priority", "Action")], "loop": bool(spec.get("loop")), "keyframes": frames}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("specs", nargs="+")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dump = [clip_dump(json.loads(Path(p).read_text(encoding="utf8"))) for p in a.specs]
    (out / "dump.json").write_text(json.dumps(dump), encoding="utf8")
    UP.build(dump, out)
    for c in dump:
        print(f"exported {c['name']}: {len(c['keyframes'])} keys, {c['keyframes'][-1]['time']}s, loop {c['loop']}, priority {c['priority']}")
