"""Cut a studio_photo.py capture out of its green backdrop and give it the game's sticker outline.

    python photo_cutout.py capture.jpg --out art.png [--outline "#181C42" --width 7]
                                       [--silhouette "#5C46AA" --mark "?"]    # a locked / mystery version
                                       [--halo "#FF6E14"]                     # heat glow (a falling meteor)

Measured on real Studio renders: green dominance g - max(r, b) keys a flat SmoothPlastic
backdrop cleanly even from Studio's JPEG; full background above 90, full subject below 40; then the green is pulled
down to max(r, b) where it dominated (despill), the alpha is median-filtered and the art cropped. A dilated alpha in
the outline colour makes the same chunky outline the game's drawn icons have, so renders sit in the icon set.
Check the result on two backgrounds (grey and a saturated one) before using it: a fringe shows on one of them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = Path(__file__).resolve().parent.parent / "references/fonts/FredokaOne-Regular.ttf"


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def key(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    dom = g - np.maximum(r, b)
    alpha = np.clip((90 - dom) / 50, 0, 1)
    a[..., 1] = np.where(dom > 0, np.maximum(r, b), g)
    m = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))
    im = Image.fromarray(np.dstack([a.clip(0, 255), np.asarray(m)]).astype(np.uint8), "RGBA")
    box = m.point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        raise SystemExit(f"{path}: nothing left after keying - is the backdrop green and the subject in frame?")
    return im.crop(box)


def outline(im, colour, width, pad=16):
    W, H = im.width + 2 * pad, im.height + 2 * pad
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = Image.new("L", (W, H), 0)
    a.paste(im.getchannel("A"), (pad, pad))
    ring = a.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(2 * width + 1)).filter(ImageFilter.GaussianBlur(0.8))
    out.paste(Image.new("RGBA", (W, H), colour + (255,)), (0, 0), ring)
    out.alpha_composite(im, (pad, pad))
    return out


def silhouette(im, tint, mark, ink):
    a = np.asarray(im).astype(np.float32)
    lum = (0.3 * a[..., 0] + 0.59 * a[..., 1] + 0.11 * a[..., 2]) / 255
    a[..., :3] = np.clip(np.array(tint, np.float32) * (0.45 + 1.1 * lum[..., None]), 0, 255)  # keep the render's own shading
    out = Image.fromarray(a.astype(np.uint8), "RGBA")
    if mark:
        f = ImageFont.truetype(str(FONT), int(out.height * 0.72))
        d = ImageDraw.Draw(out)
        bb = d.textbbox((0, 0), mark, font=f, stroke_width=14)
        d.text(((out.width - (bb[2] - bb[0])) / 2 - bb[0], (out.height - (bb[3] - bb[1])) / 2 - bb[1]), mark, font=f,
               fill=(255, 255, 255, 255), stroke_width=14, stroke_fill=ink + (255,))
    return out


def halo(im, colour, pad=120):
    W, H = im.width + 2 * pad, im.height + 2 * pad
    a = Image.new("L", (W, H), 0)
    a.paste(im.getchannel("A"), (pad, pad))
    g = np.asarray(a.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(18))).astype(np.float32) / 255
    hot, rim = np.array([255, 236, 140]), np.array(colour)
    col = np.zeros((H, W, 4), np.float32)
    col[..., :3] = rim + (hot - rim) * (np.clip(g * 1.6, 0, 1)[..., None] ** 2)
    col[..., 3] = np.clip(g * 1.25, 0, 1) * 255
    out = Image.fromarray(col.astype(np.uint8), "RGBA")
    out.alpha_composite(im, (pad, pad))
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("capture")
    ap.add_argument("--out", required=True)
    ap.add_argument("--outline", default="#181C42")
    ap.add_argument("--width", type=int, default=7,
                    help="OUTLINE thickness in px (NOT the output size; resize afterwards)")
    ap.add_argument("--silhouette", help="tint hex: a shaded locked/mystery version")
    ap.add_argument("--mark", default="", help="text stamped on a silhouette, e.g. ?")
    ap.add_argument("--halo", help="glow hex around the art, e.g. #FF6E14 for heat")
    a = ap.parse_args()
    # --width 256 was passed meaning "256 px icon". It drew a 256 px navy
    # outline round the subject (read as "the background was not keyed") and MaxFilter(513) on a 1900 px capture
    # ran for minutes (read as "the tool hangs"). An outline is a few px; refuse the misuse at once.
    if not 0 <= a.width <= 40:
        raise SystemExit(f"--width {a.width}: that is the OUTLINE thickness in px (default 7), not the icon size. "
                         "Cut out first, then resize the PNG.")
    ink = hexrgb(a.outline)
    im = key(a.capture)
    im = outline(im, ink, a.width)
    if a.halo:
        im = halo(im, hexrgb(a.halo))
    if a.silhouette:
        im = silhouette(im, hexrgb(a.silhouette), a.mark, ink)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    im.save(a.out)
    print(a.out, im.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
