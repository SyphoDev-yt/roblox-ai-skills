#!/usr/bin/env python3
"""Author EXTRA clips (idle, tired, ...) for a skinned GLB rig whose own clips were rebuilt by
glb_clips.py, as an upload_animation.py dump. No Blender, no Studio paste.

WHY (2026-12-04): a Meshy reindeer rig shipped Walking/Running but the game
also needed an Idle and a Tired. glb_clips.py rebuilds a GLB's OWN clips; nothing authored NEW
ones on a non-R15 bone rig. This takes the pose tree from an existing dump (so the hierarchy is
exactly the one that already binds and plays) and keys rotations on named bones.

Rotations are given in the CREATURE's terms, not the GLB's axes, because Meshy rigs can sit
yawed in their own file (the reindeer's spine runs ~40 deg off +Z): the forward axis is measured
from the GLB (rear bones -> front bones, horizontal), then
    pitch  + = nose/front end DOWN (about up x forward)
    yaw    + = turn to the creature's LEFT (about up)
    roll   + = about forward, right-hand rule
Every bone in such a rig has an identity rest rotation (glb_clips.py asserts the same), so a
Pose CFrame is a rotation in the armature frame. A bone not keyed keeps identity.

    python bone_clip.py --glb rig.glb --template dump.json --spec clips.json --out dump_extra.json
spec: {"forward": {"from": ["hips"], "to": ["head"]},
       "clips": [{"name": "Idle", "priority": "Idle", "loop": true,
                  "keys": [{"t": 0, "bones": {"neck1": {"pitch": 5, "yaw": 0}}, "ease": "Cubic"}]}]}
pos (optional per bone): [right, up, forward] in GLB units (the Animator scales it by ScaleTo).
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import struct
import sys

import numpy as np

PRIORITY = {"Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4, "Action4": 5, "Core": 1000}
STYLE = {"Linear": 0, "Constant": 1, "Elastic": 2, "Cubic": 3, "Bounce": 4}


def glb_world_positions(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    nodes = j["nodes"]
    par = {c: i for i, nd in enumerate(nodes) for c in nd.get("children", [])}
    out = {}
    for i, nd in enumerate(nodes):
        t, k = np.zeros(3), i
        while k is not None:
            node = nodes[k]
            r = node.get("rotation", [0, 0, 0, 1])
            if not np.allclose(r, [0, 0, 0, 1], atol=1e-4):
                sys.exit(f"bone_clip: {node.get('name')} has a non-identity rest rotation; "
                         "this tool assumes identity rests (Meshy rigs). Refusing to guess.")
            t = t + np.array(node.get("translation", [0, 0, 0]), dtype=float)
            k = par.get(k)
        out[nd.get("name", f"node{i}")] = t
    return out


def axis_angle(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    th = math.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * (K @ K)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--glb", required=True)
    ap.add_argument("--template", required=True, help="a glb_clips.py dump (pose tree to copy)")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    spec = json.load(open(a.spec, encoding="utf-8"))
    wp = glb_world_positions(a.glb)
    fw = spec["forward"]
    p0 = np.mean([wp[n] for n in fw["from"]], axis=0)
    p1 = np.mean([wp[n] for n in fw["to"]], axis=0)
    f = p1 - p0
    f[1] = 0
    f /= np.linalg.norm(f)
    up = np.array([0.0, 1.0, 0.0])
    lateral = np.cross(up, f)  # rotation about this by + puts the front end DOWN
    right = np.cross(f, up)  # creature's right, for pos offsets
    print(f"forward (GLB frame) = {np.round(f, 3).tolist()}  yawed {math.degrees(math.atan2(f[0], f[2])):.1f} deg off +Z")

    tmpl = json.load(open(a.template, encoding="utf-8"))
    tree = copy.deepcopy(tmpl[0]["keyframes"][0]["poses"])
    names = set()

    def reset(p):
        p["cf"] = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]
        p["style"], p["dir"], p["weight"] = 0, 0, 1
        names.add(p["name"])
        for c in p.get("children", []):
            reset(c)

    for p in tree:
        reset(p)

    out = []
    for clip in spec["clips"]:
        for k in clip["keys"]:
            for bn in k["bones"]:
                if bn not in names:
                    sys.exit(f"bone_clip: {clip['name']} keys unknown bone {bn!r}")
        kfs = []
        for k in sorted(clip["keys"], key=lambda k: k["t"]):
            poses = copy.deepcopy(tree)
            style = STYLE[k.get("ease", "Cubic")]

            def apply(p):
                p["style"] = style
                b = k["bones"].get(p["name"])
                if b:
                    R = (axis_angle(up, b.get("yaw", 0)) @ axis_angle(lateral, b.get("pitch", 0))
                         @ axis_angle(f, b.get("roll", 0)))
                    pos = b.get("pos", [0, 0, 0])
                    v = pos[0] * right + pos[1] * up + pos[2] * f
                    p["cf"] = [float(v[0]), float(v[1]), float(v[2])] + [float(x) for x in R.reshape(-1)]
                for c in p.get("children", []):
                    apply(c)

            for p in poses:
                apply(p)
            kfs.append({"name": "Keyframe", "time": float(k["t"]), "poses": poses})
        out.append({"name": clip["name"], "priority": PRIORITY[clip.get("priority", "Action")],
                    "loop": bool(clip.get("loop", True)), "keyframes": kfs})
        print(f"{clip['name']}: {len(kfs)} keys, {kfs[-1]['time']:.2f}s, priority {clip.get('priority')}")
    json.dump(out, open(a.out, "w", encoding="utf-8"))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
