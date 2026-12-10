"""9-slice frame sources: draw them, check them, and prove the renderer slices them right.

    python nineslice.py gen --style panel     --radius 12 --border 3 --out icons/frame_panel.png
    python nineslice.py gen --style edgelight --radius 16 --border 3 --light 2 --out icons/frame_edgelight.png
    python nineslice.py gen --style glass     --radius 20 --border 2 --out icons/frame_glass.png
    python nineslice.py check icons/frame_glass.png --center 24 24 26 26 [--element 300 180 --scale 1]
    python nineslice.py selftest

WHAT A 9-SLICE SOURCE IS. One small image that ImageLabel.ScaleType = Slice cuts
into nine cells along SliceCenter (a Rect in SOURCE PIXELS: the centre region's
min and max corners). Corners are drawn unscaled (x SliceScale), the top and
bottom edges stretch horizontally only, the left and right edges vertically only,
and the centre both ways. So one 52px image is every panel size in the game.

WHY GENERATE THEM. Two traps a creator hit with image-model frames:

  1. A DARK STRIP DOWN ONE SIDE. The slice line was drawn inside the rounded
     corner or the border, so an edge or centre cell held a column of border or
     curve pixels. Stretching does not blur that column, it WIDENS it into a
     streak the length of the panel. The rule: nothing inside an edge or centre
     cell may vary along the axis it stretches on. `check` measures exactly that.
  2. FRAMES SIZED TO THE PICTURE. A generated frame arrives at 1024x1024 and
     the panel gets sized to fit the art. Slicing inverts it: the art is tiny and
     the LAYOUT decides the size. And an element smaller than its two corners
     cannot be drawn at all (Roblox crops, it never squashes).

These sources are WHITE so `ImageColor3` (the node's "colour") tints them, and
their transparent pixels are WHITE at alpha 0, not black, so a bilinear sampler
never pulls a dark fringe in at the edge. Each prints the "slice" block to paste.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SS = 4          # supersample: integer geometry at 4x, BOX-downsampled, so straight edges stay exact
AA = 2          # px of antialiasing margin kept inside each corner cell
STRIP_TOL = 8   # max allowed change (0-255, premultiplied RGBA) along a cell's stretch axis
CLEAR = (255, 255, 255, 0)


# ----------------------------------------------------------------------------- draw

def corner_size(radius: int, border: int, light: int = 0) -> int:
    """Corner cell size: the curve (radius) plus the border and any inner line
    plus antialiasing. Every curve ends within `radius` of the edge, so this is
    generous on purpose - a few spare source px cost nothing, a curve pixel in an
    edge cell is the dark strip."""
    return int(radius) + int(border) + int(light) + AA


def _rr(draw, inset, size, radius, fill):
    w, h = size
    x0, y0 = inset * SS, inset * SS
    x1, y1 = w * SS - 1 - inset * SS, h * SS - 1 - inset * SS
    if x1 <= x0 or y1 <= y0:
        return
    draw.rounded_rectangle([x0, y0, x1, y1], radius=max(0, radius) * SS, fill=fill)


def draw_frame(style: str, radius: int = 12, border: int = 3, light: int = 2,
               size=None, fill_alpha: float = 0.35, rim_alpha: float = 0.9,
               border_lum: int = 150, fill_lum: int = 228):
    """-> (RGBA image, (x0, y0, x1, y1) SliceCenter). White = tintable."""
    li = light if style == "edgelight" else 0
    c = corner_size(radius, border, li)
    if size is None:
        size = (2 * c + 2, 2 * c + 2)
    w, h = size
    if w < 2 * c + 1 or h < 2 * c + 1:
        raise SystemExit(f"size {w}x{h} leaves no centre: corners need {c}px each, so at least {2 * c + 1}px")
    big = Image.new("RGBA", (w * SS, h * SS), CLEAR)
    d = ImageDraw.Draw(big)
    # ImageDraw SETS pixels (no blending), so each later shape replaces the one
    # under it exactly: outer ring colour, then the next ring inside it, and so on.
    if style == "panel":
        _rr(d, 0, size, radius, (border_lum,) * 3 + (255,) if border else (255, 255, 255, 255))
        if border:
            _rr(d, border, size, radius - border, (255, 255, 255, 255))
    elif style == "edgelight":
        _rr(d, 0, size, radius, (border_lum,) * 3 + (255,))
        _rr(d, border, size, radius - border, (255, 255, 255, 255))           # the edge light
        _rr(d, border + light, size, radius - border - light, (fill_lum,) * 3 + (255,))
    elif style == "glass":
        _rr(d, 0, size, radius, (255, 255, 255, int(round(255 * rim_alpha))))  # hairline rim
        _rr(d, border, size, radius - border, (255, 255, 255, int(round(255 * fill_alpha))))
    else:
        raise SystemExit(f"unknown style {style!r}: panel | edgelight | glass")
    img = big.resize((w, h), Image.BOX)
    # BOX averages in premultiplied space; put fully clear pixels back to WHITE so
    # nothing samples a dark fringe at the silhouette.
    a = np.array(img)
    a[a[..., 3] == 0] = CLEAR
    return Image.fromarray(a, "RGBA"), (c, c, w - c, h - c)


# ----------------------------------------------------------------------------- check

def _premul(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    out = a.copy()
    out[..., :3] = a[..., :3] * a[..., 3:4] / 255.0
    return out


def strip_problems(img: Image.Image, center, tol: float = STRIP_TOL) -> list[str]:
    """Every edge/centre cell that changes along the axis it is STRETCHED on by
    more than `tol` (0-255, premultiplied, so invisible pixels don't count).
    Such a cell turns one stray column or row into a streak. Empty list = clean."""
    W, H = img.size
    x0, y0, x1, y1 = (int(round(v)) for v in center)
    if not (0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H):
        return []  # geometry is wrong; geometry_problems reports that
    p = _premul(img)
    cells = [("top edge", (slice(0, y0), slice(x0, x1)), (1,)),
             ("bottom edge", (slice(y1, H), slice(x0, x1)), (1,)),
             ("left edge", (slice(y0, y1), slice(0, x0)), (0,)),
             ("right edge", (slice(y0, y1), slice(x1, W)), (0,)),
             ("centre", (slice(y0, y1), slice(x0, x1)), (0, 1))]
    out = []
    for label, sl, axes in cells:
        cell = p[sl]
        if cell.size == 0:
            continue
        for ax in axes:
            spread = cell.max(axis=ax) - cell.min(axis=ax)     # per line across the stretch
            worst = float(spread.max())
            if worst > tol:
                along = "horizontally" if ax == 1 else "vertically"
                line = np.unravel_index(int(spread.max(axis=-1).argmax()), spread.shape[:-1])[0]
                where = (f"row y={sl[0].start + line}" if ax == 1 else f"column x={sl[1].start + line}")
                out.append(f"{label} changes by {worst:.0f}/255 {along} (worst at {where}) and is "
                           f"stretched {along}, so it draws a streak; move SliceCenter out of the "
                           f"corner/border or redraw the strip uniform (tolerance {tol:g})")
    return out


def geometry_problems(img_size, center, scale=1.0, element=None) -> list[tuple[str, str]]:
    """(code, message) for a SliceCenter that cannot work. Codes match verify_ui."""
    W, H = img_size
    x0, y0, x1, y1 = center
    out = []
    if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
        out.append(("slice_bounds", f"SliceCenter ({x0:g}, {y0:g}, {x1:g}, {y1:g}) leaves the "
                                    f"{W}x{H} source image; it is in SOURCE pixels, max corner <= ({W}, {H})"))
    if x1 <= x0 or y1 <= y0:
        out.append(("slice_center", f"SliceCenter ({x0:g}, {y0:g}, {x1:g}, {y1:g}) has a centre of "
                                    f"{x1 - x0:g}x{y1 - y0:g}px; it is Rect(minX, minY, maxX, maxY), "
                                    f"not insets, and needs a positive size"))
    if element is not None:
        ew, eh = element
        need_w = (max(0, x0) + max(0, W - x1)) * scale
        need_h = (max(0, y0) + max(0, H - y1)) * scale
        if ew + 0.5 < need_w or eh + 0.5 < need_h:
            out.append(("slice_small", f"element is {ew:.0f}x{eh:.0f} but its corners need "
                                       f"{need_w:.0f}x{need_h:.0f} (source corners x SliceScale {scale:g}); "
                                       f"Roblox crops rather than squashes, so the corners collide - "
                                       f"make the element bigger or lower SliceScale"))
    return out


# ----------------------------------------------------------------------------- self-test

def selftest() -> int:
    """nine_slice() against a synthetic source, and check() against good and bad ones."""
    sys.path.insert(0, str(HERE))
    from ui_build import nine_slice

    C = {"tl": (255, 0, 0), "tr": (0, 200, 0), "bl": (0, 0, 255), "br": (255, 255, 0),
         "t": (0, 255, 255), "b": (255, 0, 255), "l": (255, 128, 0), "r": (128, 0, 255),
         "c": (128, 128, 128)}
    src = Image.new("RGBA", (48, 48))
    d = ImageDraw.Draw(src)
    cells = {"tl": (0, 0), "t": (16, 0), "tr": (32, 0), "l": (0, 16), "c": (16, 16),
             "r": (32, 16), "bl": (0, 32), "b": (16, 32), "br": (32, 32)}
    for k, (x, y) in cells.items():
        d.rectangle([x, y, x + 15, y + 15], fill=C[k] + (255,))
    marks = {(3, 5): (255, 255, 255), (44, 2): (0, 0, 0), (1, 46): (255, 255, 255), (40, 40): (0, 0, 0)}
    for xy, col in marks.items():
        src.putpixel(xy, col + (255,))
    center = (16, 16, 32, 32)
    fails = []

    def px(im, x, y):
        return im.getpixel((x, y))[:3]

    def region_is(im, box, col, label):
        a = np.asarray(im.crop(box))[..., :3].reshape(-1, 3)
        if not (a == np.array(col)).all():
            fails.append(f"{label}: region {box} not uniformly {col}")

    def same(a, b, label):
        if a.tobytes() != b.tobytes():
            fails.append(f"{label}: pixels differ")

    # 1. natural size: identity
    same(nine_slice(src, center, (48, 48)), src, "48x48 identity")
    # 2. bigger: corners untouched and in place, edges stretch on one axis only
    o = nine_slice(src, center, (200, 100))
    same(o.crop((0, 0, 16, 16)), src.crop((0, 0, 16, 16)), "200x100 TL corner")
    same(o.crop((184, 0, 200, 16)), src.crop((32, 0, 48, 16)), "200x100 TR corner")
    same(o.crop((0, 84, 16, 100)), src.crop((0, 32, 16, 48)), "200x100 BL corner")
    same(o.crop((184, 84, 200, 100)), src.crop((32, 32, 48, 48)), "200x100 BR corner")
    region_is(o, (16, 0, 184, 16), C["t"], "200x100 top edge")
    region_is(o, (16, 84, 184, 100), C["b"], "200x100 bottom edge")
    region_is(o, (0, 16, 16, 84), C["l"], "200x100 left edge")
    region_is(o, (184, 16, 200, 84), C["r"], "200x100 right edge")
    region_is(o, (16, 16, 184, 84), C["c"], "200x100 centre")
    for (mx, my), col, (ex, ey) in (((3, 5), (255, 255, 255), (3, 5)), ((44, 2), (0, 0, 0), (196, 2)),
                                    ((1, 46), (255, 255, 255), (1, 98)), ((40, 40), (0, 0, 0), (192, 92))):
        if px(o, ex, ey) != col:
            fails.append(f"200x100 marker from source {mx, my} not at {ex, ey}")
    # 3. SliceScale 0.5: corners and edge thickness halve, the centre fills the rest
    o = nine_slice(src, center, (120, 64), scale=0.5)
    region_is(o, (8, 0, 112, 8), C["t"], "scale 0.5 top edge is 8px thick")
    region_is(o, (8, 8, 112, 56), C["c"], "scale 0.5 centre starts at 8px")
    region_is(o, (0, 8, 8, 56), C["l"], "scale 0.5 left edge is 8px wide")
    if px(o, 6, 1) != C["tl"] or px(o, 113, 6) != C["tr"]:
        fails.append("scale 0.5 corners not where expected")
    # 4. SliceScale 2: corners double
    o = nine_slice(src, center, (100, 80), scale=2.0)
    region_is(o, (32, 0, 68, 32), C["t"], "scale 2 top edge is 32px thick")
    region_is(o, (32, 32, 68, 48), C["c"], "scale 2 centre")
    # 5. narrower than the source middle but wider than the corners: the middle CROPS
    o = nine_slice(src, center, (40, 100))
    same(o.crop((24, 0, 40, 16)), src.crop((32, 0, 48, 16)), "40 wide: TR corner intact")
    region_is(o, (16, 0, 24, 16), C["t"], "40 wide: cropped top edge")
    # 6. SMALLER than both corners (20 < 16 + 16): each corner keeps its OUTER part.
    #    Roblox does not document this case; verify_ui fails it (slice_small).
    o = nine_slice(src, center, (20, 20))
    same(o.crop((0, 0, 10, 10)), src.crop((0, 0, 10, 10)), "20x20 TL outer part")
    same(o.crop((10, 0, 20, 10)), src.crop((38, 0, 48, 10)), "20x20 TR outer part")
    same(o.crop((0, 10, 10, 20)), src.crop((0, 38, 10, 48)), "20x20 BL outer part")
    same(o.crop((10, 10, 20, 20)), src.crop((38, 38, 48, 48)), "20x20 BR outer part")
    print(f"  nine_slice: 6 size cases (48x48, 200x100, scale 0.5, scale 2, 40 wide, 20x20): "
          f"{'all pixels as expected' if not fails else f'{len(fails)} mismatch(es)'}")

    # check(): a generated frame is clean, a tight cut and a striped strip are not
    for style in ("panel", "edgelight", "glass"):
        im, cen = draw_frame(style, radius=12, border=3)
        if strip_problems(im, cen) or geometry_problems(im.size, cen, 1.0, (300, 200)):
            fails.append(f"generated {style} frame failed its own check")
        tight = (2, 2, im.size[0] - 2, im.size[1] - 2)       # cut INSIDE the 12px curve
        if not strip_problems(im, tight):
            fails.append(f"{style}: a cut inside the corner curve was not caught")
    im, cen = draw_frame("panel", radius=12, border=3)
    bad = im.copy()
    ImageDraw.Draw(bad).line([(cen[0] + 1, cen[1]), (cen[0] + 1, cen[3] - 1)], fill=(60, 60, 60, 255))
    if not any("centre" in p for p in strip_problems(bad, cen)):
        fails.append("a dark column in the centre was not caught")
    codes = {c for c, _ in geometry_problems((40, 40), (10, 10, 50, 30))}
    codes |= {c for c, _ in geometry_problems((40, 40), (20, 10, 20, 30))}
    codes |= {c for c, _ in geometry_problems((40, 40), (10, 10, 30, 30), 1.0, (15, 100))}
    for want in ("slice_bounds", "slice_center", "slice_small"):
        if want not in codes:
            fails.append(f"geometry check never raised {want}")
    for f in fails:
        print(f"  FAIL {f}")
    print("selftest PASSED" if not fails else f"selftest FAILED ({len(fails)})")
    return 1 if fails else 0


# ----------------------------------------------------------------------------- cli

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen", help="draw a white 9-slice source PNG and print its slice block")
    g.add_argument("--style", choices=("panel", "edgelight", "glass"), default="panel")
    g.add_argument("--radius", type=int, default=12, help="corner radius, source px")
    g.add_argument("--border", type=int, default=3, help="border / rim width, source px (0 = none)")
    g.add_argument("--light", type=int, default=2, help="edgelight: width of the inner light line")
    g.add_argument("--size", type=int, nargs="+", default=None,
                   help="W [H] of the source; default is the smallest that holds the corners")
    g.add_argument("--fill-alpha", type=float, default=0.35, help="glass: fill opacity")
    g.add_argument("--rim-alpha", type=float, default=0.9, help="glass: rim opacity")
    g.add_argument("--border-lum", type=int, default=150, help="panel/edgelight: border grey (tints darker)")
    g.add_argument("--fill-lum", type=int, default=228, help="edgelight: fill grey, below the 255 light")
    g.add_argument("--out", required=True)
    c = sub.add_parser("check", help="check a source PNG and SliceCenter")
    c.add_argument("png")
    c.add_argument("--center", type=float, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    c.add_argument("--scale", type=float, default=1.0)
    c.add_argument("--element", type=float, nargs=2, default=None, metavar=("W", "H"))
    c.add_argument("--tol", type=float, default=STRIP_TOL)
    sub.add_parser("selftest", help="prove the slicer and the checks")
    a = ap.parse_args()

    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "gen":
        size = None if not a.size else (a.size[0], a.size[-1])
        im, cen = draw_frame(a.style, a.radius, a.border, a.light, size, a.fill_alpha,
                             a.rim_alpha, a.border_lum, a.fill_lum)
        probs = strip_problems(im, cen)
        if probs:  # the generator must never hand out a source its own gate fails
            print("\n".join(f"  FAIL {p}" for p in probs))
            return 1
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        cw, ch = cen[0] + im.size[0] - cen[2], cen[1] + im.size[1] - cen[3]
        print(f"[9slice] {out}  {im.size[0]}x{im.size[1]}  style={a.style} radius={a.radius} border={a.border}")
        print(f"  SliceCenter = Rect.new({cen[0]}, {cen[1]}, {cen[2]}, {cen[3]})")
        print(f"  smallest element at SliceScale s: {cw}s x {ch}s px")
        print('  "slice": ' + json.dumps({"image": out.stem, "center": list(cen), "scale": 1.0}))
        return 0
    im = Image.open(a.png)
    el = tuple(a.element) if a.element else None
    probs = [f"[{code}] {msg}" for code, msg in geometry_problems(im.size, tuple(a.center), a.scale, el)]
    probs += [f"[slice_strip] {p}" for p in strip_problems(im, a.center, a.tol)]
    print(f"{a.png}  {im.size[0]}x{im.size[1]}  center {tuple(a.center)}  scale {a.scale:g}"
          + (f"  element {el[0]:g}x{el[1]:g}" if el else ""))
    for p in probs:
        print(f"  FAIL {p}")
    print("  clean" if not probs else f"  {len(probs)} problem(s)")
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main())
