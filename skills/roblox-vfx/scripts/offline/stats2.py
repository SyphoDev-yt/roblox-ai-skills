"""Second-pass measurements: timing attributes, dark backing layers, mesh Start/End tweens, beam stacks, animations."""
import collections
import glob
import json
import os
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "out"


def q(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))], 3) if xs else None


PE, BM, ALL = [], [], {}
for f in sorted(glob.glob(os.path.join(BASE, "dump", "*.json"))):
    pack = os.path.basename(f)[:-5]
    recs = json.load(open(f, encoding="utf8"))["records"]
    ALL[pack] = recs
    for r in recs:
        r["pack"] = pack
        if r["class"] == "ParticleEmitter":
            PE.append(r)
        if r["class"] == "Beam":
            BM.append(r)


def A(r, k, d=None):
    return (r.get("attrs") or {}).get(k, d)


def lum(r):
    c = r["props"].get("Color", {}).get("ColorSequence", [[0, [1, 1, 1]]])
    return sum(sum(k[1]) / 3 for k in c) / len(c)


def rg(v):
    return v["NumberRange"][1] if isinstance(v, dict) else v


d = [A(r, "EmitDelay", 0) for r in PE if A(r, "EmitDelay") is not None]
nz = [x for x in d if x]
print("EmitDelay nonzero", len(nz), "of", len(d), "p50", q(nz, .5), "p90", q(nz, .9), "max", q(nz, 1))
ec = [A(r, "EmitCount") for r in PE if A(r, "EmitCount") is not None]
print("EmitCount p10/50/90/max", q(ec, .1), q(ec, .5), q(ec, .9), q(ec, 1), "share ==1:", round(sum(1 for x in ec if x == 1) / len(ec), 2), "share <=3:", round(sum(1 for x in ec if x <= 3) / len(ec), 2))
ed = [A(r, "EmitDuration", 0) for r in PE if A(r, "EmitDuration") is not None]
print("EmitDuration nonzero share", round(sum(1 for x in ed if x) / len(ed), 2), "p50 of nonzero", q([x for x in ed if x], .5))
ts = [(A(r, "TimeScale_Start"), A(r, "TimeScale_End"), A(r, "TimeScale_Duration")) for r in PE if A(r, "TimeScale_Start") is not None]
ch = [t for t in ts if t[0] != t[1]]
print("TimeScale ramps that change", len(ch), "of", len(ts), collections.Counter((round(a, 2), round(b, 2), round(c, 2)) for a, b, c in ch).most_common(6))
neg = [r for r in PE if (r["props"].get("LightEmission") or 0) < 0]
print("NEG LightEmission", len(neg), collections.Counter(round(r["props"]["LightEmission"], 1) for r in neg).most_common(6))
print(" names", collections.Counter(r["name"] for r in neg).most_common(12))
print(" neg: colour lum p50", q([lum(r) for r in neg], .5), "Brightness p50", q([r["props"]["Brightness"] for r in neg], .5), "ZOffset p50", q([r["props"]["ZOffset"] for r in neg], .5))
for lab, sel in (("LE=0", lambda x: x == 0), ("0<LE<1", lambda x: 0 < x < 1), ("LE>=1", lambda x: x >= 1)):
    s = [r for r in PE if sel(r["props"].get("LightEmission") or 0)]
    print(lab, len(s), "Brightness p50/p90", q([r["props"]["Brightness"] for r in s], .5), q([r["props"]["Brightness"] for r in s], .9), "colour lum p50", q([lum(r) for r in s], .5), "ZOffset p50", q([r["props"]["ZOffset"] for r in s], .5))
dark = [r for r in PE if lum(r) < 0.12]
print("dark-coloured emitters (lum<0.12):", len(dark), "of", len(PE), "share with LE<=0:", round(sum(1 for r in dark if (r["props"].get("LightEmission") or 0) <= 0) / max(1, len(dark)), 2), "ZOffset p50", q([r["props"]["ZOffset"] for r in dark], .5), "Brightness p50", q([r["props"]["Brightness"] for r in dark], .5))
by = collections.defaultdict(list)
for r in PE:
    by[(r["pack"], r["parent"], r["props"].get("Texture"))].append(r)
pairs = [v for v in by.values() if len(v) >= 2 and min(lum(x) for x in v) < 0.15 and max(lum(x) for x in v) > 0.4]
print("same-texture dark+bright sibling pairs:", len(pairs))
if pairs:
    dz = []
    ds = []
    for v in pairs:
        dk = min(v, key=lum)
        br = max(v, key=lum)
        dz.append(br["props"]["ZOffset"] - dk["props"]["ZOffset"])
        sa = max(k[1] for k in dk["props"]["Size"]["NumberSequence"])
        sb = max(k[1] for k in br["props"]["Size"]["NumberSequence"])
        ds.append(sa / max(1e-6, sb))
    print("  bright minus dark ZOffset p50", q(dz, .5), " dark/bright size ratio p50", q(ds, .5), "p90", q(ds, .9))
sq = [r for r in PE if A(r, "Squash_Start") is not None]
print("Squash start/end common", collections.Counter((A(r, "Squash_Start"), A(r, "Squash_End")) for r in sq).most_common(6))
oc = [r for r in PE if "ffcenter" in r["name"].lower() or "off center" in r["name"].lower()]
print("OffCentered emitters", len(oc), "RotSpeed max p50", q([max(abs(x) for x in r["props"]["RotSpeed"]["NumberRange"]) for r in oc], .5), "life p50", q([r["props"]["Lifetime"]["NumberRange"][1] for r in oc], .5), "speed p50", q([r["props"]["Speed"]["NumberRange"][1] for r in oc], .5), "size p50", q([max(k[1] for k in r["props"]["Size"]["NumberSequence"]) for r in oc], .5))

kids = collections.defaultdict(list)
for pack, recs in ALL.items():
    for r in recs:
        kids[(pack, r["parent"])].append(r)
se = 0
ratios, rots, tr, mats, ex = [], [], [], collections.Counter(), []
for pack, recs in ALL.items():
    for r in recs:
        ks = kids[(pack, r["id"])]
        s = [k for k in ks if k["name"] == "Start" and k["class"] in ("MeshPart", "Part")]
        e = [k for k in ks if k["name"] == "End" and k["class"] in ("MeshPart", "Part")]
        if s and e:
            se += 1
            a, b = s[0]["props"], e[0]["props"]
            sa, sb = a["Size"]["Vector3"], b["Size"]["Vector3"]
            ratios.append(max(sb) / max(1e-6, max(sa)))
            ca, cb = a["CFrame"]["CFrame"], b["CFrame"]["CFrame"]
            rots.append(max(abs(((cb[i] - ca[i] + 180) % 360) - 180) for i in (3, 4, 5)))
            mats[a.get("Material", {}).get("Enum", "")[9:]] += 1
            tr.append((a.get("Transparency"), b.get("Transparency")))
            if len(ex) < 2:
                ex.append((pack, r["class"], r["name"], r["path"][-70:], json.dumps(r.get("attrs"))[:300], [(k["class"], k["name"], json.dumps(k.get("attrs"))[:160]) for k in ks][:6]))
print("Start/End mesh pairs", se, "size ratio End/Start p10/50/90", q(ratios, .1), q(ratios, .5), q(ratios, .9), "rotation delta deg p50/p90", q(rots, .5), q(rots, .9), mats.most_common(4))
print(" transparency start->end", collections.Counter(tr).most_common(5))
for e in ex:
    print(" example", e)
bp = collections.Counter((b["pack"], b["parent"]) for b in BM)
print("beams per parent attachment:", collections.Counter(bp.values()).most_common(6))
print("beam ZOffset values", collections.Counter(round(b["props"].get("ZOffset") or 0, 1) for b in BM).most_common(8))
print("beam LightEmission", collections.Counter(round(b["props"].get("LightEmission") or 0, 1) for b in BM).most_common(5), "Brightness p50/p90", q([b["props"].get("Brightness") or 1 for b in BM], .5), q([b["props"].get("Brightness") or 1 for b in BM], .9))
print("beam EffectDuration p50/p90", q([rg(A(b, "EffectDuration")) for b in BM if A(b, "EffectDuration") is not None], .5), q([rg(A(b, "EffectDuration")) for b in BM if A(b, "EffectDuration") is not None], .9))
w = [(A(b, "Width0_Start"), A(b, "Width0_End")) for b in BM if A(b, "Width0_Start") is not None]
print("beam width0 grows", sum(1 for a, b in w if b > a), "shrinks", sum(1 for a, b in w if b < a), "same", sum(1 for a, b in w if a == b))
print("beam Transparency_Scale start/end", collections.Counter((A(b, "Transparency_Scale_Start"), A(b, "Transparency_Scale_End")) for b in BM if A(b, "Transparency_Scale_Start") is not None).most_common(4))
print("beam Speed start/end", collections.Counter((A(b, "Speed_Start"), A(b, "Speed_End")) for b in BM if A(b, "Speed_Start") is not None).most_common(4))
print("ANIMS")
for f in sorted(glob.glob(os.path.join(BASE, "anim", "*.json"))):
    for a in json.load(open(f, encoding="utf8")):
        ks = a["keyframes"]
        if not ks:
            continue
        parts = sorted({p["part"] for k in ks for p in k["poses"]})
        marks = [(k["t"], m["name"]) for k in ks for m in k["markers"]]
        styles = collections.Counter(p.get("style") for k in ks for p in k["poses"])
        print(f" {os.path.basename(f)[:-5][:20]:20s} {a['name'][:20]:20s} len={ks[-1]['t']:6.2f}s keys={len(ks):4d} parts={len(parts):3d} markers={len(marks)} {marks[:4]} styles={dict(styles.most_common(3))} at={a['path'][-50:]}")
