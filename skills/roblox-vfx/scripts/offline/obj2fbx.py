"""blender -b --python obj2fbx.py -- <out dir> <a.obj> <b.obj> ...   (same half turn as sim/mesh/obj_to_fbx.py, measured in Studio 2026-10-27)"""
import math, sys
from pathlib import Path
import bpy
args = sys.argv[sys.argv.index("--") + 1:]
dst = Path(args[0])
for f in args[1:]:
    p = Path(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=str(p), forward_axis="NEGATIVE_Z", up_axis="Y")
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        o.select_set(True)
        o.rotation_euler[2] += math.pi
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    xs = [v.co for v in o.data.vertices]
    lo = [min(c[i] for c in xs) for i in range(3)]; hi = [max(c[i] for c in xs) for i in range(3)]
    bpy.ops.export_scene.fbx(filepath=str(dst / (p.stem + ".fbx")), use_selection=False, object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=True, mesh_smooth_type="FACE", path_mode="STRIP", embed_textures=False)
    print(f"FBX {p.stem}: verts {len(xs)} tris {sum(len(pl.vertices) - 2 for pl in o.data.polygons)} size(xyz roblox) {hi[0]-lo[0]:.3f} {hi[2]-lo[2]:.3f} {hi[1]-lo[1]:.3f}")
