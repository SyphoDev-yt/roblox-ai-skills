"""Render a multi-part rig (a .blend or a folder of part GLBs) in game-like night fog, by eye.

    blender --background --python render_rig.py -- --blend src.blend | --glb-dir out/ \
        --views views.json --outdir renders/ [--hide HeadOpen] [--pose pose.json]

WHY (2026-10-17, a horror creature): a creature delivered as rigid R6 parts has to be judged
three ways nothing numeric covers - its silhouette in the game's fog at the distances players meet
it, a full-screen face close-up, and a posed frame proving no joint opens a hole when the parts
rotate about their pivots. One renderer, so the judging light never drifts between passes.

views.json: [{"name": "fog30", "target": [x,y,z], "dist": 30, "az": -35, "el": 4, "lens": 50,
              "fog": true, "w": 1280, "h": 720, "hide": ["PartName"], "show_only": [...]}]
  az is degrees from the FRONT (-Y), positive toward +X; el is degrees above the target.
pose.json: {"PartName": {"pivot": [x,y,z], "axis": [1,0,0], "deg": -90}}  (Blender frame)

Fog is the compositor mist pass (linear, start..end studs), mixed toward --fog-colour.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--blend")
ap.add_argument("--glb-dir")
ap.add_argument("--views", required=True)
ap.add_argument("--outdir", required=True)
ap.add_argument("--pose")
ap.add_argument("--hide", default="")
ap.add_argument("--fog-colour", default="#6E787E")
ap.add_argument("--fog-start", type=float, default=4.0)
ap.add_argument("--fog-end", type=float, default=58.0)
ap.add_argument("--engine", default="BLENDER_EEVEE_NEXT")
ap.add_argument("--samples", type=int, default=32)
a = ap.parse_args(A)


def hexlin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c]


if a.blend:
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    parts = [o for o in bpy.data.objects if o.type == "MESH"]
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = []
    for f in sorted(glob.glob(os.path.join(a.glb_dir, "*.glb"))):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f)
        new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for o in new:
            o.name = os.path.splitext(os.path.basename(f))[0]
        parts += new
sc = bpy.context.scene
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o)
hidden_global = {h for h in a.hide.split(",") if h}

if a.pose:
    pose = json.load(open(a.pose))
    for o in parts:
        p = pose.get(o.name)
        if p:
            piv = Vector(p["pivot"])
            R = Matrix.Rotation(math.radians(p["deg"]), 4, Vector(p["axis"]))
            o.matrix_world = Matrix.Translation(piv) @ R @ Matrix.Translation(-piv) @ o.matrix_world

# ground
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
ground = bpy.context.active_object
ground.name = "_ground"
gm = bpy.data.materials.new("_ground")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = hexlin("#1B1D1A") + [1]
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
ground.data.materials.append(gm)

# night light: dim blue-grey sky, a cold low key, a faint rim from behind
w = bpy.data.worlds.new("_night")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = hexlin("#3A444C") + [1]
bg.inputs["Strength"].default_value = 0.55
for name, rot, col, en in (("key", (math.radians(62), 0, math.radians(-38)), "#A9BBCB", 1.6),
                           ("rim", (math.radians(70), 0, math.radians(160)), "#7F93A6", 1.1)):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = en
    ld.color = hexlin(col)
    ld.angle = math.radians(8)
    lo = bpy.data.objects.new(name, ld)
    lo.rotation_euler = rot
    sc.collection.objects.link(lo)

sc.render.engine = a.engine
try:
    sc.eevee.taa_render_samples = a.samples
except Exception:
    pass
if a.engine == "CYCLES":
    sc.cycles.samples = a.samples
    sc.cycles.device = "CPU"
sc.view_settings.view_transform = "AgX" if "AgX" in [i.name for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
sc.view_settings.look = "None"
sc.view_layers[0].use_pass_mist = True
w.mist_settings.start = a.fog_start
w.mist_settings.depth = a.fog_end - a.fog_start
w.mist_settings.falloff = "LINEAR"

# compositor: image mixed toward the fog colour by mist
sc.use_nodes = True
nt = sc.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
rl = nt.nodes.new("CompositorNodeRLayers")
mix = nt.nodes.new("CompositorNodeMixRGB")
fogc = hexlin(a.fog_colour)
mix.inputs[2].default_value = fogc + [1]
comp = nt.nodes.new("CompositorNodeComposite")
sw = nt.nodes.new("CompositorNodeSwitch")
nt.links.new(rl.outputs["Mist"], mix.inputs[0])
nt.links.new(rl.outputs["Image"], mix.inputs[1])
nt.links.new(mix.outputs[0], sw.inputs[1])
nt.links.new(rl.outputs["Image"], sw.inputs[0])
nt.links.new(sw.outputs[0], comp.inputs["Image"])

cam_d = bpy.data.cameras.new("_cam")
cam = bpy.data.objects.new("_cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
os.makedirs(a.outdir, exist_ok=True)
for v in json.load(open(a.views)):
    hide = hidden_global | set(v.get("hide", []))
    only = set(v.get("show_only", []))
    for o in parts:
        o.hide_render = (o.name in hide) or (bool(only) and o.name not in only)
    ground.hide_render = not v.get("ground", True)
    sw.check = bool(v.get("fog", False))
    if v.get("fog") is False and not v.get("ground", True):
        pass
    t = Vector(v["target"])
    az, el = math.radians(v.get("az", 0)), math.radians(v.get("el", 0))
    d = v["dist"]
    pos = t + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
    cam.location = pos
    cam.rotation_euler = (t - pos).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = v.get("lens", 50)
    cam_d.clip_start = 0.05
    cam_d.clip_end = 1000
    if v.get("ortho"):
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = v["ortho"]
    else:
        cam_d.type = "PERSP"
    sc.render.resolution_x = v.get("w", 1280)
    sc.render.resolution_y = v.get("h", 720)
    bg.inputs["Strength"].default_value = v.get("sky", 0.55)
    sc.render.filepath = os.path.join(a.outdir, v["name"] + ".png")
    bpy.ops.render.render(write_still=True)
    print("[render]", sc.render.filepath)
