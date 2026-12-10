"""Voronoi-fracture one kit GLB into N closed chunks (Blender, headless).

    blender -b -P fracture_blender.py -- in.glb out.glb N seed

Each chunk is the source mesh cut by the bisector planes to every other seed, with every cut
capped as it is made (so caps are planar and the chunk stays closed). Cap faces get one UV, the
UV of the nearest source vertex, so the inside of a brick wall reads as brick colour, not a
smear of the atlas. Chunks keep their place (object origin = chunk centre), so the GLB imports
into Roblox as a Model whose MeshParts sit exactly where the unbroken prop was.

Materials are stripped on export (UVs kept): in Roblox every chunk gets a clone of the original
prop's SurfaceAppearance, so no second copy of the atlas is uploaded.
"""
import random
import sys

import bmesh
import bpy
from mathutils import Vector, kdtree

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, DST, N, SEED = argv[0], argv[1], int(argv[2]), int(argv[3])
random.seed(SEED)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]

# one source bmesh in world space
src = bmesh.new()
for o in meshes:
    tmp = bmesh.new()
    tmp.from_mesh(o.data)
    tmp.transform(o.matrix_world)
    me = bpy.data.meshes.new("tmp")
    tmp.to_mesh(me)
    src.from_mesh(me)
    tmp.free()
bmesh.ops.remove_doubles(src, verts=src.verts, dist=1e-4)
uv_src = src.loops.layers.uv.active
src.verts.ensure_lookup_table()

vert_uv = {}
for f in src.faces:
    for l in f.loops:
        vert_uv.setdefault(l.vert.index, l[uv_src].uv.copy())
kd = kdtree.KDTree(len(src.verts))
for v in src.verts:
    kd.insert(v.co, v.index)
kd.balance()

lo = Vector((min(v.co[i] for v in src.verts) for i in range(3)))
hi = Vector((max(v.co[i] for v in src.verts) for i in range(3)))
size = hi - lo


def best_candidate(n, k=12):
    """Blue-noise seeds: each new seed is the candidate furthest from the ones already placed."""
    pts = []
    for _ in range(n):
        best, bd = None, -1
        for _ in range(k):
            c = Vector((lo[i] + random.random() * size[i] for i in range(3)))
            d = min(((c - p).length for p in pts), default=1e9)
            if d > bd:
                best, bd = c, d
        pts.append(best)
    return pts


seeds = best_candidate(N)
chunks = []
for i, si in enumerate(seeds):
    bm = src.copy()
    uv = bm.loops.layers.uv.active
    caps = set()
    order = sorted((s for j, s in enumerate(seeds) if j != i), key=lambda s: (s - si).length)
    for sj in order:
        if not bm.faces:
            break
        mid, nrm = (si + sj) * 0.5, (sj - si).normalized()
        # skip planes that cannot touch what is left
        if all((v.co - mid).dot(nrm) < 0 for v in bm.verts):
            continue
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=mid,
                               plane_no=nrm, clear_outer=True)
        boundary = [e for e in bm.edges if e.is_boundary]
        if boundary:
            res = bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
            for f in res["faces"]:
                caps.add(f)
    caps = {f for f in caps if f.is_valid}
    if len(bm.faces) < 4:
        bm.free()
        continue
    for f in caps:
        c = f.calc_center_median()
        _, idx, _ = kd.find(c)
        u = vert_uv.get(idx, Vector((0.5, 0.5)))
        for l in f.loops:
            l[uv].uv = u
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmin = Vector((min(v.co[k] for v in bm.verts) for k in range(3)))
    bmax = Vector((max(v.co[k] for v in bm.verts) for k in range(3)))
    if min(bmax - bmin) < 0.05:
        bm.free()
        continue
    centre = (bmin + bmax) * 0.5
    for v in bm.verts:
        v.co -= centre
    me = bpy.data.meshes.new(f"chunk_{i:03d}")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(f"chunk_{i:03d}", me)
    ob.location = centre
    bpy.context.scene.collection.objects.link(ob)
    chunks.append(ob)

for o in meshes:
    bpy.data.objects.remove(o, do_unlink=True)
for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o, do_unlink=True)

bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", export_materials="NONE", export_texcoords=True,
                          export_normals=True, use_selection=False)
print(f"FRACTURE {SRC} -> {DST}: {len(chunks)} chunks, bbox {tuple(round(x, 2) for x in size)}")
