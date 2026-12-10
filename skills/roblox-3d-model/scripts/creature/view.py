"""view - render a creature build the way the reference sees it: orthographic, orbited `az` degrees from the
pure side view toward the front, `el` degrees down, fitted so the model fills the reference subject's box.
White world, Standard view transform, opaque RGB film (Workbench writes alpha 254 unless color_mode is RGB),
no shadows. mode shade = flat grey studio light (to look at); mode sil = black silhouette (to measure).

    blender -b --factory-startup --python view.py -- <creature.blend> <out.png> <az> <el> [shade|sil] [box|centre] [size]

box comes from measure.py ref (written to ref.json as "box": x0,y0,x1,y1 at 1024); pass it as "x0,y0,x1,y1".
Paths are made absolute: a relative render.filepath resolves against the drive root (C:/) in a headless run.
"""
import bpy, sys, math  # noqa: E401
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
import os  # noqa: E402
BLEND, OUT, AZ, EL = os.path.abspath(a[0]), os.path.abspath(a[1]), float(a[2]), float(a[3])
MODE = a[4] if len(a) > 4 else "shade"
FITARG = a[5] if len(a) > 5 else "centre"
SIZE = int(a[6]) if len(a) > 6 else 1024
FIT = "centre" if FITARG == "centre" else "ref"
REF_BOX = tuple(int(v) for v in FITARG.split(",")) if FIT == "ref" else None

bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene
ob = [o for o in scn.objects if o.type == 'MESH'][0]
for o in list(scn.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o)

scn.render.engine = 'BLENDER_WORKBENCH'
scn.render.resolution_x = scn.render.resolution_y = SIZE
scn.render.resolution_percentage = 100
scn.render.film_transparent = False
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGB'
scn.view_settings.view_transform = 'Standard'
scn.view_settings.look = 'None'
scn.display_settings.display_device = 'sRGB'
if scn.world is None:
    scn.world = bpy.data.worlds.new("World")
scn.world.color = (1, 1, 1)
sh = scn.display.shading
sh.background_type = 'WORLD'
sh.show_shadows = False
sh.show_cavity = False
sh.show_object_outline = False
sh.show_specular_highlight = False
if MODE == "sil":
    sh.light = 'FLAT'
    sh.color_type = 'SINGLE'
    sh.single_color = (0, 0, 0)
else:
    sh.light = 'STUDIO'
    sh.studio_light = 'Default' if 'Default' in [s.name for s in bpy.context.preferences.studio_lights] else sh.studio_light
    sh.color_type = 'SINGLE'
    sh.single_color = (0.62, 0.62, 0.62)
scn.render.dither_intensity = 0
scn.display.render_aa = '16'

# camera: side view looks along +Y (creature faces -X = image left); orbit toward the front by AZ
az, el = math.radians(AZ), math.radians(EL)
D = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el))).normalized()  # view dir
cam_d = bpy.data.cameras.new("Cam")
cam_d.type = 'ORTHO'
cam = bpy.data.objects.new("Cam", cam_d)
scn.collection.objects.link(cam)
scn.camera = cam
cam.rotation_euler = D.to_track_quat('-Z', 'Y').to_euler()
bpy.context.view_layer.update()
R = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
U = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
V = np.array([(ob.matrix_world @ v.co)[:] for v in ob.data.vertices])
pr, pu = V @ np.array(R[:]), V @ np.array(U[:])
W, H = pr.max() - pr.min(), pu.max() - pu.min()
cr, cu = (pr.max() + pr.min()) / 2, (pu.max() + pu.min()) / 2
if FIT == "ref":
    bw, bh = REF_BOX[2] - REF_BOX[0], REF_BOX[3] - REF_BOX[1]
    tcx, tcy = (REF_BOX[0] + REF_BOX[2]) / 2, (REF_BOX[1] + REF_BOX[3]) / 2
else:
    bw = bh = SIZE * 0.86
    tcx = tcy = SIZE / 2
s = max(W / bw * SIZE / 1024, H / bh * SIZE / 1024) / SIZE * 1024 / 1024
s = max(W / (bw * SIZE / 1024), H / (bh * SIZE / 1024))  # world units per pixel
cam_d.ortho_scale = s * SIZE
dx = (tcx * SIZE / 1024 - SIZE / 2) * s
dy = -(tcy * SIZE / 1024 - SIZE / 2) * s
centre = Vector(V.mean(0))
cam.location = R * (cr - dx) + U * (cu - dy) - D * 50 + D * (Vector(D) .dot(centre))
cam_d.clip_end = 200
scn.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT, "W/H", W / H)
