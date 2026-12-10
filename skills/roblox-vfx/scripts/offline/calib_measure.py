"""Sample the Brightness x LightEmission grid from a Studio capture. usage: python -P tools/calib_measure.py <img> <x0> <x1> <y0> <y1> <xmid>  (dark half x0..xmid, light half xmid..x1)"""
import json, sys
import numpy as np
from PIL import Image
img = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(float)
x0, x1, y0, y1, xm = map(float, sys.argv[2:7])
BR = [1, 3, 5, 10, 25, 40]; LE = [0, 0.5, 1, -1]; COLS = ["purple", "orange"]
W = len(BR) * 5 + 4; H = len(LE) * 5 * 2 + 4
out = {}
for hi, (a, b) in enumerate(((x0, xm), (xm, x1))):
    half = "dark" if hi == 0 else "light"
    sx = (b - a) / W; sy = (y1 - y0) / H
    bgp = img[int(y0 + 0.6 * sy):int(y0 + 1.4 * sy), int(a + 0.4 * sx):int(a + 1.2 * sx)].reshape(-1, 3)
    out[half] = {"bg": [round(v) for v in np.median(bgp, 0)]}
    for ci, c in enumerate(COLS):
        for li, le in enumerate(LE):
            row = ci * len(LE) + li + 1
            vals = []
            for bi, br in enumerate(BR, 1):
                cx = (a + b) / 2 + (bi - (len(BR) + 1) / 2) * 5 * sx
                cy = (y0 + y1) / 2 - ((len(LE) * 2 + 1) / 2 - row) * 5 * sy
                r = int(1.1 * sx)
                patch = img[int(cy - r):int(cy + r), int(cx - r):int(cx + r)].reshape(-1, 3)
                # the particle core: the 15% of pixels furthest from the backdrop colour
                d = np.abs(patch - np.array(out[half]["bg"])).sum(1)
                core = patch[d >= np.quantile(d, 0.85)]
                vals.append([round(v) for v in core.mean(0)])
            out[half][f"{c}_le{le}"] = vals
json.dump(out, open(sys.argv[1].rsplit(".", 1)[0] + ".json", "w"), indent=1)
for half in out:
    print(half, "bg", out[half]["bg"])
    for k, v in out[half].items():
        if k != "bg":
            print(f"  {k:16s}", "  ".join(f"{a:3d},{b:3d},{c:3d}" for a, b, c in v))
