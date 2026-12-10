"""build_creature - build a creature from EXPLICIT VOLUMES in a JSON spec: metaball ellipsoids and capsule chains
-> mesh -> voxel remesh -> decimate to a triangle budget, with horns, ears, eyes and hooves as separate low-poly
parts. The approved creature route (forest beast, 2026-12-01). Headless Blender 4.3:

    blender -b --factory-startup --python-exit-code 1 --python build_creature.py -- <spec.json> <out_dir> [tri_budget]

Writes <out_dir>/creature.blend, creature.glb, build.json. Spec units: the build's own units (the forest beast uses
1 = 100 px of its reference: x = (px - 500) / 100, z = (ground_px - py) / 100, head toward -X, y = 0 the midline,
the camera side is -Y); `scale` (default 0.3) turns them into metres at the end. Every key except torso and legs
is optional: see references/creature-route.md for the spec and examples/forest_beast/params.json for a full one.
"""
import bpy, bmesh, math, sys, json, os  # noqa: E401
from mathutils import Vector, Quaternion, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SPEC = os.path.abspath(argv[0])
OUT = os.path.abspath(argv[1])
TRI_BUDGET = int(argv[2]) if len(argv) > 2 else 9000
os.makedirs(OUT, exist_ok=True)
K = 0.574  # metaball surface radius per unit radius (measured, stiffness 2, threshold 0.6)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------------------------------------------------------------- metaball body
mb = bpy.data.metaballs.new("BodyMB")
mb.resolution = 0.07
mb.threshold = 0.6
mbo = bpy.data.objects.new("BodyMB", mb)
scn.collection.objects.link(mbo)


def quat_x_to(d):
    d = Vector(d).normalized()
    return Vector((1, 0, 0)).rotation_difference(d)


def ell(c, s, rot=(0, 0, 0), stiff=2.0):
    """Ellipsoid with surface half-sizes s=(sx,sy,sz) (approx, before blending)."""
    e = mb.elements.new()
    e.type = 'ELLIPSOID'
    e.co = c
    r = max(s)
    e.radius = r / K
    e.size_x, e.size_y, e.size_z = s[0] / r, s[1] / r, s[2] / r
    e.rotation = Matrix.Rotation(math.radians(rot[1]), 4, 'Y').to_quaternion() @ \
        Matrix.Rotation(math.radians(rot[2]), 4, 'Z').to_quaternion() @ \
        Matrix.Rotation(math.radians(rot[0]), 4, 'X').to_quaternion()
    e.stiffness = stiff
    return e


def cap(a, b, r, stiff=2.0):
    a, b = Vector(a), Vector(b)
    e = mb.elements.new()
    e.type = 'CAPSULE'
    e.co = (a + b) / 2
    e.radius = r / K
    e.size_x = (b - a).length / 2
    e.rotation = quat_x_to(b - a)
    e.stiffness = stiff
    return e


def ball(c, r, stiff=2.0):
    e = mb.elements.new()
    e.type = 'BALL'
    e.co = c
    e.radius = r / K
    e.stiffness = stiff
    return e


P = json.load(open(SPEC))

# torso masses (x, y, z); y = 0 is the midline, near side (camera) is -Y
for m in P["torso"]:
    ell(m["c"], m["s"], m.get("rot", (0, 0, 0)), m.get("k", 2.0))

# head
for m in P.get("head", []):
    ell(m["c"], m["s"], m.get("rot", (0, 0, 0)), m.get("k", 2.0))
# snout (tapir trunk): capsule chain
sn = P.get("snout", [])
for i in range(len(sn) - 1):
    cap(sn[i][:3], sn[i + 1][:3], (sn[i][3] + sn[i + 1][3]) / 2)

# legs: chain of capsules per leg [x,z,r] points at y=+-w, "dx" shifts a leg (stride)
W = P["leg_w"]
for leg in P["legs"]:
    y = leg["y"] * W
    dx = leg.get("dx", 0.0)
    pts = leg["pts"]
    q = [Vector((p[0] + dx * (1 - min(p[1], 3.6) / 3.6), y, p[1])) for p in pts]
    for i in range(len(pts) - 1):
        for j in range(3):  # 3 sub-capsules per bone so the radius tapers instead of stepping
            t0, t1 = j / 3, (j + 1) / 3
            r = pts[i][2] + (pts[i + 1][2] - pts[i][2]) * (t0 + t1) / 2
            cap(q[i].lerp(q[i + 1], t0), q[i].lerp(q[i + 1], t1), r)

# tail plume: chain of balls
tl = P.get("tail", [])
for i in range(len(tl) - 1):
    cap((tl[i][0], 0, tl[i][1]), (tl[i + 1][0], 0, tl[i + 1][1]), (tl[i][2] + tl[i + 1][2]) / 2,
        stiff=tl[i][3] if len(tl[i]) > 3 else 2.0)
for t in P.get("tufts", []):
    ell(t["c"], t["s"], t.get("rot", (0, 0, 0)), t.get("k", 2.0))

# fur locks: elongated metaball ellipsoids that grow out of the surface (soft clumps, not thorns)
for t in P.get("locks", []):
    base, d, ln, r = Vector(t[0]), Vector(t[1]).normalized(), t[2], t[3]
    for side in ((-1, 1) if t[0][1] != 0 else (0,)):
        b = base.copy(); dd = d.copy()
        if side:
            b.y = abs(b.y) * side; dd.y = abs(dd.y) * side; dd.normalize()
        e = mb.elements.new()
        e.type = 'ELLIPSOID'
        e.co = b + dd * (ln * 0.4)
        e.radius = (ln / 2) / K
        e.size_x, e.size_y, e.size_z = 1.0, r / (ln / 2), r / (ln / 2)
        e.rotation = Vector((1, 0, 0)).rotation_difference(dd)
        e.stiffness = 2.0

dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(mbo.evaluated_get(dg))
body = bpy.data.objects.new("Body", me)
scn.collection.objects.link(body)
bpy.data.objects.remove(mbo)

# fur clumps: low-poly cones fused into the body by the voxel remesh
spk = []
for t in P.get("spikes", []):
    base, d, ln, r = Vector(t[0]), Vector(t[1]).normalized(), t[2], t[3]
    for side in ((-1, 1) if t[0][1] != 0 else (0,)):
        b = base.copy()
        dd = d.copy()
        if side:
            b.y = abs(b.y) * side
            dd.y = abs(dd.y) * side
            dd.normalize()
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=r, radius2=0.0, depth=ln)
        o = bpy.context.active_object
        o.rotation_euler = Vector((0, 0, 1)).rotation_difference(dd).to_euler()
        o.location = b + dd * (ln / 2)
        spk.append(o)
bpy.ops.object.select_all(action='DESELECT')
for o in spk:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.join()
me = body.data
me.remesh_voxel_size = P.get("voxel", 0.06)
bpy.ops.object.voxel_remesh()


# ---------------------------------------------------------------- helper meshes
def catmull(pts, n):
    pts = [Vector(p) for p in pts]
    P2 = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    segs = len(pts) - 1
    for i in range(n + 1):
        t = i / n * segs
        k = min(int(t), segs - 1)
        u = t - k
        p0, p1, p2, p3 = P2[k], P2[k + 1], P2[k + 2], P2[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u +
                          (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
    return out


def tube(name, pts, r0, r1, n=20, sides=8, flat=1.0, rpow=1.0):
    path = catmull(pts, n)
    bm = bmesh.new()
    rings = []
    prev_x = None
    for i, p in enumerate(path):
        t = i / n
        d = (path[min(i + 1, n)] - path[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if prev_x is None else prev_x
        x = d.cross(Vector((0, 1, 0)))
        if x.length < 1e-4:
            x = d.cross(Vector((1, 0, 0)))
        x.normalize()
        y = d.cross(x).normalized()
        prev_x = x
        r = r0 + (r1 - r0) * (t ** rpow)
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring.append(bm.verts.new(p + x * math.cos(a) * r + y * math.sin(a) * r * flat))
        rings.append(ring)
    for i in range(n):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % sides], rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    o = bpy.data.objects.new(name, m)
    scn.collection.objects.link(o)
    return o


parts = [body]
# horns: same curve per side, varied slightly (not mirror copies)
for side, hv in (((-1, P["horn"]), (1, P["horn"])) if "horn" in P else ()):
    pts = [(p[0] + (0.06 if side > 0 else 0), side * p[1], p[2] + (0.05 if side > 0 else 0)) for p in hv["pts"]]
    parts.append(tube("Horn" + ("L" if side < 0 else "R"), pts, hv["r0"], hv["r1"], n=18, sides=8, rpow=0.8))

# ears: flattened cones
for side in ((-1, 1) if "ear" in P else ()):
    e = P["ear"]
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=e["r"], radius2=0.02, depth=e["len"])
    o = bpy.context.active_object
    o.name = "Ear" + ("L" if side < 0 else "R")
    o.scale = (1.0, e.get("flat", 0.45), 1.0)
    o.rotation_euler = (math.radians(-side * e["splay"]), math.radians(e["tilt"]), 0)
    o.location = (e["c"][0], side * e["c"][1], e["c"][2])
    parts.append(o)

# eyes
for side, dz in (((-1, 0.0), (1, 0.03)) if "eye" in P else ()):
    e = P["eye"]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=e["r"])
    o = bpy.context.active_object
    o.location = (e["c"][0], side * e["c"][1], e["c"][2] + dz)
    parts.append(o)

# hooves: cloven, two slanted halves under each leg
for leg in (P["legs"] if "hoof" in P else []):
    h = P["hoof"]
    x = leg["pts"][-1][0] + leg.get("dx", 0.0) * 0.95
    y = leg["y"] * W
    for half in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=h["r"], radius2=h["r"] * 0.72, depth=h["h"])
        o = bpy.context.active_object
        o.name = "Hoof"
        o.scale = (1.15, 0.55, 1)
        o.location = (x - 0.1, y + half * h["r"] * 0.3, h["h"] / 2)
        o.rotation_euler = (0, math.radians(-8), 0)
        parts.append(o)

# ---------------------------------------------------------------- finish
bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# decimate body to budget (static creature: Decimate allowed; a rigged version would need retopo)
other_tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts if o is not body)
body_tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
target = TRI_BUDGET - other_tris
if body_tris > target:
    d = body.modifiers.new("Dec", 'DECIMATE')
    d.ratio = target / body_tris
    bpy.ops.object.modifier_apply(modifier="Dec")

bpy.ops.object.join()
ob = bpy.context.active_object
ob.name = P.get("name", "Creature")
k = P.get("scale", 0.3)
ob.scale = (k * P.get("xstretch", 1.0), k, k)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.object.shade_flat()

mat = bpy.data.materials.new("PlainGrey")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.7, 0.7, 0.7, 1)
bsdf.inputs["Roughness"].default_value = 0.8
mat.diffuse_color = (0.7, 0.7, 0.7, 1)
ob.data.materials.clear()
ob.data.materials.append(mat)

# triangulate for an exact count
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(ob.data)
bm.free()
tris = len(ob.data.polygons)
print("TRIS", tris)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "creature.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "creature.glb"), export_format='GLB', use_selection=False)
json.dump({"tris": tris}, open(os.path.join(OUT, "build.json"), "w"))
