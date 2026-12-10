"""Bake every mesh object in a .blend to its OWN 1024 colour atlas + GLB, and MEASURE it.

    blender --background --python bake_parts_atlas.py -- --blend src.blend --outdir out/ \
        [--names A,B] [--boost paper_photo:3,eye:4] [--ao 0.45] [--size 1024]

Written 2026-10-17 for a hand-modelled R6 horror creature (six parts + an
open-mouth head). The colour is PAINTED by per-face materials (procedural noise ranges around the
spec hexes, and image textures on an explicit "photo" UV for the photograph and the eyes) and baked
as albedo onto a fresh Smart-UV "atlas" layer. No camera projection anywhere.

Defects this is written around:
  - LINEAR -> sRGB. Cycles bakes into a float (linear) buffer. The PNG is encoded to sRGB here and
    saved as Non-Color so no Blender version encodes it twice (the 2026-09-02 half-brightness bug).
  - An image node with NO explicit UV input samples the ACTIVE RENDER UV, which becomes the new
    atlas once it exists - so every such node is pinned to the UV layer it was authored on first.
  - Island scale: a photograph sharing an atlas with a body gets a few hundred pixels. --boost
    scales the islands of named materials before packing so the face keeps its resolution.
  - Parts are exported IN PLACE (common rig frame, no recentring); the report gives each part's
    bbox in Blender and in Roblox axes (Roblox = (-x, z, y) for a Blender -Y front).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--blend", required=True)
ap.add_argument("--outdir", required=True)
ap.add_argument("--names", default="")
ap.add_argument("--boost", default="")
ap.add_argument("--ao", type=float, default=0.45)
ap.add_argument("--ao-distance", type=float, default=0.5)
ap.add_argument("--size", type=int, default=1024)
ap.add_argument("--margin", type=float, default=0.004)
a = ap.parse_args(A)

bpy.ops.wm.open_mainfile(filepath=a.blend)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
if sc.world is None:
    sc.world = bpy.data.worlds.new("w")
sc.world.light_settings.distance = a.ao_distance
sc.tool_settings.use_uv_select_sync = True
boost = {}
for kv in [b for b in a.boost.split(",") if b]:
    k, v = kv.split(":")
    boost[k] = float(v)
os.makedirs(a.outdir, exist_ok=True)

objs = [o for o in bpy.data.objects if o.type == "MESH"]
if a.names:
    want = a.names.split(",")
    objs = [o for o in objs if o.name in want]


def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def pin_image_uvs(mat, uvname):
    if not mat or not mat.use_nodes:
        return
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type == "TEX_IMAGE" and not n.inputs["Vector"].is_linked:
            u = nt.nodes.new("ShaderNodeUVMap")
            u.uv_map = uvname
            nt.links.new(u.outputs["UV"], n.inputs["Vector"])


def select_only(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def bake(ob, kind, samples):
    img = bpy.data.images.new(f"{ob.name}_{kind}", a.size, a.size, alpha=False, float_buffer=True)
    for slot in ob.material_slots:
        nt = slot.material.node_tree
        n = nt.nodes.get("_bake") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "_bake"
        n.image = img
        nt.nodes.active = n
    sc.cycles.samples = samples
    select_only(ob)
    if kind == "COLOR":
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=8, use_clear=True)
    else:
        bpy.ops.object.bake(type="AO", margin=8, use_clear=True)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(a.size, a.size, 4)
    return px


report = {}
for ob in objs:
    me = ob.data
    first_uv = me.uv_layers[0].name if len(me.uv_layers) else None
    for slot in ob.material_slots:
        pin_image_uvs(slot.material, first_uv or "UVMap")
    atlas = me.uv_layers.new(name="atlas")
    me.uv_layers.active = atlas
    for l in me.uv_layers:
        l.active_render = (l.name == "atlas")
    select_only(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=a.margin)
    if boost:
        # Boosted materials keep their AUTHORED UV as ONE island (Smart UV split the paper face into
        # strips whose margins showed as pale lines across the photo at full screen, 2026-10-17),
        # scaled so their texel density is `factor` x the rest of the part.
        bm = bmesh.from_edit_mesh(me)
        uvl = bm.loops.layers.uv["atlas"]
        src = bm.loops.layers.uv.get("photo") or (bm.loops.layers.uv.get(first_uv) if first_uv else None)
        names = [s.material.name if s.material else "" for s in ob.material_slots]

        def areas(faces, layer):
            ua = sum(abs(0.5 * sum((l[layer].uv.x * l.link_loop_next[layer].uv.y
                                     - l.link_loop_next[layer].uv.x * l[layer].uv.y) for l in f.loops))
                     for f in faces)
            return ua, sum(f.calc_area() for f in faces)
        bidx = {i for i, n in enumerate(names) if any(n.startswith(k) for k in boost)}
        rest = [f for f in bm.faces if f.material_index not in bidx]
        ua, wa = areas(rest, uvl)
        dens = ua / max(wa, 1e-9)
        for key, fac in boost.items():
            idx = {i for i, n in enumerate(names) if n.startswith(key)}
            faces = [fc for fc in bm.faces if fc.material_index in idx]
            if not faces or src is None:
                continue
            for fc in faces:
                for l in fc.loops:
                    l[uvl].uv = l[src].uv.copy()
            # each connected group (each eye, the paper) is offset apart so they do not overlap
            ub, wb = areas(faces, uvl)
            sc_ = math.sqrt(dens / max(ub / max(wb, 1e-9), 1e-12)) * fac
            for n_, fc in enumerate(faces):
                for l in fc.loops:
                    l[uvl].uv = l[uvl].uv * sc_
        bmesh.update_edit_mesh(me)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=a.margin)
    bpy.ops.object.mode_set(mode="OBJECT")

    col = bake(ob, "COLOR", 1)
    ao = bake(ob, "AO", 24)
    # Boosted (thin, decal-like) materials get NO AO: on the 2-sided paper face the AO came out in
    # per-triangle patches and read as pale creases across the photograph (2026-10-17).
    mask = np.zeros((a.size, a.size, 1), np.float32)
    if boost:
        saved = []
        for slot in ob.material_slots:
            nt = slot.material.node_tree
            outn = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
            old = outn.inputs["Surface"].links[0].from_socket if outn.inputs["Surface"].is_linked else None
            em = nt.nodes.new("ShaderNodeEmission")
            on = any(slot.material.name.startswith(k_) for k_ in boost)
            em.inputs["Color"].default_value = (1, 1, 1, 1) if on else (0, 0, 0, 1)
            nt.links.new(em.outputs[0], outn.inputs["Surface"])
            saved.append((nt, outn, old, em))
        img = bpy.data.images.new(f"{ob.name}_mask", a.size, a.size, alpha=False, float_buffer=True)
        for slot in ob.material_slots:
            n = slot.material.node_tree.nodes["_bake"]
            n.image = img
            slot.material.node_tree.nodes.active = n
        select_only(ob)
        sc.cycles.samples = 1
        bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
        mask = np.array(img.pixels[:], dtype=np.float32).reshape(a.size, a.size, 4)[..., :1]
        for nt, outn, old, em in saved:
            if old is not None:
                nt.links.new(old, outn.inputs["Surface"])
            nt.nodes.remove(em)
    k = a.ao
    aoe = ao[..., :1] * (1 - mask) + mask
    out = col[..., :3] * (1 - k * (1 - aoe))
    srgb = lin2srgb(out)
    rgba = np.concatenate([srgb, np.ones((a.size, a.size, 1), np.float32)], axis=2)
    png = os.path.join(a.outdir, f"{ob.name}_color.png")
    im = bpy.data.images.new(f"{ob.name}_atlas", a.size, a.size, alpha=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.filepath_raw = png
    im.file_format = "PNG"
    im.save()

    # final single material with the atlas, only the atlas UV, then export in place
    fm = bpy.data.materials.new(f"{ob.name}_mat")
    fm.use_nodes = True
    tex = fm.node_tree.nodes.new("ShaderNodeTexImage")
    tim = bpy.data.images.load(png)
    tex.image = tim
    fm.node_tree.links.new(tex.outputs["Color"], fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    me.materials.clear()
    me.materials.append(fm)
    for p in me.polygons:
        p.material_index = 0
    for l in [l for l in me.uv_layers if l.name != "atlas"]:
        me.uv_layers.remove(l)
    # triangulate so the count we report is the count that ships
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    select_only(ob)
    glb = os.path.join(a.outdir, f"{ob.name}.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_texcoords=True, export_normals=True,
                              export_materials="EXPORT", export_image_format="AUTO")
    co = np.array([v.co[:] for v in me.vertices])
    mn, mx = co.min(0), co.max(0)
    cen = (mn + mx) / 2
    # uv coverage: fraction of atlas pixels written (non-black after margin is a proxy)
    cov = float((col[..., :3].sum(-1) > 0).mean())
    report[ob.name] = {
        "tris": len(me.polygons),
        "bbox_blender_min": mn.round(4).tolist(), "bbox_blender_max": mx.round(4).tolist(),
        "size_roblox": [round(float(mx[0] - mn[0]), 3), round(float(mx[2] - mn[2]), 3), round(float(mx[1] - mn[1]), 3)],
        "centre_roblox": [round(float(-cen[0]), 4), round(float(cen[2]), 4), round(float(cen[1]), 4)],
        "glb": glb, "color": png, "atlas_written_fraction": round(cov, 3),
    }
    print("[bake]", ob.name, report[ob.name]["tris"], report[ob.name]["size_roblox"])
json.dump(report, open(os.path.join(a.outdir, "bake_report.json"), "w"), indent=1)
