"""Anime face decals for R6 heads, from a JSON spec. One PNG per character expression.

    python faces.py faces/spec.json faces/out        -> <character>_<expr>.png + sheet.png

Transparent background so the head's own skin shows through; features sit in the middle band of
a square texture, which is where a classic R6 head decal lands. Drawn at 4x and downsampled.
Eye close-ups fill the screen with these, so they are judged on the sheet AND on a real head in
an edit-mode frame before anything ships.

Spec (see references/faces.md for every field):
{
  "hero": {
    "base": {"eyes": {"iris": [[20,20,28],[70,70,90]]}, "brows": {"angle": 12}, "mouth": "flat"},
    "expressions": {
      "determined": {"brows": {"angle": 24}, "mouth": "frown"},
      "powered": {"eyes": {"iris": [[0,120,110],[90,230,210]], "lid": 0.3, "pupil": "small"}}
    }
  }
}
Expression fields override base fields one level deep (eyes, brows merge; mouth/extras replace).
"""
import json
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 8                 # supersample factor (drawing coordinates are in a 512 grid)
N = 1024              # output size: Roblox's upload max; 512 read soft in close-ups
W = 512 * S
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
INK = (24, 18, 22, 255)
WHITE = (255, 255, 255, 255)


def P(x, y):
    return (x * S, y * S)


def arc_pts(cx, cy, w, h, a0, a1, n=40, tilt=0.0):
    """Points on an ellipse arc; angles in degrees, 0 = right, 90 = down (image space)."""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        x, y = cx + math.cos(a) * w / 2, cy + math.sin(a) * h / 2
        # tilt: raise the outer half of the eye
        pts.append((x, y + tilt * (x - cx) / (w / 2)))
    return pts


def poly(d, pts, fill):
    d.polygon([P(*p) for p in pts], fill=fill)


def stroke(d, pts, width, fill=INK):
    d.line([P(*p) for p in pts], fill=fill, width=int(width * S), joint="curve")
    for p in (pts[0], pts[-1]):
        r = width * S / 2
        d.ellipse([p[0] * S - r, p[1] * S - r, p[0] * S + r, p[1] * S + r], fill=fill)


def eye(img, cx, cy, side, *, w=96, h=104, iris=((40, 110, 220), (120, 200, 255)), lid=0.0,
        tilt=0.0, pupil="round", lash=13, lower=True, iris_scale=1.0, lash_color=None):
    """side = -1 for the eye on the image's left, +1 on the right (outer corner direction)."""
    d = ImageDraw.Draw(img)
    t = tilt * side * -1  # positive tilt raises the outer corner on both eyes
    top_y = cy - h / 2 + lid * h * 0.55
    # sclera: an almond from a flattened top arc and a rounder bottom arc
    top = arc_pts(cx, top_y + h * 0.18, w, h * 0.36, 180, 360, tilt=t)
    bot = arc_pts(cx, cy + h * 0.05, w * 0.92, h * 0.9 - lid * h * 0.3, 0, 180, tilt=t)
    shape = top + bot
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon([P(*p) for p in shape], fill=255)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    poly(ld, shape, WHITE)
    # iris: vertical gradient ellipse, slightly toward the nose
    icx, icy = cx - side * w * 0.04, cy + h * 0.06
    iw, ih = w * 0.62 * iris_scale, h * 0.8 * iris_scale
    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    steps = 24
    for i in range(steps):
        f = i / (steps - 1)
        c = tuple(int(iris[0][k] + (iris[1][k] - iris[0][k]) * f) for k in range(3)) + (255,)
        y0 = icy - ih / 2 + ih * f * 0.92
        gd.ellipse([P(icx - iw / 2, icy - ih / 2)[0], P(0, y0)[1], P(icx + iw / 2, 0)[0],
                    P(0, icy + ih / 2)[1]], fill=c)
    gd.ellipse([*P(icx - iw / 2, icy - ih / 2), *P(icx + iw / 2, icy + ih / 2)], outline=INK, width=3 * S)
    if pupil == "round":
        pr = iw * 0.24
        gd.ellipse([*P(icx - pr, icy - pr * 1.25), *P(icx + pr, icy + pr * 1.25)], fill=INK)
    elif pupil == "small":
        pr = iw * 0.12
        gd.ellipse([*P(icx - pr, icy - pr), *P(icx + pr, icy + pr)], fill=INK)
    elif pupil == "slit":
        gd.ellipse([*P(icx - iw * 0.07, icy - ih * 0.36), *P(icx + iw * 0.07, icy + ih * 0.36)], fill=INK)
    # highlights
    hx, hy = icx + side * iw * -0.2, icy - ih * 0.2
    gd.ellipse([*P(hx - iw * 0.13, hy - iw * 0.13), *P(hx + iw * 0.13, hy + iw * 0.13)], fill=WHITE)
    gd.ellipse([*P(icx + side * iw * 0.18 - iw * 0.06, icy + ih * 0.2 - iw * 0.06),
                *P(icx + side * iw * 0.18 + iw * 0.06, icy + ih * 0.2 + iw * 0.06)], fill=WHITE)
    layer.alpha_composite(grad)
    # lid shadow under the upper lash
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    poly(ImageDraw.Draw(sh), top + [(cx + w / 2, top_y + h * 0.3), (cx - w / 2, top_y + h * 0.3)], (40, 30, 60, 90))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * S)))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    # upper lash: thick, thickest at the outer corner, with a flick
    outer = top[-1] if side > 0 else top[0]
    flick = (outer[0] + side * w * 0.14, outer[1] - h * 0.04)
    if lash_color:   # pale lashes (white-haired characters): a grey edge so they read on light skin
        edge = (110, 118, 140, 255)
        stroke(d, top, lash + 4, edge)
        stroke(d, [outer, flick], lash * 0.8 + 4, edge)
    stroke(d, top, lash, tuple(lash_color) + (255,) if lash_color else INK)
    stroke(d, [outer, flick], lash * 0.8, tuple(lash_color) + (255,) if lash_color else INK)
    if lower:
        lo = arc_pts(cx, cy + h * 0.05, w * 0.92, h * 0.9 - lid * h * 0.3, 20, 160, tilt=t)
        lo = lo[4:-4] if side > 0 else lo[4:-4]
        stroke(d, lo[len(lo) // 2:] if side > 0 else lo[:len(lo) // 2], 3.5)


def closed_eye(img, cx, cy, side, shape="squeeze", w=90):
    d = ImageDraw.Draw(img)
    if shape == "happy":   # ^ ^
        stroke(d, arc_pts(cx, cy + 12, w, 50, 200, 340), 11)
    elif shape == "line":  # shut and relaxed: one lid line, lashes at the outer corner (a scarred, shut eye)
        stroke(d, arc_pts(cx, cy - 2, w * 0.95, 22, 20, 160), 9)
        stroke(d, [(cx + side * w * 0.46, cy + 2), (cx + side * w * 0.58, cy - 8)], 7)
    else:                  # > <  squeezed shut
        stroke(d, [(cx + side * w * 0.45, cy - 22), (cx - side * w * 0.35, cy), (cx + side * w * 0.45, cy + 20)], 11)


def brow(img, cx, cy, side, angle, w=92, thick=12, raise_=0.0, color=None):
    """angle > 0 = angry (inner end down)."""
    d = ImageDraw.Draw(img)
    inner = (cx - side * w * 0.5, cy + angle * 0.5 - raise_)
    outer = (cx + side * w * 0.5, cy - angle * 0.5 - raise_)
    mid = ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - 4)
    pts = [inner, mid, outer]
    shape = [(inner[0], inner[1] - thick / 2), (mid[0], mid[1] - thick * 0.7), (outer[0], outer[1] - 2),
             (outer[0], outer[1] + 2), (mid[0], mid[1] + thick * 0.4), (inner[0], inner[1] + thick / 2)]
    if color:   # pale brows: grey edge, then the colour
        d.line([P(*q) for q in shape + shape[:1]], fill=(110, 118, 140, 255), width=int(3 * S), joint="curve")
    poly(d, shape, tuple(color) + (255,) if color else INK)


def mouth(img, kind, cx=256, cy=372):
    d = ImageDraw.Draw(img)
    if kind == "none":
        return                                      # covered by a mask accessory
    if kind == "flat":
        stroke(d, [(cx - 26, cy), (cx + 26, cy + 1)], 6)
    elif kind == "frown":
        stroke(d, arc_pts(cx, cy + 14, 64, 26, 200, 340), 6)
    elif kind == "smirk":
        stroke(d, [(cx - 30, cy + 2), (cx + 6, cy + 4), (cx + 30, cy - 10)], 6)
    elif kind == "grin":
        poly(d, arc_pts(cx, cy - 10, 120, 70, 0, 180), (90, 20, 30, 255))
        poly(d, [(cx - 58, cy - 10), (cx + 58, cy - 10), (cx + 50, cy + 2), (cx - 50, cy + 2)], WHITE)
        stroke(d, arc_pts(cx, cy - 10, 120, 70, 0, 180) + [(cx - 60, cy - 10), (cx + 60, cy - 10)], 6)
    elif kind == "shout":
        shape = [(cx - 44, cy - 22), (cx + 44, cy - 22), (cx + 30, cy + 40), (cx - 30, cy + 40)]
        poly(d, shape, (90, 18, 30, 255))
        poly(d, [(cx - 22, cy + 22), (cx + 22, cy + 22), (cx + 26, cy + 40), (cx - 26, cy + 40)], (210, 90, 100, 255))
        poly(d, [(cx - 42, cy - 22), (cx + 42, cy - 22), (cx + 38, cy - 10), (cx - 38, cy - 10)], WHITE)
        stroke(d, shape + [shape[0]], 6)
    elif kind == "snarl":
        shape = [(cx - 48, cy - 12), (cx + 48, cy - 12), (cx + 36, cy + 24), (cx - 36, cy + 24)]
        poly(d, shape, (90, 18, 30, 255))
        poly(d, [(cx - 46, cy - 12), (cx + 46, cy - 12), (cx + 42, cy - 2), (cx - 42, cy - 2)], WHITE)
        for fx in (-30, 30):  # fangs
            poly(d, [(cx + fx - 7, cy - 4), (cx + fx + 7, cy - 4), (cx + fx, cy + 12)], WHITE)
        stroke(d, shape + [shape[0]], 6)
    elif kind == "clench":
        shape = [(cx - 40, cy - 12), (cx + 40, cy - 12), (cx + 34, cy + 14), (cx - 34, cy + 14)]
        poly(d, shape, WHITE)
        stroke(d, [(cx - 38, cy + 1), (cx + 38, cy + 1)], 3)
        for tx in (-20, 0, 20):
            stroke(d, [(cx + tx, cy - 11), (cx + tx, cy + 13)], 3)
        stroke(d, shape + [shape[0]], 6)
    elif kind == "gasp":
        d.ellipse([*P(cx - 14, cy - 10), *P(cx + 14, cy + 20)], fill=(90, 18, 30, 255), outline=INK, width=5 * S)


def whiskers(img, heavy=False):
    d = ImageDraw.Draw(img)
    t = 9 if heavy else 6
    for side in (-1, 1):
        for k, dy in enumerate((-14, 0, 14)):
            x0 = 256 + side * 112
            stroke(d, [(x0, 318 + dy), (x0 + side * (58 + (6 if k == 1 else 0)), 316 + dy * 1.25)], t)


def blush_lines(img):
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        for k in range(3):
            x = 256 + side * (118 + k * 14)
            stroke(d, [(x, 300), (x - 8, 316)], 3, fill=(200, 70, 80, 200))


def sweat(img):
    d = ImageDraw.Draw(img)
    x, y = 400, 200
    poly(d, [(x, y - 26), (x + 14, y + 6), (x, y + 16), (x - 14, y + 6)], (150, 210, 255, 230))
    stroke(d, [(x, y - 26), (x + 14, y + 6), (x, y + 16), (x - 14, y + 6), (x, y - 26)], 3)




# ----------------------------------------------------------------------------- extra marks
def vein(img, x=372, y=150):
    """Anime anger vein (the cross mark on the forehead)."""
    d = ImageDraw.Draw(img)
    red = (200, 30, 40, 255)
    for a in (0, 90, 180, 270):
        r = math.radians(a + 45)
        cx, cy = x + math.cos(r) * 16, y + math.sin(r) * 16
        stroke(d, arc_pts(cx, cy, 26, 26, a + 180 - 50, a + 180 + 50, n=12), 6, fill=red)


def cheeks(img, color=(255, 120, 150, 140)):
    d = ImageDraw.Draw(img)
    for x in (130, 382):
        d.ellipse([*P(x - 34, 318), *P(x + 34, 344)], fill=color)


def freckles(img, color=(150, 90, 60, 220)):
    d = ImageDraw.Draw(img)
    for cx in (140, 372):
        for dx, dy in ((-14, 0), (0, 8), (14, 0), (-6, 14), (8, 16)):
            d.ellipse([*P(cx + dx - 3, 318 + dy - 3), *P(cx + dx + 3, 318 + dy + 3)], fill=color)


def scar_left(img):
    """Scar under the eye on the image's left (the character's right), stitched."""
    d = ImageDraw.Draw(img)
    stroke(d, [(132, 300), (196, 312)], 4, fill=(120, 40, 40, 255))
    for x in (148, 164, 180):
        stroke(d, [(x, 296), (x + 3, 318)], 3, fill=(120, 40, 40, 255))


def scar_eye(img):
    """A straight vertical scar through the eye on the image's right, brow to cheek."""
    d = ImageDraw.Draw(img)
    stroke(d, [(R_EYE + 2, 140), (R_EYE - 4, 330)], 5, fill=(140, 60, 60, 255))


def tear_lines(img):
    """A long line from each inner eye corner down the cheek."""
    d = ImageDraw.Draw(img)
    for x, side in ((L_EYE, -1), (R_EYE, 1)):
        stroke(d, [(x - side * 22, 292), (x - side * 30, 340)], 3.4, fill=(70, 45, 45, 255))


def mouth_extra(img, kind, cx=256, cy=372):
    d = ImageDraw.Draw(img)
    if kind == "smile":
        stroke(d, arc_pts(cx, cy - 12, 70, 34, 20, 160), 6)
        return True
    if kind == "wide_grin":   # toothy villain grin
        shape = arc_pts(cx, cy - 18, 170, 90, 0, 180)
        poly(d, shape, (70, 10, 20, 255))
        poly(d, [(cx - 82, cy - 18), (cx + 82, cy - 18), (cx + 70, cy), (cx - 70, cy)], WHITE)
        for tx in range(-60, 61, 20):
            stroke(d, [(cx + tx, cy - 18), (cx + tx, cy - 2)], 3)
        stroke(d, shape + [(cx - 85, cy - 18), (cx + 85, cy - 18)], 6)
        return True
    return False


# ----------------------------------------------------------------------------- spec rendering
L_EYE, R_EYE, EYE_Y = 168, 344, 236


def merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        else:
            out[k] = v
    return out


def render(spec):
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    e = spec.get("eyes", {})
    e0 = e
    for x, side, closed in ((L_EYE, -1, e0.get("closed_left", e0.get("closed"))),
                            (R_EYE, 1, e0.get("closed_right", e0.get("closed")))):
        e = {**e0, **e0.get("left" if side < 0 else "right", {})}   # one eye different from the other
        if e.get("style") == "none":
            continue  # covered by an accessory (a blindfold): mouth-only decal
        if closed:
            closed_eye(img, x, EYE_Y, side, closed)
        elif e.get("style") == "dot":
            # gag-style blank eyes (a deadpan face): a small solid oval, no iris, no lashes
            d = ImageDraw.Draw(img)
            rw, rh = e.get("w", 22) / 2, e.get("h", 16) / 2
            cy = EYE_Y + e.get("dy", 10)
            d.ellipse([*P(x - rw, cy - rh), *P(x + rw, cy + rh)], fill=INK)
        else:
            iris = tuple(tuple(c) for c in e.get("iris", [[20, 20, 28], [70, 70, 90]]))
            eye(img, x, EYE_Y + e.get("dy", 0), side, iris=iris, lid=e.get("lid", 0.15), tilt=e.get("tilt", 6),
                w=e.get("w", 96), h=e.get("h", 100), pupil=e.get("pupil", "round"), lash=e.get("lash", 13),
                iris_scale=e.get("iris_scale", 1.0), lash_color=e.get("lash_color"))
    b = spec.get("brows", {})
    if b.get("show", True):
        for x, side in ((L_EYE, -1), (R_EYE, 1)):
            ang = b.get("angle", 12)
            if side < 0 and "angle_left" in b:
                ang = b["angle_left"]
            if side > 0 and "angle_right" in b:
                ang = b["angle_right"]
            brow(img, x, EYE_Y - b.get("y", 72), side, ang, thick=b.get("thick", 12), raise_=b.get("raise", 0), color=b.get("color"))
    m = spec.get("mouth", "flat")
    if not mouth_extra(img, m):
        mouth(img, m)
    for ex in spec.get("extras", []):
        {"whiskers": lambda: whiskers(img), "whiskers_heavy": lambda: whiskers(img, heavy=True),
         "blush": lambda: blush_lines(img), "sweat": lambda: sweat(img), "vein": lambda: vein(img),
         "cheeks": lambda: cheeks(img), "freckles": lambda: freckles(img), "scar_left": lambda: scar_left(img),
         "scar_eye": lambda: scar_eye(img), "tear_lines": lambda: tear_lines(img)}[ex]()
    return img.resize((N, N), Image.LANCZOS)


def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path, encoding="utf-8"))
    os.makedirs(out, exist_ok=True)
    tiles = []
    for who, c in spec.items():
        for expr, over in c["expressions"].items():
            img = render(merge(c.get("base", {}), over))
            img.save(os.path.join(out, f"{who}_{expr}.png"))
            tiles.append((who, img, tuple(c.get("skin", [234, 184, 146]))))
    cols, cell = 5, 256
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (cell * cols, cell * rows), (40, 40, 48, 255))
    for i, (who, img, skin) in enumerate(tiles):
        tile = Image.new("RGBA", (cell, cell), skin + (255,))
        tile.alpha_composite(img.resize((cell, cell), Image.LANCZOS))
        sheet.paste(tile, ((i % cols) * cell, (i // cols) * cell))
    sheet.save(os.path.join(out, "sheet.png"))
    print(f"wrote {len(tiles)} faces + sheet.png to {out}")


if __name__ == "__main__":
    main()
