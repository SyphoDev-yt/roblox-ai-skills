"""Move a GLB's origin by translating its vertices (glTF/Roblox axes, Y up). No Blender.

    python glb_shift.py --glb in.glb --out out.glb --by 0 -0.8 0
    python glb_shift.py --glb in.glb --out out.glb --origin-at-vertices-below 0.05   # centre on a foot

WHY IT EXISTS (2026-10-16): a model generator that always puts the origin
at the BASE CENTRE of the bbox is common, but integration seams are briefed against other origins (a coffin's
body centre, a bell's post base, a bridge's ground line). Re-importing into Blender to move it
re-splits the mesh into a triangle soup and re-exports normals/UVs you did not mean to touch, so
this edits POSITION accessors in place and fixes their min/max. Node transforms are baked first
check: refuses a GLB whose nodes carry a transform (it would shift in the wrong frame).

NOTE: a Roblox MeshPart is centred on its mesh BBOX regardless of the file origin, so the file
origin matters for DCC tools and for anyone reading the vertices; report seams relative to the
bbox centre too (glb_tool.py measure's centre_offset).
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import glb_tool as G  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--by", nargs=3, type=float, default=None, help="translation x y z (studs)")
    ap.add_argument("--origin-at-vertices-below", type=float, default=None,
                    help="put x/z origin at the centre of the vertices with y < min_y + this (y unchanged)")
    a = ap.parse_args()
    gj, binc = G.load(Path(a.glb))
    for n in gj.get("nodes", []):
        if "mesh" in n and any(k in n for k in ("matrix", "rotation", "scale")):
            raise SystemExit("node carries a rotation/scale/matrix: bake it before shifting")
    pos_ids = sorted({p["attributes"]["POSITION"] for m in gj["meshes"] for p in m["primitives"]})
    allv = np.concatenate([G.accessor(gj, binc, i)[0] for i in pos_ids])
    off = np.zeros(3)
    if a.by:
        off = np.array(a.by, float)
    if a.origin_at_vertices_below is not None:
        sel = allv[allv[:, 1] < allv[:, 1].min() + a.origin_at_vertices_below]
        c = (sel.min(0) + sel.max(0)) / 2
        off[0] -= c[0]
        off[2] -= c[2]
    for i in pos_ids:
        arr, start = G.accessor(gj, binc, i)
        new = (arr.astype(np.float64) + off).astype(np.float32)
        binc[start: start + new.nbytes] = new.tobytes()
        acc = gj["accessors"][i]
        acc["min"] = [float(v) for v in new.min(0)]
        acc["max"] = [float(v) for v in new.max(0)]
    G.save(Path(a.out), gj, binc)
    print({"out": a.out, "shift": [round(float(v), 4) for v in off]})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
