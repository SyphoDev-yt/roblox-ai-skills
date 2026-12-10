"""Pre-fracture kit props for physical destruction in a cutscene.

    python fracture.py --kit "<folder of your building meshes>" \
        --assets apartment_block:30,office_tower:44 --out fractures

--kit is a folder holding <asset>.glb (or map_ready/<asset>.glb) for each building your set places:
your own meshes, the same ones the map uses. The asset name is also the substring sc.fracture()
matches in the placed prop's name. For each asset: Voronoi-fracture its GLB in Blender (fracture_blender.py), upload the
chunks as ONE Model asset, record {asset: id} in <out>/ids.json. Idempotent per asset+N+seed.
Then run install_fractures.lua in Studio: it loads each Model into
ReplicatedStorage.CutsceneFractures.<asset> and gives every chunk a clone of the placed prop's
SurfaceAppearance, so the chunks wear the real texture. sc.fracture() swaps the prop for its
chunks at the hit and lets Roblox physics bring it down.

Why pre-fracture: GeometryService CSG refuses kit meshes (non-manifold, error -33), and a tweened
building with no physics is exactly what reads as fake.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _blender():
    """BLENDER env var, else blender on PATH, else the newest Blender under Program Files."""
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    import glob
    import shutil
    p = shutil.which("blender")
    if p:
        return p
    found = sorted(glob.glob(r"C:/Program Files/Blender Foundation/Blender */blender.exe"))
    if found:
        return found[-1]
    sys.exit("Blender not found: set the BLENDER environment variable to blender(.exe)")


def _uploader():
    """roblox-3d-model's upload_asset.py: next to this skill first, then ~/.claude/skills."""
    for skills in (os.path.dirname(os.path.dirname(os.path.dirname(HERE))), os.path.expanduser("~/.claude/skills")):
        p = os.path.join(skills, "roblox-3d-model", "scripts", "upload_asset.py")
        if os.path.exists(p):
            return p
    sys.exit("upload_asset.py not found: install the roblox-3d-model skill next to roblox-cutscene")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True, help="folder holding <asset>.glb or map_ready/<asset>.glb")
    ap.add_argument("--assets", required=True, help="asset:N[:seed],...")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default="Cutscene_frac_")
    a = ap.parse_args()
    blender, uploader = _blender(), _uploader()
    os.makedirs(a.out, exist_ok=True)
    idp = os.path.join(a.out, "ids.json")
    ids = json.load(open(idp)) if os.path.exists(idp) else {}
    for spec in a.assets.split(","):
        parts = spec.split(":")
        name, n = parts[0], int(parts[1]) if len(parts) > 1 else 24
        seed = int(parts[2]) if len(parts) > 2 else 7
        key = f"{n}:{seed}"
        if ids.get(name, {}).get("key") == key:
            print(f"[skip] {name} {key} -> {ids[name]['id']}")
            continue
        src = os.path.join(a.kit, "map_ready", name + ".glb")
        if not os.path.exists(src):
            src = os.path.join(a.kit, name + ".glb")
        if not os.path.exists(src):
            sys.exit(f"no {name}.glb in {a.kit} (or its map_ready/)")
        dst = os.path.join(a.out, name + ".glb")
        r = subprocess.run([blender, "-b", "-P", os.path.join(HERE, "fracture_blender.py"), "--", src, dst, str(n),
                            str(seed)], capture_output=True, text=True)
        line = [l for l in r.stdout.splitlines() if l.startswith("FRACTURE")]
        if not line or not os.path.exists(dst):
            sys.exit(f"fracture failed for {name}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
        print(line[0])
        u = subprocess.run([sys.executable, uploader, "--file", dst, "--name", a.prefix + name, "--asset-type", "Model"],
                           capture_output=True, text=True)
        got = re.findall(r"assetId=(\d+)", u.stdout + u.stderr)
        if u.returncode != 0 or not got:
            sys.exit(f"upload failed for {name}:\n{u.stdout[-1500:]}\n{u.stderr[-1500:]}")
        ids[name] = {"id": int(got[-1]), "key": key}
        json.dump(ids, open(idp, "w"), indent=1)
        print(f"[up] {name} -> {got[-1]}")
    print(json.dumps({k: v["id"] for k, v in ids.items()}))


if __name__ == "__main__":
    main()
