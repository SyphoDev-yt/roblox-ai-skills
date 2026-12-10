"""Draw round SYMBOL BADGES (type / element / status icons) and a CYCLE WHEEL.

    python badges.py --out icons/ --size 256 \
        --badge IconSprout=sprout:#7FD66B --badge IconScorch=sun:#FFB938 \
        --badge IconRustle=leaf:#C8642E --badge IconHush=snowflake:#8FD4FF \
        --wheel IconSeasonWheel=IconSprout,IconHush,IconRustle,IconScorch

WHY DRAWN. Same reason glyphs.py exists: a type badge is a flat disc plus a
simple symbol, which is GEOMETRY, and geometry is what a diffusion model is worst
at and a drawing routine is perfect at. A drawn set is consistent by construction
(identical disc, identical outline, identical light) at zero quota, in a second.
Made for a game with four element types.

THE WHEEL. A rock-paper-scissors chart ("each type beats the next") is a ring of
badges with clockwise arrows between them. It is one static image, so it costs one
upload instead of N ImageLabels plus rotated arrow frames in the tree (and a
rotated frame is the ClipsDescendants trap waiting to happen). Order the names
clockwise from the top: an arrow points from a badge to the one it beats.

The outline is a DILATION (uniform at any shape), the same construction glyphs.py
uses, and the disc carries the depth stack's top light so it sits beside the
panels without looking flatter than them.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SS = 4
OUTLINE = (18, 26, 32)


def _hex(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ symbols
# Each draws WHITE (255) on an L mask of side S; 0 carves.

def _bar(d, x0, y0, x1, y1, w, fill=255):
    d.line([(x0, y0), (x1, y1)], fill=fill, width=int(w))
    for px, py in ((x0, y0), (x1, y1)):
        d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], fill=fill)


def _lens(d, p0, p1, half_w, fill=255, steps=48):
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    a, b = [], []
    for i in range(steps + 1):
        t = i / steps
        cx, cy = x0 + dx * t, y0 + dy * t
        o = half_w * math.sin(math.pi * t) ** 0.8
        a.append((cx + nx * o, cy + ny * o))
        b.append((cx - nx * o, cy - ny * o))
    d.polygon(a + b[::-1], fill=fill)


def sprout(d, S):
    _bar(d, S * .50, S * .74, S * .50, S * .47, S * .075)
    _lens(d, (S * .50, S * .50), (S * .25, S * .37), S * .085)
    _lens(d, (S * .50, S * .47), (S * .76, S * .29), S * .095)


def sun(d, S):
    c, r = S / 2, S * .135
    d.ellipse([c - r, c - r, c + r, c + r], fill=255)
    for k in range(8):
        a = math.radians(k * 45 - 90)
        _bar(d, c + math.cos(a) * S * .205, c + math.sin(a) * S * .205,
             c + math.cos(a) * S * .285, c + math.sin(a) * S * .285, S * .062)


def leaf(d, S):
    p0, p1 = (S * .33, S * .67), (S * .70, S * .29)
    _lens(d, p0, p1, S * .135)
    _bar(d, S * .33, S * .67, S * .25, S * .76, S * .05)          # stem
    _bar(d, S * .37, S * .63, S * .64, S * .35, S * .028, fill=0)  # midrib, carved


def snowflake(d, S):
    c = S / 2
    for k in range(6):
        a = math.radians(k * 60 - 90)
        ex, ey = c + math.cos(a) * S * .29, c + math.sin(a) * S * .29
        _bar(d, c, c, ex, ey, S * .058)
        bx, by = c + math.cos(a) * S * .19, c + math.sin(a) * S * .19
        for s in (-1, 1):
            b = a + s * math.radians(42)
            _bar(d, bx, by, bx + math.cos(b) * S * .085, by + math.sin(b) * S * .085, S * .048)


def flame(d, S):
    pts = []
    for i in range(61):
        t = i / 60 * 2 * math.pi
        r = S * .17 * (1 + .55 * max(0, -math.sin(t)) ** 2)
        pts.append((S / 2 + math.cos(t) * S * .17, S * .56 + math.sin(t) * r))
    d.polygon(pts, fill=255)


def drop(d, S):
    c = S / 2
    d.ellipse([c - S * .16, S * .44, c + S * .16, S * .76], fill=255)
    d.polygon([(c - S * .15, S * .56), (c + S * .15, S * .56), (c, S * .22)], fill=255)


SYMBOLS = {"sprout": sprout, "sun": sun, "leaf": leaf, "snowflake": snowflake,
           "flame": flame, "drop": drop}


# ------------------------------------------------------------------ rendering

def _dilate(mask, px):
    return ndimage.binary_dilation(mask, ndimage.generate_binary_structure(2, 2),
                                   iterations=max(1, int(px)))


def badge(symbol: str, colour, size: int) -> Image.Image:
    S = size * SS
    c, R = S / 2, S * .42
    disc_img = Image.new("L", (S, S), 0)
    ImageDraw.Draw(disc_img).ellipse([c - R, c - R, c + R, c + R], fill=255)
    disc = np.asarray(disc_img) > 127
    sym_img = Image.new("L", (S, S), 0)
    SYMBOLS[symbol](ImageDraw.Draw(sym_img), S)
    sym = (np.asarray(sym_img) > 127) & disc

    outer = _dilate(disc, S * .045)
    sym_edge = _dilate(sym, S * .018) & disc

    base = np.array(colour, np.float32)
    ramp = np.linspace(1.16, 0.86, S)[:, None, None]
    face = np.clip(base[None, None, :] * ramp, 0, 255)
    rgb = np.zeros((S, S, 3), np.float32)
    rgb[outer] = OUTLINE
    rgb[disc] = face.repeat(S, 1)[disc]          # (S,1,3) top-lit column -> (S,S,3)
    rgb[sym_edge] = base * 0.55
    rgb[sym] = (255, 255, 255)
    alpha = (outer * 255).astype(np.uint8)
    out = Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")
    return out.resize((size, size), Image.LANCZOS)


def wheel(badge_paths: list[Path], size: int) -> Image.Image:
    """Badges clockwise from the top, an arrow from each to the next."""
    S = size * SS
    c = S / 2
    n = len(badge_paths)
    ring = S * .335
    bsize = int(S * .31)
    arrows = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(arrows)
    gap = math.degrees(math.asin((bsize * .52) / ring))
    w = S * .05
    for i in range(n):
        a0 = -90 + i * 360 / n + gap
        a1 = -90 + (i + 1) * 360 / n - gap - 9
        d.arc([c - ring, c - ring, c + ring, c + ring], a0, a1, fill=255, width=int(w))
        # arrowhead at a1, pointing along the clockwise tangent
        t = math.radians(a1)
        hx, hy = c + math.cos(t) * ring, c + math.sin(t) * ring
        tx, ty = -math.sin(t), math.cos(t)          # clockwise tangent
        nx, ny = math.cos(t), math.sin(t)
        L, H = S * .07, S * .062
        d.polygon([(hx + tx * L, hy + ty * L), (hx + nx * H, hy + ny * H),
                   (hx - nx * H, hy - ny * H)], fill=255)
    m = np.asarray(arrows) > 127
    edge = _dilate(m, S * .016)
    rgb = np.zeros((S, S, 3), np.uint8)
    rgb[edge] = OUTLINE
    rgb[m] = (255, 255, 255)
    img = Image.fromarray(np.dstack([rgb, (edge * 255).astype(np.uint8)]), "RGBA")
    for i, p in enumerate(badge_paths):
        a = math.radians(-90 + i * 360 / n)
        b = Image.open(p).convert("RGBA").resize((bsize, bsize), Image.LANCZOS)
        img.alpha_composite(b, (int(c + math.cos(a) * ring - bsize / 2),
                                int(c + math.sin(a) * ring - bsize / 2)))
    return img.resize((size, size), Image.LANCZOS)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=256)
    ap.add_argument("--badge", action="append", default=[],
                    help="Name=symbol:#RRGGBB  (symbols: " + ", ".join(SYMBOLS) + ")")
    ap.add_argument("--wheel", action="append", default=[],
                    help="Name=BadgeA,BadgeB,...  clockwise from the top; badges must "
                         "already exist in --out (or be drawn in the same run)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for spec in a.badge:
        name, rest = spec.split("=", 1)
        sym, col = rest.split(":", 1)
        badge(sym, _hex(col), a.size).save(out / f"{name}.png")
        print(f"  badge {name:<16} {sym:<10} {col}")
    for spec in a.wheel:
        name, rest = spec.split("=", 1)
        paths = [out / f"{n}.png" for n in rest.split(",")]
        missing = [p.name for p in paths if not p.exists()]
        if missing:
            raise SystemExit(f"wheel {name}: missing {missing}")
        wheel(paths, a.size).save(out / f"{name}.png")
        print(f"  wheel {name:<16} {rest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
