"""Turn Lune dumps (tools/dump.luau) into reusable library data, with no Studio involved.

Writes, under <out>:
  effects/<pack>/<effect>.json   full effect tree: parts, attachments, emitters, beams, trails, meshes, lights,
                                 each with its recorded timing attributes, plus a derived timeline summary
  recipes/OS_<pack>__<effect>.json   flat recipes in the roblox-vfx library format, emit data RECORDED (not inferred)
  assets.json                    every texture / mesh / sound id with where and how it is used
usage: python -P tools/os_harvest.py out/dump <out>
"""
import collections
import glob
import json
import os
import re
import sys

D, OUT = sys.argv[1], sys.argv[2]
VFX = {"ParticleEmitter", "Beam", "Trail"}
KEEP = VFX | {"PointLight", "SpotLight", "SurfaceLight", "Highlight", "Attachment", "Part", "MeshPart", "SpecialMesh",
              "Decal", "Texture", "SurfaceAppearance", "Sound", "Model", "Folder", "Configuration", "UnionOperation",
              "WedgePart", "Bone", "ImageLabel", "StringValue", "NumberValue", "IntValue", "BoolValue", "Color3Value",
              "Vector3Value", "ObjectValue", "RayValue", "BlockMesh"}
SERVICES = {"Workspace", "ReplicatedStorage", "ServerStorage", "StarterPlayer", "StarterGui", "Lighting",
            "ReplicatedFirst", "ServerScriptService", "StarterPack", "StarterPlayerScripts", "StarterCharacterScripts"}
GENERIC = {"Part", "Model", "Union", "MeshPart", "Folder", "Attachment", "Handle", "VFX", "Vfx", "vfx", "Effects", "FX", "Fx", ""}
RIG = {"Humanoid"}


def aid(s):
    s = str(s or "")
    m = re.search(r"(\d{5,})", s)
    return m.group(1) if m else (s if s.startswith("rbxasset://") else "")


def slug(s):
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", s).strip("_")[:70] or "x"


def clean_attrs(a):
    return {k: v for k, v in (a or {}).items() if not (isinstance(v, str) and v.startswith("<binary"))}


assets = {"textures": {}, "meshes": {}, "sounds": {}}


def note(kind, id_, pack, use, name, extra=None):
    if not id_:
        return
    e = assets[kind].setdefault(id_, {"count": 0, "packs": [], "uses": collections.Counter(), "names": collections.Counter()})
    e["count"] += 1
    if pack not in e["packs"]:
        e["packs"].append(pack)
    e["uses"][use] += 1
    e["names"][name] += 1
    if extra:
        for k, v in extra.items():
            e.setdefault(k, collections.Counter())[str(v)] += 1


def process(pack, recs):
    by = {r["id"]: r for r in recs}
    kids = collections.defaultdict(list)
    for r in recs:
        kids[r["parent"]].append(r)
    nvfx = {}

    def count(r):
        n = 1 if r["class"] in VFX else 0
        for k in kids[r["id"]]:
            n += count(k)
        nvfx[r["id"]] = n
        return n

    atts = collections.defaultdict(list)
    for r in recs:
        if r["class"] in ("Attachment", "Bone"):
            atts[r["name"]].append(r)

    def common(x, y):
        n = 0
        for i, j in zip(x.split("/"), y.split("/")):
            if i != j:
                break
            n += 1
        return n

    def resolve(owner, ref):
        """Attachment0/1 are stored as {Ref: name, RefParent: parent name}: pick the attachment of that name closest in the tree."""
        if not isinstance(ref, dict) or "Ref" not in ref:
            return None
        cands = [c for c in atts.get(ref["Ref"], []) if not ref.get("RefParent") or (by.get(c["parent"]) or {}).get("name") == ref.get("RefParent")] or atts.get(ref["Ref"], [])
        return max(cands, key=lambda c: common(c["path"], owner["path"])) if cands else None

    def local_pos(att):
        """Position relative to the nearest BasePart, summing nested attachment offsets (rotation of parents ignored)."""
        x = y = z = 0.0
        n = att
        while n and n["class"] in ("Attachment", "Bone"):
            c = ((n["props"].get("CFrame") or {}).get("CFrame") or [0, 0, 0])[:3]
            x, y, z = x + c[0], y + c[1], z + c[2]
            n = by.get(n["parent"])
        return [round(x, 4), round(y, 4), round(z, 4)]

    tops = [r for r in recs if r["parent"] == 0 or r["parent"] not in by]
    for t in tops:
        count(t)

    def has_mesh(r):
        if r["class"] in ("MeshPart", "SpecialMesh"):
            return True
        return any(has_mesh(k) for k in kids[r["id"]])

    # asset notes
    for r in recs:
        p = r["props"]
        c = r["class"]
        if c == "ParticleEmitter":
            note("textures", aid(p.get("Texture")), pack, "particle", r["name"], {"flipbook": (p.get("FlipbookLayout") or {}).get("Enum", "").split(".")[-1]})
        elif c in ("Beam", "Trail"):
            note("textures", aid(p.get("Texture")), pack, c.lower(), r["name"])
        elif c in ("Decal", "Texture"):
            note("textures", aid(p.get("Texture")), pack, "decal", r["name"])
        elif c == "MeshPart":
            note("meshes", aid(p.get("MeshId")), pack, "MeshPart", r["name"], {"material": (p.get("Material") or {}).get("Enum", "").split(".")[-1], "size": (p.get("Size") or {}).get("Vector3")})
            note("textures", aid(p.get("TextureID")), pack, "mesh_texture", r["name"])
        elif c == "SpecialMesh":
            note("meshes", aid(p.get("MeshId")), pack, "SpecialMesh", by[r["parent"]]["name"] if r["parent"] in by else r["name"], {"scale": (p.get("Scale") or {}).get("Vector3")})
            note("textures", aid(p.get("TextureId")), pack, "mesh_texture", r["name"])
        elif c == "SurfaceAppearance":
            note("textures", aid(p.get("ColorMap")), pack, "surface_colormap", by[r["parent"]]["name"] if r["parent"] in by else r["name"])
        elif c == "ImageLabel":
            note("textures", aid(p.get("Image")), pack, "screen_image", r["name"])
        elif c == "Sound":
            note("sounds", aid(p.get("SoundId")), pack, "sound", r["name"])

    # effect roots: shallowest non-service container with VFX, split while it is only a generic grouping folder
    roots = []

    def find(r, depth):
        if nvfx.get(r["id"], 0) == 0:
            return
        if r["class"] in VFX:
            roots.append(r)
            return
        ks = [k for k in kids[r["id"]] if nvfx.get(k["id"], 0) > 0]
        is_group = r["name"] in SERVICES or (r["class"] in ("Folder", "Model", "ModuleScript", "LocalScript", "Script", "Configuration") and len(ks) >= 2 and depth < 4
                                             and all(k["class"] in ("Folder", "Model", "Part", "MeshPart") for k in ks)
                                             and not any(k["class"] == "Humanoid" for k in kids[r["id"]]))
        if is_group or (r["class"] in ("ModuleScript", "LocalScript", "Script", "Folder") and len(ks) == 1):
            for k in ks:
                find(k, depth + 1)
        else:
            roots.append(r)

    for t in tops:
        find(t, 0)

    used = collections.Counter()
    n_eff = n_rec = 0
    for root in roots:
        name = root["name"]
        if name in GENERIC:
            par = by.get(root["parent"])
            name = (par["name"] + "_" + name) if par and par["name"] not in SERVICES else name
        base = slug(name)
        used[base] += 1
        if used[base] > 1:
            base = f"{base}_{used[base]}"

        timeline = []
        flat_layers = []

        def tree(r, origin, world):
            c = r["class"]
            if c not in KEEP:
                return None
            p = dict(r["props"])
            node = {"class": c, "name": r["name"]}
            a = clean_attrs(r.get("attrs"))
            if a:
                node["attrs"] = a
            if c in VFX or c in ("PointLight", "SpotLight", "SurfaceLight", "Highlight", "SpecialMesh", "Decal", "Texture", "SurfaceAppearance", "Sound", "ImageLabel"):
                node["props"] = p
            elif c in ("Part", "MeshPart", "UnionOperation", "WedgePart"):
                node["props"] = {k: p[k] for k in ("Size", "CFrame", "Color", "Material", "Transparency", "Shape", "MeshId", "TextureID", "DoubleSided") if k in p}
                world = (p.get("CFrame") or {}).get("CFrame", world)
            elif c in ("Attachment", "Bone"):
                node["props"] = {"CFrame": p.get("CFrame")}
            elif "Value" in p:
                node["value"] = p["Value"]
            if c in ("Beam", "Trail"):
                for key in ("Attachment0", "Attachment1"):
                    att = resolve(r, r["props"].get(key))
                    if att:
                        node["props"][key] = {"Ref": att["name"], "path": att["path"][len(root["path"]):].lstrip("/"), "local_pos": local_pos(att)}
            if c in VFX:
                delay = a.get("EmitDelay", 0) or 0
                ent = {"t": delay, "class": c, "name": r["name"], "path": r["path"][len(root["path"]):].lstrip("/")}
                if c == "ParticleEmitter":
                    life = (p.get("Lifetime") or {}).get("NumberRange", [0, 0])
                    ent.update(count=a.get("EmitCount"), duration=a.get("EmitDuration", 0), life=life[1], enabled=p.get("Enabled"))
                    ent["end"] = round(delay + (a.get("EmitDuration", 0) or 0) + life[1], 3)
                elif c == "Beam":
                    ed = a.get("EffectDuration")
                    dur = ed["NumberRange"][1] if isinstance(ed, dict) else (ed or 0)
                    ent.update(duration=dur)
                    ent["end"] = round(delay + dur, 3)
                else:
                    ent["end"] = round(delay + (p.get("Lifetime") or 0), 3)
                timeline.append(ent)
                par = by.get(r["parent"])
                off = [0, 0, 0]
                if par and par["class"] == "Attachment":
                    off = ((par["props"].get("CFrame") or {}).get("CFrame") or [0, 0, 0])[:3]
                flat_layers.append((r, par, off, a))
            ch = [x for x in (tree(k, origin, world) for k in kids[r["id"]]) if x]
            if ch:
                node["children"] = ch
            return node

        t = tree(root, None, None)
        if not t:
            continue
        timeline.sort(key=lambda e: (e["t"], e["name"]))
        em = [e for e in timeline if e["class"] == "ParticleEmitter"]
        summary = {
            "emitters": len(em), "beams": sum(1 for e in timeline if e["class"] == "Beam"), "trails": sum(1 for e in timeline if e["class"] == "Trail"),
            "has_mesh": has_mesh(root),
            "duration": max([e["end"] for e in timeline] + [0]),
            "delays": sorted({e["t"] for e in timeline}),
            "particles_total": sum((e.get("count") or 0) for e in em),
        }
        eff = {"pack": pack, "name": name, "source_path": root["path"], "summary": summary, "timeline": timeline, "tree": t}
        os.makedirs(os.path.join(OUT, "effects", pack), exist_ok=True)
        json.dump(eff, open(os.path.join(OUT, "effects", pack, base + ".json"), "w", encoding="utf8"), indent=1)
        n_eff += 1

        # flat recipes (library format): split big effects by the first path segment under the root
        groups = collections.defaultdict(list)
        for item in flat_layers:
            rel = item[0]["path"][len(root["path"]):].lstrip("/").split("/")
            key = rel[0] if len(flat_layers) > 40 and len(rel) > 1 else ""
            groups[key].append(item)
        gused = collections.Counter()
        for key, items in groups.items():
            layers, refs, maxlife = [], set(), 0
            for r, par, off, a in items:
                p = {k: v for k, v in r["props"].items() if k != "ShapePartial"}
                tex = p.get("Texture")
                if tex:
                    refs.add(tex)
                c = r["class"]
                if c == "ParticleEmitter":
                    life = (p.get("Lifetime") or {}).get("NumberRange", [0, 0])[1]
                    maxlife = max(maxlife, life + (a.get("EmitDelay", 0) or 0) + (a.get("EmitDuration", 0) or 0))
                    if p.get("Enabled"):
                        emit = {"mode": "continuous"}
                    elif "EmitCount" in a:
                        emit = {"mode": "burst", "count": int(a["EmitCount"] or 1), "delay": a.get("EmitDelay", 0), "window": a.get("EmitDuration", 0), "harvested_rate": p.get("Rate")}
                        p["Rate"] = 0
                    else:
                        emit = {"mode": "burst", "count": max(1, min(250, round((p.get("Rate") or 10) * 0.1))), "inferred": True, "burst_window": 0.1, "harvested_rate": p.get("Rate")}
                        p["Rate"] = 0
                else:
                    emit = {"mode": "continuous"}
                    if "EmitDelay" in a:
                        emit["delay"] = a["EmitDelay"]
                layer = {"name": r["name"], "class": c, "offset": off, "emit": emit, "props": p,
                         "parent_class": par["class"] if par else None, "renders_in_place": bool(par and par["class"] in ("Attachment", "Part", "MeshPart"))}
                if a:
                    layer["attrs"] = a
                if c in ("Beam", "Trail"):
                    eps = []
                    for i, key in enumerate(("Attachment0", "Attachment1")):
                        att = resolve(r, r["props"].get(key))
                        if att:
                            eps.append({"name": att["name"], "offset": local_pos(att)})
                        else:
                            eps.append({"name": key, "offset": [0, 0 if i == 0 else 4, 0], "missing": True})
                    layer["endpoints"] = eps
                layers.append(layer)
            rname = f"OS_{slug(pack)[:22]}__{base}" + (f"__{slug(key)}" if key else "")
            gused[rname] += 1
            if gused[rname] > 1:
                rname += f"_{gused[rname]}"
            rec = {"name": rname, "container_name": name, "source_pack": pack, "source_path": root["path"] + ("/" + key if key else ""),
                   "source": "offline harvest 2026-11-28 (tools/os_harvest.py); emit data recorded by the pack's own attributes",
                   "duration": round(maxlife, 2), "layers": layers,
                   "texture_portable": all(str(x).startswith("rbxasset://") for x in refs), "texture_refs": sorted(refs), "textures": sorted(refs)}
            os.makedirs(os.path.join(OUT, "recipes"), exist_ok=True)
            json.dump(rec, open(os.path.join(OUT, "recipes", rname + ".json"), "w", encoding="utf8"), indent=1)
            n_rec += 1
    return n_eff, n_rec


tot = [0, 0]
index = []
for f in sorted(glob.glob(os.path.join(D, "*.json"))):
    pack = os.path.basename(f)[:-5]
    recs = json.load(open(f, encoding="utf8"))["records"]
    a, b = process(pack, recs)
    tot[0] += a
    tot[1] += b
    print(f"{pack:36s} effects={a:3d} recipes={b:3d}")
for kind in assets:
    for e in assets[kind].values():
        for k, v in list(e.items()):
            if isinstance(v, collections.Counter):
                e[k] = dict(v.most_common(6))
json.dump(assets, open(os.path.join(OUT, "assets.json"), "w", encoding="utf8"), indent=1)
for pk in sorted(os.listdir(os.path.join(OUT, "effects"))):
    for fn in sorted(os.listdir(os.path.join(OUT, "effects", pk))):
        e = json.load(open(os.path.join(OUT, "effects", pk, fn), encoding="utf8"))
        index.append({"pack": pk, "file": fn, "name": e["name"], **e["summary"]})
json.dump(index, open(os.path.join(OUT, "effects_index.json"), "w", encoding="utf8"), indent=1)
print(f"TOTAL effects={tot[0]} recipes={tot[1]} textures={len(assets['textures'])} meshes={len(assets['meshes'])} sounds={len(assets['sounds'])}")
