"""Cut a user-supplied expression sheet (a grid: one row per character, one column per expression,
each tile a whole face decal flattened onto a flat background colour) into transparent decals.

    python cut_sheet.py sheet.webp faces/expr --rows hero,rival,captain --cols neutral,angry,furious,shock,strain,menace,power
        [--grid x0,y0,pitch_x,pitch_y,tile] [--bg 215] [--size 512] [--white-fill captain]

Writes <out>/<row>_<col>.png. Upload them with upload_images.py and `sc.load_ids(...)`; leave
`sc.face_layers` empty so each expression replaces the face.

--grid is detected when omitted: tiles are the runs of background-coloured columns/rows. Check the
printed grid; a dark tile (sunglasses) can split a row, then pass --grid by hand.

Alpha recovery (the sheet was flattened onto the background):
  - neutral dark pixels (lines, shadow overlays) use colour-to-alpha against the background, so a
    shadow stays a soft black shadow on any skin;
  - light or coloured pixels (eye whites, teeth, glasses, sweat drops, glows) are opaque once they
    clearly differ from the background, with a ramp near it (soft glow edges, no webp speckle);
  - thin near-white fringes along the lines (the art was once flattened onto white) are dropped:
    on a brown head they read as a white outline. Regions thick enough to be eye whites stay.
--white-fill ROW,...: those rows have the face filled white inside the outline; the largest
near-white region is removed so the lines sit on the rig's own skin.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage


def to_alpha(rgb, bg):
    c = rgb.astype(float)
    up = np.clip((c - bg) / (255 - bg), 0, None)
    dn = np.clip((bg - c) / bg, 0, None)
    a0 = np.maximum(up, dn).max(axis=2)
    mx, mn = c.max(axis=2), c.min(axis=2)
    neutral_dark = ((mx - mn) < 18) & (c.mean(axis=2) < bg - 4)
    a = np.where(neutral_dark, a0, np.clip((a0 - 0.1) * 3.3, 0, 1))
    a = np.where(neutral_dark & (a0 < 0.04), 0, a)
    safe = np.maximum(a0, 1e-3)[..., None]
    col = np.where(neutral_dark[..., None], np.clip((c - bg) / safe + bg, 0, 255), c)
    return np.dstack([col, a * 255]).astype(np.uint8)


def drop_white_fill(rgba):
    c = rgba[..., :3].astype(int)
    white = (c.min(axis=2) > 232) & (rgba[..., 3] > 128)
    lab, n = ndimage.label(white)
    if n == 0:
        return rgba
    sizes = ndimage.sum(white, lab, range(1, n + 1))
    big = lab == (int(np.argmax(sizes)) + 1)
    big = ndimage.binary_dilation(big, iterations=1) & (c.min(axis=2) > 205)
    out = rgba.copy()
    out[big, 3] = 0
    return out


def drop_halos(rgba):
    c = rgba[..., :3].astype(int)
    light = (c.min(axis=2) > 222) & ((c.max(axis=2) - c.min(axis=2)) < 30) & (rgba[..., 3] > 128)
    lab, n = ndimage.label(light, structure=np.ones((3, 3)))
    if n == 0:
        return rgba
    edt = ndimage.distance_transform_edt(light)
    thick = ndimage.maximum(edt, lab, range(1, n + 1))
    thin_ids = np.where(np.asarray(thick) < 2.3)[0] + 1
    out = rgba.copy()
    out[np.isin(lab, thin_ids), 3] = 0
    return out


def detect_grid(img, bg, nrows, ncols):
    a = np.asarray(img).astype(int)
    near = (np.abs(a - bg).max(axis=2) < 8)

    def runs(frac, n):
        out, s = [], None
        for i, v in enumerate(frac > 0.25):
            if v and s is None:
                s = i
            if not v and s is not None:
                out.append((s, i - 1)); s = None
        if s is not None:
            out.append((s, len(frac) - 1))
        out = [r for r in out if r[1] - r[0] > 40]
        return sorted(out, key=lambda r: r[1] - r[0], reverse=True)[:n]

    cols = sorted(runs(near.mean(axis=0), ncols))
    rows = sorted(runs(near.mean(axis=1), nrows))
    if len(cols) < 2 or len(rows) < 1:
        raise SystemExit("could not detect the grid; pass --grid x0,y0,pitch_x,pitch_y,tile")
    tile = min(c[1] - c[0] for c in cols) + 1
    px = (cols[-1][0] - cols[0][0]) / max(1, len(cols) - 1)
    py = (rows[-1][0] - rows[0][0]) / max(1, len(rows) - 1) if len(rows) > 1 else px
    return cols[0][0], rows[0][0], px, py, tile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet")
    ap.add_argument("out")
    ap.add_argument("--rows", required=True)
    ap.add_argument("--cols", required=True)
    ap.add_argument("--grid")
    ap.add_argument("--bg", type=float, default=None)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--white-fill", default="")
    a = ap.parse_args()
    rows, cols = a.rows.split(","), a.cols.split(",")
    sheet = Image.open(a.sheet).convert("RGB")
    bg = a.bg
    if bg is None:          # the most common light grey in the sheet
        g = np.asarray(sheet.convert("L"))
        vals, cnt = np.unique(g[g > 150], return_counts=True)
        bg = float(vals[np.argmax(cnt)])
    x0, y0, px, py, tile = ([float(v) for v in a.grid.split(",")] if a.grid
                            else detect_grid(sheet, bg, len(rows), len(cols)))
    print(f"background {bg:.0f}; grid x0={x0:.0f} y0={y0:.0f} pitch={px:.1f},{py:.1f} tile={tile:.0f}")
    os.makedirs(a.out, exist_ok=True)
    fill = set(filter(None, a.white_fill.split(",")))
    inset = max(2, int(tile * 0.012))
    for j, r in enumerate(rows):
        for i, c in enumerate(cols):
            x, y = x0 + px * i, y0 + py * j
            t = sheet.crop((int(x + inset), int(y + inset), int(x + tile - inset), int(y + tile - inset)))
            t = t.resize((a.size, a.size), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=2))
            rgba = to_alpha(np.asarray(t), bg)
            if r in fill:
                rgba = drop_white_fill(rgba)
            rgba = drop_halos(rgba)
            Image.fromarray(rgba, "RGBA").save(os.path.join(a.out, f"{r}_{c}.png"))
    print(f"wrote {len(rows) * len(cols)} faces to {a.out}")


if __name__ == "__main__":
    main()
