"""measure - the numbers each creature iteration is steered by.

    python -P measure.py ref <reference.png> <work_dir>            # mask + box -> work_dir/ref_mask.png, ref.json
    python -P measure.py it  <work_dir> <sil.png> <shade.png> [three_quarter.png] [--ref reference.png]
        -> silhouette IoU, ref-only / model-only share, row and column runs (where the outline is off, in px),
           and <work_dir>/compare_<n>.png: reference | render / overlay (red = reference only, blue = model only)
           | three-quarter view.
Steer by these runs in PIXELS ("head 35 px too low"), not adjectives. The background of the reference is found by
a flood fill from the border through near-background colour, so a light patch inside the creature stays creature.
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage


def ref_mask(path):
    im = np.asarray(Image.open(path).convert("RGB").resize((1024, 1024)), np.float32)
    corners = np.concatenate([im[:6, :6].reshape(-1, 3), im[:6, -6:].reshape(-1, 3), im[-6:, :6].reshape(-1, 3),
                              im[-6:, -6:].reshape(-1, 3)])
    near = np.abs(im - np.median(corners, 0)).max(-1) < 28
    lab, _ = ndimage.label(near)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    m = ~np.isin(lab, border[border > 0])
    lab2, n = ndimage.label(m)
    if n > 1:
        sizes = ndimage.sum(m, lab2, range(1, n + 1))
        m = np.isin(lab2, [i + 1 for i, s in enumerate(sizes) if s > 0.01 * sizes.max()])
    return m


def runs(v):
    c = np.nonzero(v)[0]
    if not len(c):
        return []
    out, a, p = [], c[0], c[0]
    for x in c[1:]:
        if x != p + 1:
            out.append((int(a), int(p)))
            a = x
        p = x
    out.append((int(a), int(p)))
    return out


def main():
    mode = sys.argv[1]
    if mode == "ref":
        ref, work = sys.argv[2], sys.argv[3]
        os.makedirs(work, exist_ok=True)
        m = ref_mask(ref)
        frac = m.mean()
        if frac > 0.85 or frac < 0.01:
            raise SystemExit("reference mask covers %.0f%% of the frame: the background is not flat enough" % (frac * 100))
        Image.fromarray((m * 255).astype(np.uint8)).save(os.path.join(work, "ref_mask.png"))
        ys, xs = np.nonzero(m)
        box = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        json.dump({"reference": os.path.abspath(ref), "box": box, "area": int(m.sum())},
                  open(os.path.join(work, "ref.json"), "w"), indent=1)
        print("box %s  -> pass to view.py as %s" % (box, ",".join(map(str, box))))
        return
    work, sil, shade = sys.argv[2], sys.argv[3], sys.argv[4]
    tq = sys.argv[5] if len(sys.argv) > 5 and not sys.argv[5].startswith("--") else None
    meta = json.load(open(os.path.join(work, "ref.json")))
    ref = np.asarray(Image.open(os.path.join(work, "ref_mask.png"))) > 127
    s = np.asarray(Image.open(sil).convert("L").resize((1024, 1024), Image.NEAREST)) < 128
    i, u = (s & ref).sum(), (s | ref).sum()
    print("IoU %.3f   ref-only %.3f   model-only %.3f" % (i / u, (ref & ~s).sum() / ref.sum(), (s & ~ref).sum() / ref.sum()))
    x0, y0, x1, y1 = meta["box"]
    for y in np.linspace(y0 + 20, y1 - 10, 8).astype(int):
        print("row %4d  ref %s\n          mod %s" % (y, runs(ref[y]), runs(s[y])))
    for x in np.linspace(x0 + 20, x1 - 20, 10).astype(int):
        print("col %4d  ref %s  mod %s" % (x, runs(ref[:, x]), runs(s[:, x])))
    R = np.asarray(Image.open(meta["reference"]).convert("RGB").resize((1024, 1024)), np.float32)
    sh = np.asarray(Image.open(shade).convert("RGB").resize((1024, 1024)), np.float32)
    ov = np.full((1024, 1024, 3), 255.0)
    ov[ref & s] = (150, 150, 150)
    ov[ref & ~s] = (230, 60, 60)
    ov[s & ~ref] = (60, 90, 230)
    t = np.asarray(Image.open(tq).convert("RGB").resize((1024, 1024)), np.float32) if tq else np.full_like(R, 255)
    out = np.concatenate([np.concatenate([R, sh], 1), np.concatenate([ov, t], 1)], 0).astype(np.uint8)
    name = os.path.splitext(os.path.basename(sil))[0]
    Image.fromarray(out).resize((1200, 1200)).save(os.path.join(work, "compare_%s.png" % name))
    print("sheet", os.path.join(work, "compare_%s.png" % name))


if __name__ == "__main__":
    main()
