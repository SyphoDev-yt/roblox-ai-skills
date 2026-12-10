"""PROMOTED 2026-10-08 from a game build. The four recipes below (Critter, Bush, StandingStone, ArmL/ArmR)
are worked examples; add a recipe per new asset in design(). The machinery is generic.

FALLBACK mesh route (DEBT): code-authored creature/prop meshes from primitives.

Used because Hi3DGen on Kaggle was dead (Kaggle image moved to Python 3.13;
the kernel's pinned rembg==2.0.60 has no wheel; run died in pip install).
This is the skill's T0 rung ("primitive parts assembled in code") made into ONE
closed mesh per asset so it still flows through paint -> publish:

  primitives -> join -> voxel remesh (one watertight surface) -> decimate to the
  manifest tri budget -> Smart UV -> scale longest axis to manifest studs ->
  bbox centre at origin -> <Name>/out/low.glb  +  <Name>/<Name>.paint.json

Front is Blender -Y (glTF +Z), which arrives in Roblox as local -Z.
The paint spec is DERIVED from the same part list, so every colour lands on the
part it belongs to. Colours are the manifest hexes plus a few named neutrals
(eye white, pupil, cream belly), all listed per asset in the spec's _palette.

    blender --background --python primitive_fallback.py -- --manifest m.json --outdir work/set [--only A,B]
"""
import argparse, json, math, sys
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

a = sys.argv[sys.argv.index("--") + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--manifest", required=True)
ap.add_argument("--outdir", required=True)
ap.add_argument("--only", default="")
args = ap.parse_args(a)

WHITE, PUPIL, CREAM, YELLOW = "#FFFFFF", "#1E1A22", "#FFF1D2", "#FFE27A"


# ------------------------------------------------------------------ part helpers
def E(at, r, col=None, rot=(0, 0, 0), kind="sph", paint=True):
    return {"kind": kind, "at": list(at), "r": list(r), "rot": list(rot), "col": col, "paint": paint}


def M(parts):
    """Mirror every part with x != 0 across x."""
    out = []
    for p in parts:
        out.append(p)
        if abs(p["at"][0]) > 1e-6:
            q = json.loads(json.dumps(p))
            q["at"][0] = -q["at"][0]
            q["rot"] = [q["rot"][0], -q["rot"][1], -q["rot"][2]]
            out.append(q)
    return out


def S(at, r, col, facing=None, fmin=0.0):
    """A paint-only stamp (no geometry), in the same units as the parts."""
    d = {"kind": "stamp", "at": list(at), "r": list(r), "col": col, "rot": [0, 0, 0], "paint": True}
    if facing:
        d["facing"], d["fmin"] = facing, fmin
    return d


def eyes(cx, cz, ry_front, x, r=0.2, pupil=0.7, spread_y=0.0):
    r = r * 1.2
    """Two eyes sitting on a front surface at y = ry_front (negative)."""
    parts = []
    for sx in (1, -1):
        parts.append(E((sx * x, ry_front + r * 0.25 + spread_y, cz), (r, r * 0.55, r * 1.1), WHITE))
        parts.append(E((sx * x * 0.98, ry_front - r * 0.12 + spread_y, cz - r * 0.05),
                       (r * pupil, r * 0.4, r * pupil * 1.15), PUPIL))
        parts.append(S((sx * x * 0.98 + 0.06 * r * -sx, ry_front - r * 0.35 + spread_y, cz + r * 0.35),
                       (r * 0.22, r * 0.3, r * 0.22), WHITE))
    return parts


def front_y(rx, ry, rz, x, dz):
    t = 1 - (x / rx) ** 2 - (dz / rz) ** 2
    return -ry * math.sqrt(max(t, 0.05))


# ------------------------------------------------------------------ designs
def design(name, c):
    m, ac = c.get("main"), c.get("accent")
    if name == "Critter":
        fy = front_y(1, 0.95, 0.92, 0.36, 0.15)
        return M([
            E((0, 0, 1.0), (1, 0.95, 0.92), m),
            E((0, -0.3, 0.72), (0.72, 0.7, 0.6), CREAM),
            E((0.42, -0.1, 0.12), (0.28, 0.32, 0.16), m),
            E((0, 0, 1.95), (0.07, 0.07, 0.2), m),
            E((0.42, 0, 2.15), (0.5, 0.2, 0.09), m, rot=(0, -0.45, 0)),
            S((0.6, fy + 0.05, 0.82), (0.17, 0.2, 0.12), ac, facing=[0, -1, 0], fmin=0.2),
        ]) + eyes(0, 1.15, fy, 0.36)
    # ---------------------------------------------------------- props
    if name == "Bush":
        parts = []
        for (x, y, z, r) in ((0, 0, 1.2, 1.15), (0.75, 0.1, 1.0, 0.75), (-0.75, 0.1, 1.0, 0.75),
                             (0, 0.7, 1.1, 0.8), (0, -0.55, 1.0, 0.8), (0.45, -0.3, 1.85, 0.6),
                             (-0.45, 0.3, 1.9, 0.6), (0, 0, 0.35, 0.7)):
            parts.append(E((x, y, z), (r, r, r * 0.9), c["leaves"]))
        for (x, y, z) in ((0.55, -0.95, 0.95), (-0.65, -0.85, 1.25), (0.05, -1.05, 1.6)):
            parts.append(E((x, y, z), (0.26, 0.26, 0.3), c["pods"]))
            parts.append(E((x, y + 0.02, z + 0.3), (0.12, 0.12, 0.07), "#5E3A1E"))
        return parts
    if name == "StandingStone":
        return [
            E((0, 0, 3.1), (1.75, 1.05, 3.1), c["stone"]),
            E((0, 0, 0.5), (2.0, 1.25, 0.65), c["stone"]),
            S((0, -1.0, 3.6), (1.05, 0.6, 1.05), c["carving"], facing=[0, -1, 0], fmin=0.35),
            S((0, -1.0, 3.6), (0.8, 0.6, 0.8), c["stone"], facing=[0, -1, 0], fmin=0.35),
            S((0.28, -1.0, 3.75), (0.32, 0.6, 0.32), c["carving"], facing=[0, -1, 0], fmin=0.35),
            S((-0.28, -1.0, 3.45), (0.32, 0.6, 0.32), c["carving"], facing=[0, -1, 0], fmin=0.35),
            S((0, -1.0, 3.6), (0.12, 0.6, 0.12), c["carving"], facing=[0, -1, 0], fmin=0.35),
        ]
    if name in ("ArmL", "ArmR"):
        # 2026-10-16: long hanging monster arm, soaked sleeve + grey bony hand, mirrored pair.
        # Blender +X arrives as Roblox -X IF the "-Y front -> Roblox -Z" rule holds for GLB
        # (a rotation), so the LEFT arm's inner side (toward the torso) is Blender -X. Thumb forward (-Y).
        # Every finger segment OVERLAPS the next: v1 had gaps and the voxel remesh left floating tips.
        xin = -1.0 if name.endswith("L") else 1.0
        sl, hd = c["sleeve"], c["hand"]
        parts = [
            E((0, 0, 2.92), (0.48, 0.48, 0.3), sl),
            E((0, 0, 2.25), (0.44, 0.44, 0.85), sl),
            E((0, 0.02, 1.4), (0.38, 0.4, 0.85), sl),
            E((0, 0.02, 0.82), (0.33, 0.35, 0.12), sl),
            E((0, 0.02, 0.62), (0.13, 0.17, 0.08), hd),
            E((xin * 0.01, 0, 0.45), (0.1, 0.22, 0.2), hd),
            E((xin * 0.06, -0.2, 0.42), (0.05, 0.05, 0.14), hd, rot=(-0.5, 0, 0)),
            E((xin * 0.09, -0.26, 0.27), (0.042, 0.042, 0.08), hd, rot=(-0.2, 0, 0)),
        ]
        for y in (-0.14, -0.047, 0.047, 0.14):
            k = 1.0 if abs(y) < 0.1 else 0.85
            parts.append(E((0, y, 0.2), (0.048, 0.048, 0.14 * k), hd))
            parts.append(E((xin * 0.04, y, 0.02 * k), (0.043, 0.043, 0.12 * k), hd, rot=(0, xin * 0.45, 0)))
            parts.append(E((xin * 0.095, y, -0.12 * k), (0.037, 0.037, 0.07 * k), hd, rot=(0, xin * 0.9, 0)))
        return parts
    raise SystemExit("no design for " + name)


# ------------------------------------------------------------------ build
def add_part(p):
    if p["kind"] == "sph":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1)
    elif p["kind"] == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=1, radius2=0.02, depth=2)
    o = bpy.context.active_object
    o.scale = p["r"]
    o.rotation_euler = Euler(p["rot"], "XYZ")
    o.location = p["at"]
    return o


def ext_radii(p):
    R = np.array(Euler(p["rot"], "XYZ").to_matrix())
    r = np.array(p["r"], float)
    return np.sqrt(((R * r[None, :]) ** 2).sum(axis=1))


def build(asset, outdir):
    name = asset["name"]
    parts = design(name, asset["colours"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = [add_part(p) for p in parts if p["kind"] != "stamp"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.active_object
    dims = max(ob.dimensions)
    rm = ob.modifiers.new("R", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = dims * float(asset.get("voxel", 0.012))
    rm.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="R")
    # keep the largest connected piece only if specks appear
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data); bm.free()
    target = int(asset.get("tris", 4000))
    cur = len(ob.data.polygons)
    if cur > target:
        dm = ob.modifiers.new("D", "DECIMATE")
        dm.decimate_type = "COLLAPSE"
        dm.ratio = target / cur * 0.985
        bpy.ops.object.modifier_apply(modifier="D")
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data); bm.free()
    for poly in ob.data.polygons:
        poly.use_smooth = True
    # scale longest axis to briefed studs, bbox centre to origin
    co = np.array([v.co[:] for v in ob.data.vertices])
    lo, hi = co.min(0), co.max(0)
    f = float(asset["studs"]) / float((hi - lo).max())
    ctr = (lo + hi) / 2
    ob.data.transform(Matrix.Scale(f, 4) @ Matrix.Translation(Vector((-ctr).tolist())))
    ob.data.update()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.name = name
    out = outdir / name / "out"
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out / "low.glb"), export_format="GLB",
                              use_selection=False, export_apply=True, export_materials="NONE")

    # paint spec from the same parts, normalised into the FINAL bbox
    co = np.array([v.co[:] for v in ob.data.vertices])
    lo2, hi2 = co.min(0), co.max(0)
    span = hi2 - lo2

    def norm_pt(pt):
        return (((np.array(pt) - ctr) * f) - lo2) / span

    stamps, pal = [], {}
    base_col = parts[0]["col"]
    for i, p in enumerate(parts):
        if not p["col"] or not p["paint"] or i == 0:
            continue
        rr = ext_radii(p) * (1.0 if p["kind"] == "stamp" else 1.22) * f / span
        st = {"name": "p%d" % i, "type": "blob", "at": [round(float(v), 4) for v in norm_pt(p["at"])],
              "r": [round(float(v), 4) for v in rr], "color": p["col"], "soft": (0.06 if p["kind"] != "stamp" else 0.12)}
        if p.get("facing"):
            st["facing"], st["facing_min"] = p["facing"], p["fmin"]
        stamps.append(st)
    for p in parts:
        if p["col"]:
            pal[p["col"]] = pal.get(p["col"], 0) + 1
    spec = {"_generated": "build_fallback.py: stamps derived from the primitive parts (FALLBACK route)",
            "_asset": name, "_front": "Blender -Y", "_palette_used": sorted(pal),
            "_spec_hexes": asset["colours"], "base": base_col, "stamps": stamps}
    (outdir / name / (name + ".paint.json")).write_text(json.dumps(spec, indent=1), encoding="utf-8")
    print("BUILT", name, len(ob.data.polygons), "tris", [round(float(v), 3) for v in span])


m = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
only = {s.strip() for s in args.only.split(",") if s.strip()}
for asset in m["assets"]:
    if only and asset["name"] not in only:
        continue
    build(asset, Path(args.outdir))
