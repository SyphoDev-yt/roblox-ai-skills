"""Bring roblox-vfx Studio kits into a cutscene project, with their uploaded asset ids.

    python kits.py list --from <src>                         # kits a source has, with duration / hits / rig
    python kits.py add  --from <src> --to <project> my_beam my_ground_slam
    python kits.py check --to <project>                       # every project kit's ids present?

<src> is a folder holding kits/<name>.luau (+ .assets.json) and an asset_ids.json in assets/ or kits/
(an earlier project of yours), or a bare folder of kits that
`node <roblox-vfx>/sim/studio_kit.js effects/<e>.json <dir>` wrote (the roblox-vfx skill in this pack).
Copies into <project>/kits/ and merges the ids each kit NEEDS into <project>/kits/asset_ids.json.
An id the source never uploaded is reported MISSING: upload it the roblox-vfx way (textures as
Image, meshes through sim/mesh/obj_to_fbx.py as Model, then read the inner MESH id in Studio), add it
to the project's asset_ids.json, re-run check. Never invent ids.

`add` also makes a kit's world dim (roblox-vfx `{"do": "world", "dim": d}`, exported as an absolute
Lighting.ExposureCompensation tween that screen=false does NOT drop) relative to the scene's exposure
and switchable: `(h.exposureBase or 0) + x`, skipped when `h.dim == false`. The engine sets both per
fxkit() and eases exposure back when the kit ends. Running add again on a patched kit is harmless.
"""
import argparse
import json
import os
import re
import shutil
import sys


def kit_dir(src):
    return os.path.join(src, "kits") if os.path.isdir(os.path.join(src, "kits")) else src


def ids_file(src):
    for p in (os.path.join(src, "assets", "asset_ids.json"), os.path.join(src, "kits", "asset_ids.json"),
              os.path.join(src, "asset_ids.json")):
        if os.path.exists(p):
            return p
    return None


def needs(luau_path):
    src = open(luau_path, encoding="utf-8").read()
    m = re.search(r"M\.NEEDS = \{textures = \{([^}]*)\}, meshes = \{([^}]*)\}\}", src)
    if not m:
        return [], []
    return re.findall(r'"([^"]+)"', m.group(1)), re.findall(r'"([^"]+)"', m.group(2))


DIM_RE = re.compile(r"(task\.delay\([0-9.]+, function\(\) )(TweenService:Create\(Lighting, TweenInfo\.new\([^)]*\), "
                    r"\{ExposureCompensation = )(-?[0-9.]+)\}")


def patch_dims(path):
    """World dims relative to the cutscene's exposure (see the module docstring). Returns how many."""
    src = open(path, encoding="utf-8").read()
    new, n = DIM_RE.subn(r"\1if h.dim == false then return end; \2(h.exposureBase or 0) + \3}", src)
    if n:
        open(path, "w", encoding="utf-8", newline="\n").write(new)
    return n


def info(luau_path):
    src = open(luau_path, encoding="utf-8").read()
    m = re.search(r'local M = \{NAME = "([^"]+)", DURATION = ([0-9.]+)\}', src)
    hits = re.findall(r"task\.delay\(([0-9.]+), function\(\) if h\.onHit", src)
    return {"duration": float(m.group(2)) if m else None, "hits": [float(h) for h in hits], "rig": "M.RIG = " in src}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "add", "check"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--from", dest="src")
    ap.add_argument("--to", dest="project")
    a = ap.parse_args()

    if a.cmd == "list":
        d = kit_dir(a.src)
        for f in sorted(os.listdir(d)):
            if f.endswith(".luau"):
                i = info(os.path.join(d, f))
                print(f"{f[:-5]:40s} {i['duration']}s  hits {i['hits']}  {'caster anim' if i['rig'] else 'effect only'}")
        return

    out = os.path.join(a.project, "kits")
    os.makedirs(out, exist_ok=True)
    dst_ids_path = os.path.join(out, "asset_ids.json")
    dst = json.load(open(dst_ids_path)) if os.path.exists(dst_ids_path) else {"textures": {}, "meshes": {}}
    dst.setdefault("textures", {}); dst.setdefault("meshes", {})

    if a.cmd == "add":
        d = kit_dir(a.src)
        sp = ids_file(a.src)
        src_ids = json.load(open(sp)) if sp else {"textures": {}, "meshes": {}}
        for n in a.names:
            f = os.path.join(d, n + ".luau")
            if not os.path.exists(f):
                sys.exit(f"no kit {f}")
            shutil.copy2(f, out)
            nd = patch_dims(os.path.join(out, n + ".luau"))
            if nd:
                print(f"  {n}: {nd} world dims made relative to the scene's exposure")
            if os.path.exists(os.path.join(d, n + ".assets.json")):
                shutil.copy2(os.path.join(d, n + ".assets.json"), out)
            tx, ms = needs(f)
            for kind, lst in (("textures", tx), ("meshes", ms)):
                for i in lst:
                    v = src_ids.get(kind, {}).get(i)
                    if v and not dst[kind].get(i):
                        dst[kind][i] = v
            print("added", n, info(f))
        json.dump(dst, open(dst_ids_path, "w"), indent=1)

    missing = []
    for f in sorted(os.listdir(out)):
        if f.endswith(".luau"):
            tx, ms = needs(os.path.join(out, f))
            missing += [(f[:-5], "texture", i) for i in tx if not dst["textures"].get(i)]
            missing += [(f[:-5], "mesh", i) for i in ms if not dst["meshes"].get(i)]
    for k, kind, i in missing:
        print(f"MISSING {kind} {i} (kit {k})")
    print("ids OK" if not missing else f"{len(missing)} ids missing: upload them before install_kits.lua")


if __name__ == "__main__":
    main()
