#!/usr/bin/env python3
"""Turn a rigged GLB's own animation clips into Roblox KeyframeSequences (a Luau builder).

WHY (2026-12-04): a Meshy reindeer rig ships Walking and Running in its GLB.
An Open Cloud Model upload keeps the skinned mesh and its 44 bones but drops the clips, so they
are rebuilt here from the GLB's own channels, unchanged (no re-authoring).

Maths: every bone in this rig has an identity rest rotation, so Bone.Transform = rest^-1 * anim
= CFrame(delta_translation * POS_SCALE) * rotation(q). Bone-local frames are preserved by the
importer (Roblox bone positions == GLB translations x the model scale), so the deltas carry over.
POS_SCALE is a parameter because whether the Animator applies Model:ScaleTo to pose positions
is measured in Studio, not assumed.

    python glb_clips.py <rig.glb> --folder MyGame.Animations --prefix Reindeer
        --part geometry_0 --root-pose Body --dump-json dump.json     # then upload_animation.py
    (without --dump-json it prints a Luau builder instead; large, so prefer the dump route)
"""
from __future__ import annotations

import argparse
import json
import struct
import sys

import numpy as np


def load(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    binoff = 20 + n + 8

    def acc(i):
        a = j["accessors"][i]
        bv = j["bufferViews"][a["bufferView"]]
        nc = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        off = binoff + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(b[off:off + a["count"] * nc * 4], dtype=np.float32).reshape(a["count"], nc)

    return j, acc


def sample(t, v, at, quat=False):
    """LINEAR sampler at time `at` (slerp-free nlerp is fine at 24 fps keys; we sample on keys)."""
    i = int(np.searchsorted(t[:, 0], at - 1e-6))
    i = min(max(i, 0), len(t) - 1)
    if abs(t[i, 0] - at) < 1e-5 or i == 0:
        return v[i]
    a = (at - t[i - 1, 0]) / (t[i, 0] - t[i - 1, 0])
    out = v[i - 1] * (1 - a) + v[i] * a
    if quat:
        if np.dot(v[i - 1], v[i]) < 0:
            out = v[i - 1] * (1 - a) - v[i] * a
        out = out / np.linalg.norm(out)
    return out


PRIORITY = {"Idle": 0, "Movement": 1, "Action": 2, "Action2": 3, "Action3": 4, "Action4": 5, "Core": 1000}


def quat_matrix(q):
    x, y, z, w = (float(v) for v in q)
    return [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
            2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
            2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]


def write_dump(args, j, acc):
    """Every bone gets a Pose (identity when the clip does not key it) so the hierarchy is whole."""
    nodes = j["nodes"]
    skin = set(j["skins"][0]["joints"])
    parent = {c: i for i, nd in enumerate(nodes) for c in nd.get("children", [])}
    roots = [i for i in skin if parent.get(i) not in skin]

    def ident(name, kids):
        return {"name": name, "cf": [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
                "style": 0, "dir": 0, "weight": 1, "children": kids}

    out = []
    for an in j["animations"]:
        ch, times = {}, None
        for c in an["channels"]:
            s = an["samplers"][c["sampler"]]
            t, v = acc(s["input"]), acc(s["output"])
            ch[(c["target"]["node"], c["target"]["path"])] = (t, v)
            times = t if times is None or len(t) > len(times) else times
        frames = []
        for k in range(len(times)):
            at = float(times[k, 0])

            def pose(i):
                nd = nodes[i]
                rest = np.array(nd.get("translation", [0, 0, 0]), dtype=np.float64)
                tr, ro = ch.get((i, "translation")), ch.get((i, "rotation"))
                d = ((sample(*tr, at) - rest) if tr is not None else np.zeros(3)) * args.pos_scale
                q = sample(*ro, at, quat=True) if ro is not None else np.array([0, 0, 0, 1.0])
                kids = [pose(c) for c in nd.get("children", []) if c in skin]
                return {"name": nd["name"], "cf": [float(d[0]), float(d[1]), float(d[2])] + quat_matrix(q),
                        "style": 0, "dir": 0, "weight": 1, "children": kids}

            top = ident(args.part, [pose(r) for r in roots])
            if args.root_pose:
                top = ident(args.root_pose, [top])
            frames.append({"name": "Keyframe", "time": at, "poses": [top], "markers": []})
        out.append({"name": args.prefix + an["name"], "priority": PRIORITY[args.priority],
                    "loop": True, "keyframes": frames})
        print(f"{args.prefix + an['name']}: {len(frames)} keys, {float(times[-1, 0]):.3f}s", file=sys.stderr)
    open(args.dump_json, "w", encoding="utf-8").write(json.dumps(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb")
    ap.add_argument("--folder", required=True, help="path under ReplicatedStorage, dot separated")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--part", required=True, help="name of the MeshPart the bones live under")
    ap.add_argument("--root-pose", default=None, help="optional outer Pose (the model's root part)")
    ap.add_argument("--pos-scale", type=float, default=1.0)
    ap.add_argument("--priority", default="Movement")
    ap.add_argument("--dump-json", help="write roblox-animation upload_animation.py's dump format "
                    "here instead of Luau (then --dump <it> --build --upload; no Studio paste)")
    args = ap.parse_args()

    j, acc = load(args.glb)
    if args.dump_json:
        write_dump(args, j, acc)
        return
    nodes = j["nodes"]
    skin_joints = set(j["skins"][0]["joints"])
    parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get("children", []):
            parent[c] = i
    bone_roots = [i for i in skin_joints if parent.get(i) not in skin_joints]

    L = []
    w = L.append
    w("-- generated by work/anim/glb_clips_to_luau.py from " + args.glb.replace("\\", "/"))
    w("local RS = game:GetService('ReplicatedStorage')")
    w("local folder = RS")
    for part in args.folder.split("."):
        w(f"folder = folder:FindFirstChild('{part}') or (function() local f = Instance.new('Folder') f.Name = '{part}' f.Parent = folder return f end)()")
    w("local function P(name, parent, x, y, z, qx, qy, qz, qw)")
    w("  local p = Instance.new('Pose') p.Name = name")
    w("  p.CFrame = CFrame.new(x, y, z, qx, qy, qz, qw)")
    w("  p.EasingStyle = Enum.PoseEasingStyle.Linear p.Parent = parent return p end")
    w("local report = {}")

    for an in j["animations"]:
        ch = {}
        times = None
        for c in an["channels"]:
            s = an["samplers"][c["sampler"]]
            t, v = acc(s["input"]), acc(s["output"])
            ch[(c["target"]["node"], c["target"]["path"])] = (t, v)
            times = t if times is None or len(t) > len(times) else times
        name = args.prefix + an["name"]
        dur = float(times[-1, 0])
        w(f"do local old = folder:FindFirstChild('{name}') if old then old:Destroy() end end")
        w(f"local ks = Instance.new('KeyframeSequence') ks.Name = '{name}' ks.Loop = true")
        w(f"ks.Priority = Enum.AnimationPriority.{args.priority}")
        for k in range(len(times)):
            at = float(times[k, 0])
            w(f"do local kf = Instance.new('Keyframe') kf.Time = {at:.5f}")
            top = "kf"
            if args.root_pose:
                w(f"local r0 = P('{args.root_pose}', kf, 0,0,0, 0,0,0,1)")
                top = "r0"
            w(f"local pp = P('{args.part}', {top}, 0,0,0, 0,0,0,1)")

            def emit(i, par, depth):
                nd = nodes[i]
                rest = np.array(nd.get("translation", [0, 0, 0]), dtype=np.float64)
                tr = ch.get((i, "translation"))
                ro = ch.get((i, "rotation"))
                d = (sample(*tr, at) - rest) if tr else np.zeros(3)
                q = sample(*ro, at, quat=True) if ro else np.array([0, 0, 0, 1.0])
                d = d * args.pos_scale
                var = f"b{depth}"
                w(f"local {var} = P('{nd['name']}', {par}, {d[0]:.5f},{d[1]:.5f},{d[2]:.5f}, "
                  f"{q[0]:.6f},{q[1]:.6f},{q[2]:.6f},{q[3]:.6f})")
                for c in nd.get("children", []):
                    if c in skin_joints:
                        emit(c, var, depth + 1)

            for r in bone_roots:
                emit(r, "pp", 0)
            w("kf.Parent = ks end")
        w("ks.Parent = folder")
        w(f"table.insert(report, string.format('%s %d keys %.3fs', ks.Name, #ks:GetKeyframes(), {dur:.5f}))")
    w("return table.concat(report, '; ')")
    sys.stdout.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
