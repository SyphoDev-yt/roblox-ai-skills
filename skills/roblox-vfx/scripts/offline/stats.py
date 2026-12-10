"""Measure how the open-source packs configure emitters, beams, trails and meshes.
usage: python -P tools/stats.py out/dump [pack ...]  -> prints, and writes out/stats.json
"""
import collections
import glob
import json
import os
import statistics as st
import sys

D = sys.argv[1]
only = set(sys.argv[2:])


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    i = min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))
    return round(xs[i], 3)


def rng(v):
    return v["NumberRange"] if isinstance(v, dict) and "NumberRange" in v else [v, v]


def seq(v):
    return v["NumberSequence"] if isinstance(v, dict) and "NumberSequence" in v else [[0, v, 0], [1, v, 0]]


def enum(v):
    return v["Enum"].split(".")[-1] if isinstance(v, dict) and "Enum" in v else str(v)


def texid(s):
    s = str(s or "")
    digits = "".join(c for c in s.split("id=")[-1].split("//")[-1] if c.isdigit())
    return digits or s


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "-"


def summarise(recs, label):
    pe = [r for r in recs if r["class"] == "ParticleEmitter"]
    bm = [r for r in recs if r["class"] == "Beam"]
    tr = [r for r in recs if r["class"] == "Trail"]
    mp = [r for r in recs if r["class"] == "MeshPart"]
    sm = [r for r in recs if r["class"] == "SpecialMesh"]
    out = {"label": label, "emitters": len(pe), "beams": len(bm), "trails": len(tr), "meshparts": len(mp), "specialmeshes": len(sm)}
    if pe:
        n = len(pe)
        P = lambda k: [r["props"].get(k) for r in pe if r["props"].get(k) is not None]
        le = P("LightEmission")
        br = P("Brightness")
        li = P("LightInfluence")
        zo = P("ZOffset")
        life = [max(rng(v)) for v in P("Lifetime")]
        speed = [max(abs(x) for x in rng(v)) for v in P("Speed")]
        rate = P("Rate")
        sizes = [max(k[1] for k in seq(v)) for v in P("Size")]
        size_peak_t = []
        size_shapes = collections.Counter()
        for v in P("Size"):
            ks = seq(v)
            pk = max(ks, key=lambda k: k[1])
            size_peak_t.append(pk[0])
            a, b = ks[0][1], ks[-1][1]
            m = pk[1] or 1e-9
            if a < 0.35 * m and b < 0.35 * m:
                size_shapes["rise-fall"] += 1
            elif a < 0.6 * m and b >= 0.6 * m:
                size_shapes["grow"] += 1
            elif a >= 0.6 * m and b < 0.6 * m:
                size_shapes["shrink"] += 1
            else:
                size_shapes["flat"] += 1
        tshapes = collections.Counter()
        for v in P("Transparency"):
            ks = seq(v)
            a, b = ks[0][1], ks[-1][1]
            mn = min(k[1] for k in ks)
            if a > 0.8 and b > 0.8 and mn < 0.8:
                tshapes["in-out"] += 1
            elif a <= 0.8 and b > 0.8:
                tshapes["fade-out"] += 1
            elif mn >= 0.99:
                tshapes["invisible"] += 1
            else:
                tshapes["other"] += 1
        nkeys_size = [len(seq(v)) for v in P("Size")]
        nkeys_tr = [len(seq(v)) for v in P("Transparency")]
        nkeys_col = [len(v["ColorSequence"]) for v in P("Color") if isinstance(v, dict) and "ColorSequence" in v]
        tex = collections.Counter(texid(v) for v in P("Texture"))
        out["pe"] = {
            "LightEmission": {"=0": pct(sum(1 for x in le if x == 0), n), "0..1": pct(sum(1 for x in le if 0 < x < 1), n), "=1": pct(sum(1 for x in le if x >= 1), n), "neg": sum(1 for x in le if x < 0), "median": q(le, .5)},
            "Brightness": {"p10": q(br, .1), "median": q(br, .5), "p90": q(br, .9), "max": q(br, 1), ">1": pct(sum(1 for x in br if x > 1), n)},
            "LightInfluence": {"=0": pct(sum(1 for x in li if x == 0), n), "=1": pct(sum(1 for x in li if x == 1), n)},
            "ZOffset": {"nonzero": pct(sum(1 for x in zo if x != 0), n), "p10": q(zo, .1), "median": q(zo, .5), "p90": q(zo, .9), "min": q(zo, 0), "max": q(zo, 1)},
            "Lifetime_max": {"p10": q(life, .1), "median": q(life, .5), "p90": q(life, .9)},
            "Speed_max": {"=0": pct(sum(1 for x in speed if x == 0), n), "median": q(speed, .5), "p90": q(speed, .9)},
            "Rate": {"median": q(rate, .5), "p90": q(rate, .9)},
            "Size_peak": {"p10": q(sizes, .1), "median": q(sizes, .5), "p90": q(sizes, .9), "max": q(sizes, 1)},
            "Size_peak_time": {"median": q(size_peak_t, .5), "p25": q(size_peak_t, .25), "p75": q(size_peak_t, .75)},
            "Size_shape": dict(size_shapes.most_common()),
            "Transparency_shape": dict(tshapes.most_common()),
            "keys": {"size_median": q(nkeys_size, .5), "size_p90": q(nkeys_size, .9), "transp_median": q(nkeys_tr, .5), "transp_p90": q(nkeys_tr, .9), "color_median": q(nkeys_col, .5), "color_p90": q(nkeys_col, .9)},
            "Flipbook": dict(collections.Counter(enum(v) for v in P("FlipbookLayout")).most_common()),
            "FlipbookMode": dict(collections.Counter(enum(r["props"].get("FlipbookMode")) for r in pe if enum(r["props"].get("FlipbookLayout")) != "None").most_common()),
            "FlipbookFramerate_max": {"median": q([max(rng(r["props"]["FlipbookFramerate"])) for r in pe if enum(r["props"].get("FlipbookLayout")) != "None" and r["props"].get("FlipbookFramerate") is not None], .5)},
            "Orientation": dict(collections.Counter(enum(v) for v in P("Orientation")).most_common()),
            "Shape": dict(collections.Counter(enum(v) for v in P("Shape")).most_common()),
            "ShapeStyle": dict(collections.Counter(enum(v) for v in P("ShapeStyle")).most_common()),
            "EmissionDirection": dict(collections.Counter(enum(v) for v in P("EmissionDirection")).most_common()),
            "Squash_nonzero": pct(sum(1 for v in P("Squash") if any(abs(k[1]) > 1e-6 for k in seq(v))), n),
            "Drag_nonzero": pct(sum(1 for v in P("Drag") if v), n),
            "Drag": {"median_nz": q([v for v in P("Drag") if v], .5), "p90": q([v for v in P("Drag") if v], .9)},
            "Accel_nonzero": pct(sum(1 for v in P("Acceleration") if any(abs(x) > 1e-6 for x in v["Vector3"])), n),
            "LockedToPart": pct(sum(1 for v in P("LockedToPart") if v), n),
            "Enabled": pct(sum(1 for v in P("Enabled") if v), n),
            "RotSpeed_nonzero": pct(sum(1 for v in P("RotSpeed") if any(abs(x) > 1e-6 for x in rng(v))), n),
            "Rotation_random": pct(sum(1 for v in P("Rotation") if rng(v)[0] != rng(v)[1]), n),
            "SpreadAngle_nonzero": pct(sum(1 for v in P("SpreadAngle") if any(abs(x) > 1e-6 for x in v.get("Vector2", [0, 0]))), n),
            "TimeScale_not1": pct(sum(1 for v in P("TimeScale") if abs(v - 1) > 1e-6), n),
            "VelInherit_nonzero": pct(sum(1 for v in P("VelocityInheritance") if v), n),
            "textures_unique": len(tex), "textures_top": tex.most_common(8),
            "attrs": dict(collections.Counter(k for r in pe for k in (r.get("attrs") or {})).most_common(20)),
        }
    if bm:
        n = len(bm)
        P = lambda k: [r["props"].get(k) for r in bm if r["props"].get(k) is not None]
        out["beam"] = {
            "TextureSpeed": {"p10": q(P("TextureSpeed"), .1), "median": q(P("TextureSpeed"), .5), "p90": q(P("TextureSpeed"), .9)},
            "TextureLength": {"median": q(P("TextureLength"), .5)},
            "TextureMode": dict(collections.Counter(enum(v) for v in P("TextureMode")).most_common()),
            "Width0": {"median": q(P("Width0"), .5), "p90": q(P("Width0"), .9)}, "Width1": {"median": q(P("Width1"), .5)},
            "Segments": {"median": q(P("Segments"), .5), "max": q(P("Segments"), 1)},
            "Curve": pct(sum(1 for r in bm if r["props"].get("CurveSize0") or r["props"].get("CurveSize1")), n),
            "FaceCamera": pct(sum(1 for v in P("FaceCamera") if v), n),
            "LightEmission=1": pct(sum(1 for v in P("LightEmission") if v >= 1), n),
            "Brightness": {"median": q(P("Brightness"), .5), "max": q(P("Brightness"), 1)},
            "ZOffset_nonzero": pct(sum(1 for v in P("ZOffset") if v), n),
            "Enabled": pct(sum(1 for v in P("Enabled") if v), n),
            "attrs": dict(collections.Counter(k for r in bm for k in (r.get("attrs") or {})).most_common(20)),
        }
    if tr:
        P = lambda k: [r["props"].get(k) for r in tr if r["props"].get(k) is not None]
        out["trail"] = {"Lifetime": {"median": q(P("Lifetime"), .5)}, "FaceCamera": pct(sum(1 for v in P("FaceCamera") if v), len(tr)),
                        "LightEmission=1": pct(sum(1 for v in P("LightEmission") if v >= 1), len(tr)),
                        "TextureMode": dict(collections.Counter(enum(v) for v in P("TextureMode")).most_common())}
    if mp or sm:
        byid = {r["id"]: r for r in recs}
        kids = collections.defaultdict(list)
        for r in recs:
            kids[r["parent"]].append(r)
        rigparts = {"Head", "Torso", "UpperTorso", "LowerTorso", "HumanoidRootPart", "Handle"}
        vm = [r for r in mp if r["name"] not in rigparts and "Arm" not in r["name"] and "Leg" not in r["name"] and "Hand" not in r["name"] and "Foot" not in r["name"]]
        out["mesh"] = {
            "vfx_meshparts": len(vm),
            "Material": dict(collections.Counter(enum(r["props"].get("Material")) for r in vm).most_common()),
            "Transparency": {"=0": pct(sum(1 for r in vm if (r["props"].get("Transparency") or 0) == 0), len(vm)), "=1": pct(sum(1 for r in vm if (r["props"].get("Transparency") or 0) >= 1), len(vm)), "median": q([r["props"].get("Transparency") or 0 for r in vm], .5)},
            "with_TextureID": pct(sum(1 for r in vm if r["props"].get("TextureID")), len(vm)),
            "with_SurfaceAppearance": pct(sum(1 for r in vm if any(k["class"] == "SurfaceAppearance" for k in kids[r["id"]])), len(vm)),
            "with_Decal": pct(sum(1 for r in vm if any(k["class"] in ("Decal", "Texture") for k in kids[r["id"]])), len(vm)),
            "with_Highlight": sum(1 for r in vm if any(k["class"] == "Highlight" for k in kids[r["id"]])),
            "unique_mesh_ids": len({texid(r["props"].get("MeshId")) for r in vm}),
            "special_unique_mesh_ids": len({texid(r["props"].get("MeshId")) for r in sm if r["props"].get("MeshId")}),
            "attrs": dict(collections.Counter(k for r in vm for k in (r.get("attrs") or {})).most_common(20)),
        }
    return out


allrecs = []
res = {}
for f in sorted(glob.glob(os.path.join(D, "*.json"))):
    name = os.path.basename(f)[:-5]
    if only and name not in only:
        continue
    recs = json.load(open(f, encoding="utf8"))["records"]
    for r in recs:
        r["pack"] = name
    res[name] = summarise(recs, name)
    off = len(allrecs) * 0
    allrecs += [dict(r, id=(name, r["id"]), parent=(name, r["parent"])) for r in recs]
res["__ALL__"] = summarise(allrecs, "ALL")
json.dump(res, open(os.path.join(os.path.dirname(D), "stats.json"), "w"), indent=1)
a = res["__ALL__"]
print(json.dumps({k: v for k, v in a.items()}, indent=1))
print()
for k, v in res.items():
    if k != "__ALL__":
        print(f"{k:38s} pe={v['emitters']:4d} beam={v['beams']:3d} trail={v['trails']:3d} meshpart={v['meshparts']:3d} special={v['specialmeshes']:3d}")
