"""Portrait of the FINISHED painted mesh: front three-quarter, transparent, square.

    blender --background --python portrait.py -- --glb low.glb --color color.png \
        --out Name.png [--size 512] [--yaw 35] [--elev 14] [--fill 0.9]

Front is Blender -Y (the asset convention for this set). The camera sits on the
front side, swung --yaw degrees toward +X and raised --elev degrees. The ortho
frame is FITTED to the mesh's projected silhouette, so the subject fills
--fill of the longer image side regardless of its proportions.
Prints PORTRAIT {"alpha_bbox_frac": ...} measured from the written PNG.
"""
import argparse, json, math, sys
from pathlib import Path
import bpy, numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
p = argparse.ArgumentParser()
p.add_argument("--glb", required=True)
p.add_argument("--color", required=True)
p.add_argument("--out", required=True)
p.add_argument("--size", type=int, default=512)
p.add_argument("--yaw", type=float, default=35.0)
p.add_argument("--elev", type=float, default=14.0)
p.add_argument("--fill", type=float, default=0.9)
args = p.parse_args(a)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args.glb)
obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
for poly in obj.data.polygons:
    poly.use_smooth = True
mat = bpy.data.materials.new("P"); mat.use_nodes = True
obj.data.materials.clear(); obj.data.materials.append(mat)
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.6
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(args.color)     # sRGB bytes, read as sRGB
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

co = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
lo, hi = co.min(0), co.max(0)
centre = Vector(((lo + hi) / 2).tolist())
radius = float(np.linalg.norm(hi - lo)) / 2

yaw, el = math.radians(args.yaw), math.radians(args.elev)
d = Vector((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el)))

s = bpy.context.scene
w = bpy.data.worlds.new("W"); s.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.8, 0.85, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
for name, off, en in (("key", (1.0, -1.6, 1.8), 4.0), ("fill", (-1.8, -1.0, 0.5), 1.6),
                      ("rim", (0.3, 1.8, 1.4), 2.2)):
    bpy.ops.object.light_add(type="AREA", location=centre + Vector(off) * radius * 3)
    lt = bpy.context.view_layer.objects.active
    lt.data.energy = en * (radius * 6) ** 2
    lt.data.size = 2.5 * radius
    lt.rotation_euler = (centre - lt.location).normalized().to_track_quat("-Z", "Y").to_euler()

bpy.ops.object.camera_add()
cam = bpy.context.view_layer.objects.active
cam.data.type = "ORTHO"
s.camera = cam
cam.location = centre + d * radius * 6
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
bpy.context.view_layer.update()
# fit: project verts into camera space
inv = cam.matrix_world.inverted()
cs = np.array([(inv @ Vector(c.tolist()))[:2] for c in co])
cmin, cmax = cs.min(0), cs.max(0)
ext = float((cmax - cmin).max())
cam.data.ortho_scale = ext / args.fill
mid = (cmin + cmax) / 2
cam.location = cam.matrix_world @ Vector((mid[0], mid[1], 0))

s.render.engine = "BLENDER_EEVEE_NEXT"
try:
    s.eevee.taa_render_samples = 32
except AttributeError:
    pass
s.render.resolution_x = s.render.resolution_y = args.size
s.render.film_transparent = True
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGBA"
s.view_settings.view_transform = "Standard"
s.render.filepath = args.out
bpy.ops.render.render(write_still=True)

im = bpy.data.images.load(args.out)
px = np.array(im.pixels[:], np.float32).reshape(args.size, args.size, 4)
al = px[:, :, 3] > 0.05
if al.any():
    ys, xs = np.where(al)
    frac = [round((xs.max() - xs.min() + 1) / args.size, 3), round((ys.max() - ys.min() + 1) / args.size, 3)]
else:
    frac = [0, 0]
print("PORTRAIT " + json.dumps({"out": args.out, "opaque_frac": round(float(al.mean()), 3),
                                "alpha_bbox_frac": frac}))
