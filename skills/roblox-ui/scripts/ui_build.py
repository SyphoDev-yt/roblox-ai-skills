"""One UI spec -> a PNG mockup, a Rojo .model.json, and a Luau builder.

    python ui_build.py spec.json --out build/ --icons icons/ --png --model --luau

THE POINT OF THIS FILE. A mockup drawn in a design tool is a PICTURE of a UI, and
it drifts from the thing that ships. Here the mockup and the instance tree are
rendered from THE SAME RESOLVED TREE, so the PNG cannot disagree with the
.model.json about a size, a colour or a layout. The PNG is a fast local probe -
sub-second, no Studio, no plugin - and the Studio screenshot stays the ground
truth for anything the renderer approximates (font metrics, gradient banding).

LAYOUT IS ROBLOX'S, NOT CSS. Sizes and positions are UDim2 [sx, ox, sy, oy],
AnchorPoint moves the origin within the element, and containers may carry a
UIListLayout or UIGridLayout that overrides child positions. Implementing
Roblox's rules rather than a convenient approximation is what makes the preview
worth trusting.

EVERY VISIBLE ELEMENT IS THE DEPTH STACK from references/ui-recipes.md:

    Shadow   same rect, offset DOWN, darker and hue-shifted toward blue,
             UICorner + dark outer UIStroke
    Face     UICorner + UIGradient (Rotation -90, brighter at the top)
             + dark outer UIStroke

THE EDGE HIGHLIGHT IS OFF BY DEFAULT, and that is a correction. A common guide adds
a thin bright inner stroke and calls it the detail that surprised them most - but
it is drawn in Figma on a SATURATED button, where a lighter line reads as a lit
edge. Reproduced in Roblox as an inset frame it becomes a second border with a
visible gap between it and the dark outline, and on a cream panel that line is
almost white. On a real screen it read as "weird white lines on everything".
The UIGradient already carries the top-light, which is what the highlight was for.
Turn it back on per element, or theme-wide with "highlight": true.
"""

from __future__ import annotations

import argparse
import colorsys
import copy
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import patterns as _patterns

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE.parent / "references" / "fonts"
ICON_IDS: dict[str, int] = {}
# Folder of the spec being built, so a 9-slice "image" given as a PATH resolves
# relative to the spec file (see slice_source). Set by main() and by verify_ui.
SPEC_DIR: Path | None = None
# spec-node id() -> resolved pixel height at the reference resolution. Filled by
# measure_heights() so the Roblox emitter can cap text at the size the renderer
# actually drew, for scale-sized labels as well as offset ones.
RESOLVED_H: dict[int, float] = {}


# THEME FONTS AND FLAGS. A theme may
# set "font", "fontStyle" and "flat"; set_style() copies them here so the
# renderer and the emitter read ONE value - the same-tree rule, applied to the
# theme. The preview face is the closest LOCAL font to the Roblox family, so for
# anything but Fredoka the PNG's metrics are an approximation and Studio is truth.
FONTS = {
    #  name         preview TTF (references/fonts or C:/Windows/Fonts)  Roblox family      weight
    "FredokaOne":  ("FredokaOne-Regular.ttf", "FredokaOne", "Regular"),
    "BuilderSans": ("arialbd.ttf", "BuilderSans", "Bold"),
    "SourceSans":  ("arialbd.ttf", "SourceSansPro", "Bold"),
    "Merriweather": ("georgiab.ttf", "Merriweather", "Bold"),
    "Montserrat":  ("segoeuib.ttf", "Montserrat", "Bold"),
    # GothamMedium: numbers in a serif theme. A label
    # takes "font": "GothamMedium" to override the theme font for itself only.
    "GothamMedium": ("segoeui.ttf", "GothamSSm", "Medium"),
    # Roblox's own bundled faces (added for a paper-style UI). Their TTFs ship with
    # Studio (content/fonts), so the preview draws the REAL face and its metrics are true.
    "SpecialElite": ("SpecialElite-Regular.ttf", "SpecialElite", "Regular"),      # typewriter
    "PermanentMarker": ("PermanentMarker-Regular.ttf", "PermanentMarker", "Regular"),  # marker pen
    "Oswald": ("Oswald-Bold.ttf", "Oswald", "Bold"),                              # tall condensed
    "Kalam": ("Kalam-Regular.ttf", "Kalam", "Regular"),                           # handwriting
}


def _studio_font_dirs():
    """Studio's bundled font folders, newest install first (empty off Windows / without Studio)."""
    import os
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "Roblox" / "Versions"
    try:
        dirs = [d / "content" / "fonts" for d in root.iterdir() if (d / "content" / "fonts").is_dir()]
    except OSError:
        return []
    return sorted(dirs, key=lambda d: d.stat().st_mtime, reverse=True)


_STUDIO_FONTS = None


def text_outline(theme) -> str:
    """Colour of TEXT strokes. A theme whose
    panel outline is a thin gold rule needs its text strokes dark, and both used
    to read theme["outline"], so gold-ruled panels meant gold-haloed text.
    "textOutline" in the theme splits them; absent, behaviour is unchanged."""
    return theme.get("textOutline", theme["outline"])


def text_stroke_hex(spec, theme, palette=None) -> str:
    """A label's own stroke colour (2026-12-03): "textStrokeColour" (hex or palette name), else the theme's.
    Popular games stroke text in the LOCAL HUE DARKENED (a deep purple such as #1D0033 on purple, navy #002D57 on
    blue), not one black or navy everywhere."""
    c = spec.get("textStrokeColour")
    if not c:
        return text_outline(theme)
    c = (palette or {}).get(c, c)
    return c if isinstance(c, str) else text_outline(theme)
STYLE = {"font": "FredokaOne", "fontStyle": "Normal", "flat": False, "motion": {}}


def resolve_theme_path(spec_dir, theme):
    """A theme path is tried next to the spec first, then in the skill's references/.
    "default" (or a missing file) falls back to the skill's own references/theme.json."""
    skill_refs = Path(__file__).resolve().parent.parent / "references"
    for cand in (Path(spec_dir) / theme, skill_refs / theme, skill_refs / "theme.json"):
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"theme {theme!r} not found next to the spec or in {skill_refs}")


def set_style(theme: dict) -> None:
    STYLE["font"] = theme.get("font", "FredokaOne") if theme.get("font") in FONTS else "FredokaOne"
    STYLE["fontStyle"] = theme.get("fontStyle", "Normal")
    STYLE["flat"] = bool(theme.get("flat", False))
    STYLE["motion"] = dict(theme.get("motion") or {})


# MOTION. A theme's
# "motion" block - and a node's own "motion" to override it, or false to opt out -
# becomes ATTRIBUTES that references/UIController.client.lua plays:
#   hover: {scale, rotate (deg, clockwise), time (s), style (EasingStyle)}
#   press: {scale, time}            the pop on click; up returns to the hover state
#   open:  {style: "pop"|"instant", from (start scale), time}   on the ScreenGui
# The PNG cannot show motion, so these are the one part of a spec the preview
# does not prove; the controller is where they are verified, in a playtest.
def motion_attrs(spec) -> dict:
    m = STYLE["motion"]
    own = spec.get("motion")
    if own is False:
        return {}
    if isinstance(own, dict):
        m = {**m, **own}
    out = {}
    h, p = m.get("hover"), m.get("press")
    if h:
        out.update({"HoverScale": float(h.get("scale", 1)), "HoverRotate": float(h.get("rotate", 0)),
                    "HoverTime": float(h.get("time", 0.1)), "HoverStyle": str(h.get("style", "Quad"))})
    if p:
        out.update({"PressScale": float(p.get("scale", 1)), "PressTime": float(p.get("time", 0.07))})
    return out


def font_face(font=None) -> dict:
    _, fam, weight = FONTS[font if font in FONTS else STYLE["font"]]
    return {"Font": {"family": f"rbxasset://fonts/families/{fam}.json",
                     "weight": weight, "style": STYLE["fontStyle"]}}


_RESOLVED_KEEP: list = []


def measure_heights(root_spec, theme, size):
    # Keyed by id(): CLEAR it per build and KEEP the resolved tree alive until the next one. A caller that builds several
    # screens in one process (make_ui.py) left stale entries, and Python reuses the id of a freed dict, so a label could
    # read another screen's height: the same OWNED label came out capped at 24, 27, 43 and 576 px (a shop page,
    # measured).
    RESOLVED_H.clear()
    node = resolve(root_spec, (0, 0, size[0], size[1]), theme)
    _RESOLVED_KEEP[:] = [node, root_spec]
    for n in walk(node):
        RESOLVED_H[id(n.spec)] = n.rect[3]
SS = 2  # supersample factor: PIL's rounded_rectangle is aliased, so draw big


# --------------------------------------------------------------------------- colour

def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def shade(rgb, dv: float = -0.34, dh: float = 0.05, ds: float = 0.06):
    """Darken toward the shadow colour hand-tuned UI actually uses.

    NOT a lerp to black. The improve-UI guide darkens the face colour AND pushes
    the hue toward blue, which is why hand-tuned Roblox UI reads warmer than a
    programmatic Color3:Lerp(c, black). A green button gets a dark blue-green
    shadow, not a dark green one.
    """
    r, g, b = (c / 255 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h = (h + dh * (1 if h < 0.6 else -1)) % 1.0
    s = min(1.0, s + ds)
    v = max(0.0, v * (1 + dv))
    return tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, s, v))


def lighten(rgb, dv: float = 0.30):
    r, g, b = (c / 255 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return tuple(int(round(c * 255))
                 for c in colorsys.hsv_to_rgb(h, max(0.0, s - 0.10), min(1.0, v + dv)))


def resolve_colour(value, palette):
    """'green' | '#RRGGBB' | ['#top', '#bottom'] -> (top_rgb, bottom_rgb)."""
    if value is None:
        return None
    if isinstance(value, str):
        value = palette.get(value, value)
    if isinstance(value, str):
        base = hex_rgb(value)
        # flat styles (solid-colour tabs) have no top-light: the gradient
        # is emitted with two equal stops, so Studio and the PNG both draw solid
        return (base, base) if STYLE["flat"] else (lighten(base, 0.14), base)
    return hex_rgb(value[0]), hex_rgb(value[1])


# A PAINTABLE face is one a controller recolours at runtime by writing
# BackgroundColor3 (a slot that greys out when unaffordable). UIGradient.Color
# MULTIPLIES the object's colour, so a gradient baked from the design colour
# would tint every runtime colour toward the design one. A paintable face gets a
# NEUTRAL gradient instead - white at the top, PAINT_SHADE grey at the bottom -
# so whatever colour the controller writes shows true, top-lit.
PAINT_SHADE = 0.86


def face_colours(spec, palette):
    """(top, bottom) as the face will actually RENDER, for the PNG."""
    col = resolve_colour(spec.get("colour", "panel"), palette)
    if col and spec.get("paintable"):
        base = col[1]
        return base, tuple(int(round(c * PAINT_SHADE)) for c in base)
    return col


# --------------------------------------------------------------------------- layout

class Node:
    __slots__ = ("spec", "rect", "children", "depth_px")

    def __init__(self, spec, rect):
        self.spec = spec
        self.rect = rect          # (x, y, w, h) floats, screen pixels
        self.children: list[Node] = []


def udim2(v, parent_w, parent_h):
    sx, ox, sy, oy = v
    return sx * parent_w + ox, sy * parent_h + oy


def resolve(spec, parent_rect, theme) -> Node:
    px, py, pw, ph = parent_rect
    w, h = udim2(spec.get("size", [1, 0, 1, 0]), pw, ph)

    ar = spec.get("aspect")           # UIAspectRatioConstraint, dominant axis = height
    if ar:
        w = h * ar

    ox_, oy_ = udim2(spec.get("pos", [0, 0, 0, 0]), pw, ph)
    ax, ay = spec.get("anchor", [0, 0])
    node = Node(spec, (px + ox_ - ax * w, py + oy_ - ay * h, w, h))

    kids = spec.get("children") or []
    if not kids:
        return node

    pad = spec.get("padding", 0)
    bar = int(spec.get("scrollBar", 8)) if spec.get("scroll") and spec.get("scrollInset") else 0
    inner = (node.rect[0] + pad, node.rect[1] + pad,
             node.rect[2] - 2 * pad - bar, node.rect[3] - 2 * pad)

    lay = spec.get("layout")
    if not lay:
        for k in kids:
            node.children.append(resolve(k, inner, theme))
        return node

    gap = lay.get("gap", 8)
    if lay.get("type") == "grid":
        cw, ch = lay["cell"]
        # gap may be [x, y]: a grid of shadowed cells needs MORE vertical room
        # than horizontal (the 5px shadow falls below each cell), so one number
        # forces either touching rows or needlessly narrow cells.
        gx, gy = (gap if isinstance(gap, (list, tuple)) else (gap, gap))
        cols = lay.get("cols") or max(1, int((inner[2] + gx) // (cw + gx)))
        for i, k in enumerate(kids):
            cx = inner[0] + (i % cols) * (cw + gx)
            cy = inner[1] + (i // cols) * (ch + gy)
            node.children.append(resolve(k, (cx, cy, cw, ch), theme))
        return node

    # list
    horiz = lay.get("dir", "y") == "x"
    sizes = []
    for k in kids:
        sizes.append(udim2(k.get("size", [1, 0, 1, 0]), inner[2], inner[3]))
    total = sum(s[0] if horiz else s[1] for s in sizes) + gap * (len(kids) - 1)

    align = lay.get("align", "start")
    # vAlign (2026-10-08): for a VERTICAL list "align" is emitted as the
    # HorizontalAlignment (cross axis) but drawn here as the main axis, so the
    # two disagree whenever the content is shorter than the frame. A list that
    # sets vAlign gets the main axis from vAlign in BOTH halves, and a centred
    # cross axis in both (see _layout_instance). Opt-in so shipped screens keep
    # their emitted values.
    if not horiz and lay.get("vAlign"):
        align = lay["vAlign"]
    run = inner[0] if horiz else inner[1]
    if align == "center":
        run += ((inner[2] if horiz else inner[3]) - total) / 2
    elif align == "end":
        run += (inner[2] if horiz else inner[3]) - total

    # Cross-axis centring, because the emitted UIListLayout carries
    # VerticalAlignment=Center / HorizontalAlignment. Leaving children pinned to
    # the cross-axis start here would make the preview disagree with Studio on
    # every icon-plus-label row, which is most of a HUD.
    for k, (kw, kh) in zip(kids, sizes):
        if horiz:
            cell = (run, inner[1] + (inner[3] - kh) / 2, kw, kh)
        else:
            cell = (inner[0] + (inner[2] - kw) / 2, run, kw, kh)
        child = dict(k)
        child["pos"] = [0, 0, 0, 0]
        child["anchor"] = [0, 0]
        child["size"] = [0, kw, 0, kh]
        node.children.append(resolve(child, cell, theme))
        run += (kw if horiz else kh) + gap
    return node


def walk(node: Node):
    yield node
    for c in node.children:
        yield from walk(c)


# --------------------------------------------------------------------------- render

def load_font(size: int, font=None):
    ttf = FONTS[font if font in FONTS else STYLE["font"]][0]
    if STYLE["fontStyle"] == "Italic" and ttf.endswith("bd.ttf"):
        ttf = ttf.replace("bd.ttf", "bi.ttf")
    global _STUDIO_FONTS
    if _STUDIO_FONTS is None:
        _STUDIO_FONTS = _studio_font_dirs()
    for p in (FONT_DIR / ttf, Path("C:/Windows/Fonts") / ttf, *(d / ttf for d in _STUDIO_FONTS),
              FONT_DIR / "FredokaOne-Regular.ttf"):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


LINE_H = 1.08  # wrapped line pitch as a multiple of the font size (Fredoka, LineHeight 1)


def wrap_lines(draw, txt, font, avail_w, stroke):
    """Greedy word wrap, which is what TextWrapped does. One word wider than the
    box stays on its own line (Roblox breaks it; the fit loop then shrinks).

    HARD NEWLINES: a roster label written as
    table.concat(names, "\n") was measured as ONE paragraph, because split()
    eats the newline - so four short names packed onto two lines in the preview
    and text_fit passed a box Roblox needs twice as tall for. Each paragraph now
    wraps on its own, as TextWrapped does."""
    if "\n" in txt:
        out = []
        for para in txt.split("\n"):
            out += wrap_lines(draw, para, font, avail_w, stroke) if para.strip() else [""]
        return out or [""]
    lines, cur = [], ""
    for word in txt.split():
        trial = f"{cur} {word}".strip()
        bb = draw.textbbox((0, 0), trial, font=font, stroke_width=stroke)
        if cur and (bb[2] - bb[0]) > avail_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines or [""]


def fit_text_size(draw, txt, font_size, box, stroke, floor=6, wrap=False, font=None):
    """Largest size <= font_size at which `txt` fits `box`. Mirrors TextScaled.

    Returned rather than clamped in place so verify_ui can call it too and report
    HOW FAR a label had to shrink, which is the number that matters.

    `wrap` mirrors TextScaled + TextWrapped: the text may break onto several lines
    and the size is the largest at which the WRAPPED block fits. A long hint on one
    line shrinks to a smear; the same hint on two lines stays readable, and a label
    that ships TextWrapped must be measured the way Roblox will lay it out.
    """
    w, h = box
    avail_w = max(1, w - 2 * stroke)
    size = int(font_size)
    while size > floor:
        f = load_font(size, font)
        if wrap:
            lines = wrap_lines(draw, txt, f, avail_w, stroke)
            widest = max(draw.textbbox((0, 0), ln, font=f, stroke_width=stroke)[2]
                         - draw.textbbox((0, 0), ln, font=f, stroke_width=stroke)[0]
                         for ln in lines)
            tall = size * LINE_H * (len(lines) - 1) + (
                draw.textbbox((0, 0), "Ag", font=f, stroke_width=stroke)[3]
                - draw.textbbox((0, 0), "Ag", font=f, stroke_width=stroke)[1])
            if widest <= avail_w and tall <= h:
                break
        else:
            bb = draw.textbbox((0, 0), txt, font=f, stroke_width=stroke)
            if (bb[2] - bb[0]) <= avail_w and (bb[3] - bb[1]) <= h:
                break
        size -= 1
    return max(floor, size)


def _rad(r, d=0.0):
    """Grow or shrink a radius that may be one number or a per-corner tuple (TL, TR, BR, BL)."""
    if isinstance(r, tuple):
        return tuple(max(0.0, v + d) for v in r)
    return max(0.0, r + d)


def rounded(draw, box, r, fill=None, outline=None, width=0):
    x, y, w, h = box
    if fill is None and (outline is None or width < 0.5):
        return  # stroke 0 themes: PIL would still draw a 1px line
    if isinstance(r, tuple):
        # PER-CORNER RADII (UICorner TopLeftRadius etc., full release 2026-06-23). PIL's
        # rounded_rectangle takes one radius, so the shape is drawn as a mask: the
        # rectangle minus each corner square, plus that corner's quarter circle.
        _rounded_multi(draw, box, r, fill, outline, width)
        return
    r = max(0, min(r, w / 2, h / 2))
    draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=fill,
                           outline=outline if width >= 0.5 else None,
                           width=max(1, int(round(width))))


def _corner_mask(w, h, radii):
    w, h = max(1, int(w)), max(1, int(h))
    m = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(m)
    tl, tr, br, bl = (max(0, min(v, w / 2, h / 2)) for v in radii)
    for rr, (cx, cy), (sx, sy) in ((tl, (0, 0), (0, 0)), (tr, (w, 0), (w - 1, 0)),
                                   (br, (w, h), (w - 1, h - 1)), (bl, (0, h), (0, h - 1))):
        if rr < 1:
            continue
        x0 = 0 if cx == 0 else w - rr
        y0 = 0 if cy == 0 else h - rr
        d.rectangle([x0, y0, x0 + rr, y0 + rr], fill=0)
        ex = 0 if cx == 0 else w - 2 * rr
        ey = 0 if cy == 0 else h - 2 * rr
        d.ellipse([ex, ey, ex + 2 * rr, ey + 2 * rr], fill=255)
        # the ellipse spills into the neighbouring edges; trim it back to the corner square
        if cx == 0:
            d.rectangle([rr, y0, ex + 2 * rr, y0 + rr], fill=255)
        else:
            d.rectangle([ex, y0, w - rr, y0 + rr], fill=255)
        if cy == 0:
            d.rectangle([x0, rr, x0 + rr, ey + 2 * rr], fill=255)
        else:
            d.rectangle([x0, ey, x0 + rr, h - rr], fill=255)
    return m


def _rounded_multi(draw, box, radii, fill, outline, width):
    x, y, w, h = box
    img = draw._image
    outer = _corner_mask(w + 1, h + 1, radii)
    def _paste(colour, mask):
        if img.mode == "L":  # drawing into a mask: the colour is a grey level
            img.paste(colour if isinstance(colour, int) else colour[0], (int(x), int(y)), mask)
            return
        col = (colour,) * 3 if isinstance(colour, int) else tuple(colour)
        if len(col) == 4:
            mask = mask.point(lambda v, a=col[3]: int(v * a / 255))
        img.paste(Image.new("RGB", mask.size, col[:3]), (int(x), int(y)), mask)

    if fill is not None:
        _paste(fill, outer)
    if outline is not None and width >= 0.5:
        t = max(1, int(round(width)))
        inner = _corner_mask(max(1, w + 1 - 2 * t), max(1, h + 1 - 2 * t), _rad(radii, -t))
        ring = outer.copy()
        ring.paste(0, (t, t), inner)
        _paste(outline, ring)


def _inner_shadow(img, box, r, well, palette):
    """UIShadow with Inset = true: shadow drawn INSIDE the face, offset down, blurred."""
    x, y, w, h = box
    W, H = int(w), int(h)
    if W <= 2 or H <= 2:
        return
    well = well if isinstance(well, dict) else {}
    off = float(well.get("offset", 4)) * SS
    blur = float(well.get("blur", 8)) * SS
    alpha = 1 - float(well.get("alpha", 0.45))
    colour = resolve_colour(well.get("colour", "#000000"), palette)[1]
    shape = Image.new("L", (W, H), 0)
    rounded(ImageDraw.Draw(shape), (0, 0, W - 1, H - 1), r, fill=255)
    pad = int(blur * 2 + abs(off) + 4)
    big = Image.new("L", (W + 2 * pad, H + 2 * pad), 255)
    big.paste(0, (pad, pad + int(off)), shape)  # the hole, shifted down: shadow lands on the top inner edge
    if blur > 0:
        big = big.filter(ImageFilter.GaussianBlur(blur / 2))
    sh = big.crop((pad, pad, pad + W, pad + H))
    sh = Image.composite(sh, Image.new("L", (W, H), 0), shape).point(lambda v, a=alpha: int(v * a))
    layer = Image.new("RGBA", (W, H), colour + (0,))
    layer.putalpha(sh)
    img.alpha_composite(layer, (int(x), int(y)))


def _rim(draw, box, r, col, spec, theme, stroke):
    """Inner rim: a second UIStroke, BorderStrokePosition = Inner, in a lighter tint of the face.

    The renderer draws the theme's dark stroke inside the box (the PNG approximation of Roblox's
    outside stroke), so the rim is drawn just inside that."""
    rim = spec.get("rim", theme.get("rim"))
    if not rim:
        return
    rim = rim if isinstance(rim, dict) else {}
    t = float(rim.get("thickness", 3)) * SS
    colour = hex_rgb(rim["colour"]) if rim.get("colour") else lighten(col[0], float(rim.get("lighten", 0.30)))
    x, y, w, h = box
    rounded(draw, (x + stroke, y + stroke, w - 2 * stroke, h - 2 * stroke), _rad(r, -stroke),
            outline=colour, width=t)


def glow_gradient(size, centre_rgb, edge_rgb, glow):
    """UIGradient Type = Elliptical (full release 2026-10-29): the light colour at the centre fading
    to the dark one at the edge, stretched to the element's aspect ("radial" uses the short side, so
    a wide element reaches the dark colour before its ends)."""
    w, h = int(size[0]), int(size[1])
    g = glow if isinstance(glow, dict) else {}
    kind = g.get("type", "elliptical")
    cx, cy = g.get("centre", [0.5, 0.5])
    scale = float(g.get("scale", 1.0))
    import numpy as _np
    ys, xs = _np.mgrid[0:h, 0:w].astype("float32")
    if kind == "radial":
        rad = 0.5 * min(w, h) * scale
        t = _np.sqrt((xs - cx * w) ** 2 + (ys - cy * h) ** 2) / max(1.0, rad)
    else:
        t = _np.sqrt(((xs - cx * w) / max(1.0, 0.5 * w * scale)) ** 2 + ((ys - cy * h) / max(1.0, 0.5 * h * scale)) ** 2)
    t = _np.clip(t, 0, 1)[..., None]
    a = _np.array(centre_rgb, "float32")[None, None, :]
    b = _np.array(edge_rgb, "float32")[None, None, :]
    return Image.fromarray((a + (b - a) * t).round().astype("uint8"), "RGB")


def face_fill(spec, size, col):
    if spec.get("glow"):
        return glow_gradient(size, col[0], col[1], spec["glow"])
    return v_gradient(size, *col)


def v_gradient(size, top, bottom):
    w, h = max(1, int(size[0])), max(1, int(size[1]))
    g = Image.new("RGB", (1, h))
    px = g.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(round(top[i] + (bottom[i] - top[i]) * t)) for i in range(3))
    return g.resize((w, h))


def _pattern(img, s, box, r, palette, surface_alpha=0.0):
    """The texture layer (patterns.py): tinted, faded, clipped to the face.

    Spec: "pattern": {"name": "clouds", "colour": "#FFFFFF", "opacity": 0.2,
                      "tile": 128, "fade": "right"}
    Emitted as an ImageLabel with the SAME numbers, so the PNG and the model agree.
    """
    p = s.get("pattern")
    if not p:
        return
    x, y, w, h = box
    W, H = int(w), int(h)
    if W <= 0 or H <= 0:
        return
    t = _patterns.tile(p["name"])
    if p["name"] in _patterns.STRETCH:
        layer = t.resize((W, H), Image.LANCZOS)
    else:
        ts = max(4, int(p.get("tile", 128) * SS))
        tt = t.resize((ts, ts), Image.LANCZOS)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for yy in range(0, H, ts):
            for xx in range(0, W, ts):
                layer.alpha_composite(tt, (xx, yy))
    colour = resolve_colour(p.get("colour", "#FFFFFF"), palette)[1]
    tint = Image.new("RGBA", (W, H), colour + (255,))
    alpha = layer.getchannel("A").point(lambda v, o=float(p.get("opacity", 0.2)): int(v * o))
    fade = p.get("fade", "none")
    if fade != "none":
        ramp = Image.linear_gradient("L").rotate({"right": 90, "left": -90, "down": 180, "up": 0}[fade])
        alpha = Image.composite(alpha, Image.new("L", (W, H), 0), ramp.resize((W, H)))
    mask = Image.new("L", (W, H), 0)
    rounded(ImageDraw.Draw(mask), (0, 0, w - 1, h - 1), r, fill=255)
    if surface_alpha > 0:
        mask = mask.point(lambda v, a=surface_alpha: int(v * (1 - a)))
    alpha = Image.composite(alpha, Image.new("L", (W, H), 0), mask)
    tint.putalpha(alpha)
    img.alpha_composite(tint, (int(x), int(y)))


# --------------------------------------------------------------------------- 9-slice
#
# 9-SLICE (added 2026-12-01). One small frame image stretched to any size with
# its corners intact: ImageLabel.ScaleType = Slice, SliceCenter = the centre
# region as a Rect IN PIXELS OF THE SOURCE IMAGE (min corner, max corner - not
# insets), SliceScale = a multiplier on the corner/edge size. Spec:
#
#   "slice": {"image": "frame_glass" | "frames/glass.png",
#             "center": [x0, y0, x1, y1],   # exactly Rect.new(x0, y0, x1, y1)
#             "scale": 1.0}                 # SliceScale, default 1
#
# on an `icon` (the image itself is sliced) or on a `panel`/`button` (the face IS
# the sliced image, replacing the drawn depth stack). The node's "colour" is the
# ImageColor3 tint (default white = the art untouched) and "alpha" its
# ImageTransparency. nine_slice() below draws it the way Roblox does, so the PNG
# and the .model.json describe the same pixels. Rules from the Roblox docs, see
# SKILL.md "9-slice frames": corners are not scaled, top/bottom edges scale
# horizontally only, left/right edges vertically only, the centre both ways.

def slice_image_name(spec) -> str | None:
    """The icon NAME a sliced node's image goes by: the key in --icons, in
    icons.json and in the IconName attribute. A path's file stem is its name."""
    sl = spec.get("slice") or {}
    img = sl.get("image") or spec.get("icon")
    if not img:
        return None
    return Path(img).stem if ("/" in img or "\\" in img or img.lower().endswith(".png")) else img


def slice_source(spec, icons) -> Path | None:
    """The PNG file a sliced node draws from: a path (relative to the spec file)
    or an icon name looked up in --icons. None when it cannot be found."""
    sl = spec.get("slice") or {}
    img = sl.get("image") or spec.get("icon")
    if not img:
        return None
    if "/" in img or "\\" in img or img.lower().endswith(".png"):
        p = Path(img)
        if not p.is_absolute() and SPEC_DIR is not None:
            p = SPEC_DIR / p
        return p if p.exists() else None
    p = (icons or {}).get(img)
    return Path(p) if p else None


def slice_center(spec) -> tuple[float, float, float, float]:
    c = (spec.get("slice") or {}).get("center")
    if not c or len(c) != 4:
        raise ValueError(f"{spec.get('name', 'slice')}: slice.center must be [x0, y0, x1, y1] in source pixels")
    return tuple(float(v) for v in c)  # type: ignore[return-value]


def _slice_bands(n_start, n_mid, n_end, dest):
    """One axis of a 9-slice. n_* are the NATURAL sizes (source px x SliceScale)
    of the start corner, middle and end corner; dest is the element's length.

    Returns, per band, (render_len, dest_len, crop_offset): the band is resized to
    render_len along this axis, then a window of dest_len is kept from
    crop_offset. Corners always render at their natural size. The middle
    stretches when there is room and is CROPPED when there is not - Roblox staff,
    DevForum 2022-11-28: Slice "doesn't squash any of the 9 image sections if they
    are sized smaller than the source image, it crops instead".

    SMALLER THAN BOTH CORNERS (dest < start + end) is NOT documented anywhere.
    Modelled here as each corner keeping its OUTER part, split in proportion to
    the corner sizes; verify_ui's slice_small check fails it, so it never ships
    on the strength of this guess."""
    if n_start + n_end > dest:
        total = n_start + n_end
        a = int(round(dest * n_start / total)) if total else 0
        c = dest - a
        return [(n_start, a, 0), (n_mid, 0, 0), (n_end, c, n_end - c)]
    m = dest - n_start - n_end
    return [(n_start, n_start, 0), (max(m, n_mid), m, 0), (n_end, n_end, 0)]


def nine_slice(src: Image.Image, center, size, scale: float = 1.0) -> Image.Image:
    """Draw `src` 9-sliced into a `size` box, as ImageLabel.ScaleType Slice does.

    center = (x0, y0, x1, y1): SliceCenter, the centre region's min and max
    corners in source pixels. scale = SliceScale (corners and edge thickness are
    source px x scale). The renderer passes scale x SS because it draws
    supersampled; the result is then downsampled with the rest of the page."""
    src = src.convert("RGBA")
    W, H = src.size
    x0, y0, x1, y1 = (int(round(v)) for v in center)
    w, h = max(0, int(round(size[0]))), max(0, int(round(size[1])))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if w == 0 or h == 0:
        return out
    sx, sy = [0, x0, x1, W], [0, y0, y1, H]

    def nat(edges, i):
        return max(0, int(round((edges[i + 1] - edges[i]) * scale)))
    cols = _slice_bands(nat(sx, 0), nat(sx, 1), nat(sx, 2), w)
    rows = _slice_bands(nat(sy, 0), nat(sy, 1), nat(sy, 2), h)
    dy = 0
    for j, (rh, dh, oy) in enumerate(rows):
        dx = 0
        for i, (rw, dw, ox) in enumerate(cols):
            box = (sx[i], sy[j], sx[i + 1], sy[j + 1])
            if dw > 0 and dh > 0 and box[2] > box[0] and box[3] > box[1] and rw > 0 and rh > 0:
                cell = src.crop(box)
                if cell.size != (rw, rh):
                    cell = cell.resize((rw, rh), Image.BILINEAR)
                out.paste(cell.crop((ox, oy, ox + dw, oy + dh)), (dx, dy))
            dx += dw
        dy += dh
    return out


def tint_image(im: Image.Image, rgb, alpha: float = 0.0) -> Image.Image:
    """ImageColor3 multiplies the image's colour; ImageTransparency fades it."""
    r, g, b, a = im.split()
    r = r.point(lambda v, k=rgb[0] / 255: int(round(v * k)))
    g = g.point(lambda v, k=rgb[1] / 255: int(round(v * k)))
    b = b.point(lambda v, k=rgb[2] / 255: int(round(v * k)))
    if alpha > 0:
        a = a.point(lambda v, k=1 - alpha: int(round(v * k)))
    return Image.merge("RGBA", (r, g, b, a))


def _sliced(img, s, box, palette, icons):
    x, y, w, h = box
    p = slice_source(s, icons)
    if not p or w <= 0 or h <= 0:
        return  # missing art renders as nothing, as in Roblox; verify_ui fails it
    layer = nine_slice(Image.open(p), slice_center(s), (w, h),
                       float((s.get("slice") or {}).get("scale", 1.0)) * SS)
    tint = resolve_colour(s.get("colour", "#FFFFFF"), palette)[1]
    img.alpha_composite(tint_image(layer, tint, float(s.get("alpha", 0.0))), (int(round(x)), int(round(y))))


def slice_props(spec, palette) -> dict:
    """The ImageLabel properties of a sliced image, shared by `icon` and by the
    face of a sliced `panel`/`button`. Enum as a bare string (Rojo's dialect);
    qualify_enums turns it into Enum.ScaleType.Slice for the Luau builder."""
    sl = spec["slice"]
    st = spec.get("scaleType")
    if st and st != "Slice":
        raise ValueError(f"{spec.get('name', 'slice')}: scaleType {st!r} contradicts the slice block")
    x0, y0, x1, y1 = slice_center(spec)
    name = slice_image_name(spec)
    asset = ICON_IDS.get(name)
    props = {"BackgroundTransparency": 1, "ScaleType": "Slice",
             "SliceCenter": {"Rect": [[x0, y0], [x1, y1]]},
             "SliceScale": float(sl.get("scale", 1.0)),
             "Image": f"rbxassetid://{asset}" if asset else "",
             "ImageColor3": col3(resolve_colour(spec.get("colour", "#FFFFFF"), palette)[1])}
    if spec.get("alpha"):
        props["ImageTransparency"] = float(spec["alpha"])
    return props


def slice_attrs(spec) -> dict:
    """Same contract as an icon: IconName always, PendingIcon cleared once known."""
    name = slice_image_name(spec)
    return {"PendingIcon": "" if ICON_IDS.get(name) else name, "IconName": name}


def draw_node(img, draw, node, theme, palette, icons):
    s = node.spec
    kind = s.get("type", "frame")
    x, y, w, h = (v * SS for v in node.rect)
    if w <= 0 or h <= 0:
        return

    stroke = theme["stroke"] * SS
    corner = s.get("corner", theme["corner"])
    r = corner * min(w, h) if corner <= 1 else corner * SS
    if s.get("corners"):  # per-corner px radii [TL, TR, BR, BL]
        r = tuple(float(c) * SS for c in s["corners"])
    dark = hex_rgb(theme["outline"])

    if kind == "label":
        _text(img, draw, s, (x, y, w, h), theme, palette)
        return
    if kind == "input":
        # A TextBox ships EMPTY, so the mockup shows what the player sees first:
        # the placeholder, in its placeholder colour. Same text path as a label.
        ph = {**s, "text": s.get("placeholder", ""),
              "textColour": s.get("placeholderColour", "#9AA3B5")}
        if s.get("wrap"):
            # a multi-line box ships a FIXED TextSize (see to_instances), so draw the
            # placeholder at that size, top-left, not scaled to the box height
            size = int(s.get("textSize", 24) * SS)
            font = load_font(size)
            colour = resolve_colour(ph["textColour"], palette)[1]
            pad = 8 * SS
            for i, ln in enumerate(wrap_lines(draw, ph["text"], font, max(1, w - 2 * pad), 0)):
                draw.text((x + pad, y + pad + i * size * LINE_H), ln, font=font, fill=colour)
            return
        _text(img, draw, ph, (x, y, w, h), theme, palette)
        return
    if s.get("slice") and kind in ("icon", "panel", "button"):
        # A sliced surface is the ART: no drawn shadow, gradient or stroke, in the
        # PNG exactly as in the emitted tree (to_instances skips them too).
        _sliced(img, s, (x, y, w, h), palette, icons)
        if kind == "button" and str(s.get("text", "")):
            _text(img, draw, {**s, "align": "center"}, (x, y, w, h), theme, palette)
        return
    if kind == "icon":
        _icon(img, s, (x, y, w, h), icons, palette)
        return
    if kind == "frame" and s.get("ring"):
        rg = s["ring"]
        t = rg.get("thickness", 4) * SS
        rc = resolve_colour(rg.get("colour", "#FFFFFF"), palette)[1]
        a = int(255 * (1 - float(rg.get("alpha", 0))))
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        # ring "corner" (px, 2026-10-09): a rounded-rect selection ring instead of
        # the default circle; the emitter writes the matching UICorner offset.
        if rg.get("corner") is not None:
            ImageDraw.Draw(layer).rounded_rectangle(
                [x - t, y - t, x + w + t, y + h + t], radius=rg["corner"] * SS + t,
                outline=rc + (a,), width=max(1, int(t)))
        else:
            ImageDraw.Draw(layer).ellipse([x - t, y - t, x + w + t, y + h + t],
                                          outline=rc + (a,), width=max(1, int(t)))
        img.alpha_composite(layer)
        return
    if kind == "frame":
        col = resolve_colour(s.get("colour"), palette)
        if col and not s.get("transparent"):
            face = face_fill(s, (w, h), col)
            mask = Image.new("L", (int(w), int(h)), 0)
            rounded(ImageDraw.Draw(mask), (0, 0, w - 1, h - 1), r, fill=255)
            # `alpha` is BackgroundTransparency, 0 opaque to 1 invisible. Added
            # for the one case a boolean `transparent` cannot express: a modal
            # SCRIM, which has to dim the 3D world without hiding it. Emitted as
            # the real property, so the PNG and the .model.json still agree.
            a = float(s.get("alpha", 0.0))
            if a > 0:
                mask = mask.point(lambda v, a=a: int(v * (1 - a)))
            img.paste(face, (int(x), int(y)), mask)
            _pattern(img, s, (x, y, w, h), r, palette, a)
            if s.get("well"):
                _inner_shadow(img, (x, y, w, h), r, s["well"], palette)
            if s.get("outline", True):
                rounded(draw, (x, y, w, h), r, outline=hex_rgb(s.get("outlineColour", theme["outline"])), width=stroke)
            _rim(draw, (x, y, w, h), r, col, s, theme, stroke if s.get("outline", True) else 0)
        return

    # panel / button / pill: the depth stack
    col = face_colours(s, palette)
    off = s.get("depth", theme["shadowOffset"]) * SS
    sh = shade(resolve_colour(s.get("colour", "panel"), palette)[1])

    if off:
        # the solid shadow, as the instance builds it: the face's outer outline in
        # the outline colour, dropped `off` (2026-10-17)
        rounded(draw, (x - stroke, y + off - stroke, w + 2 * stroke, h + 2 * stroke), _rad(r, stroke),
                fill=dark)

    face = face_fill(s, (w, h), col)
    mask = Image.new("L", (int(w), int(h)), 0)
    rounded(ImageDraw.Draw(mask), (0, 0, w - 1, h - 1), r, fill=255)
    a = float(s.get("alpha", 0.0))  # translucent panels
    if a > 0:
        mask = mask.point(lambda v, a=a: int(v * (1 - a)))
    img.alpha_composite(Image.composite(face.convert("RGBA"), Image.new("RGBA", face.size, (0, 0, 0, 0)), mask),
                        (int(x), int(y)))
    _pattern(img, s, (x, y, w, h), r, palette, a)
    if s.get("well"):
        _inner_shadow(img, (x, y, w, h), r, s["well"], palette)
    # "outline": False drops the panel's stroke; "outlineAlpha" (0..1, the
    # UIStroke Transparency) fades it, for a faint floating card that should
    # not read as a hard box (a floating catch card).
    oa = float(s.get("outlineAlpha", 0.0))
    oc = hex_rgb(s.get("outlineColour", theme["outline"]))
    if s.get("outline", True) and oa <= 0:
        rounded(draw, (x, y, w, h), r, outline=oc, width=stroke)
    elif s.get("outline", True) and oa < 1:
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        rounded(ImageDraw.Draw(layer), (x, y, w, h), r, outline=(*oc, int(255 * (1 - oa))), width=stroke)
        img.alpha_composite(layer)

    _rim(draw, (x, y, w, h), r, col, s, theme, stroke if s.get("outline", True) else 0)

    if s.get("highlight", theme.get("highlight", False)):
        inset = stroke * 1.6
        rounded(draw, (x + inset, y + inset, w - 2 * inset, h - 2 * inset),
                _rad(r, -inset), outline=lighten(col[0], 0.34), width=max(1, stroke // 2))

    # The button's own label, drawn ON the depth stack. The emitter grew a
    # matching TextLabel at the same time; if only one of the two had been fixed
    # the preview would once again disagree with what ships, which is the single
    # thing this file exists to prevent.
    if kind == "button" and str(s.get("text", "")):
        _text(img, draw, {**s, "align": "center"}, (x, y, w, h), theme, palette)


def _icon(img, s, box, icons, palette=None):
    x, y, w, h = box
    name = s["icon"]
    p = icons.get(name)
    if not p:
        return
    def _open(path):
        im = Image.open(path).convert("RGBA")
        if s.get("tint") or s.get("alpha"):  # ImageColor3 / ImageTransparency, as emitted
            rgb = resolve_colour(s.get("tint", "#FFFFFF"), palette or {})[1]
            im = tint_image(im, rgb, float(s.get("alpha", 0) or 0))
        return im
    if s.get("scaleType") == "Stretch":
        # a picture (a scene behind other elements), not an icon: it fills its box (2026-11-27, the advent calendar)
        if w > 0 and h > 0:
            img.alpha_composite(_open(p).resize((int(w), int(h)), Image.LANCZOS), (int(x), int(y)))
        return
    if min(w, h) <= 0:
        return
    # ScaleType Fit, as the emitted ImageLabel does: keep the image's aspect inside the box. Until 2026-12-03 this
    # resized to a min(w, h) SQUARE, which squashed any non-square art (a 2.4:1 banner drew as a square) while the
    # game showed it at its true shape - the preview and Studio disagreed on every wide or tall picture.
    src = _open(p)
    k = min(w / src.width, h / src.height)
    iw, ih = max(1, int(src.width * k)), max(1, int(src.height * k))
    im = src.resize((iw, ih), Image.LANCZOS)
    ox, oy = int(x + (w - iw) / 2), int(y + (h - ih) / 2)
    if s.get("shadow", True):
        # The generated icon deliberately carries NO drop shadow, so it is added
        # here, once, with one light direction for the whole screen.
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").point(lambda a: int(a * 0.34)))
        img.alpha_composite(sh, (ox, int(oy + min(iw, ih) * 0.05)))
    img.alpha_composite(im, (ox, oy))


def _text(img, draw, s, box, theme, palette):
    x, y, w, h = box
    txt = str(s.get("text", ""))
    if not txt:
        return
    ts = s.get("textShadow")
    if ts:
        # UIShadow Mode = Text (full release 2026-11-05): a copy of the glyphs, offset, under the text.
        # UNVERIFIED in Studio: whether the shadow follows the text STROKE or only the glyphs. The
        # preview assumes the stroked outline, which is what hard-shadow UI guides draw.
        ts = ts if isinstance(ts, dict) else {}
        ox, oy = ts.get("offset", [0, 3])
        hexc = ts.get("colour", "#000000")
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        _text(layer, ImageDraw.Draw(layer), {**s, "textShadow": None, "textColour": hexc, "textStrokeColour": None},
              (x + ox * SS, y + oy * SS, w, h), {**theme, "textOutline": hexc}, palette)
        if float(ts.get("blur", 0)) > 0:
            layer = layer.filter(ImageFilter.GaussianBlur(float(ts["blur"]) * SS / 2))
        a = 1 - float(ts.get("alpha", 0))
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v, a=a: int(v * a)))
        img.alpha_composite(layer)
    size = int(h * s.get("textScale", 0.62))
    if size < 6:
        return
    font = load_font(size, s.get("font"))
    colour = resolve_colour(s.get("textColour", "#FFFFFF"), palette)[1]

    # Stroke thickness is EXPLICIT in the spec, never derived from the rendered
    # glyph size. Roblox sets UIStroke.Thickness in pixels while TextScaled
    # changes the glyph size at runtime, so any derivation here would be a number
    # the .model.json cannot reproduce. 0 means no stroke, which is the right
    # answer for small dark text on a light panel - the theme's 4 is a heading
    # value and it turns 24px body text to mud.
    sw = int(round(s.get("textStroke", theme["textStroke"]) * SS))

    if s.get("wrap"):
        size = fit_text_size(draw, txt, font_size=size, box=(w, h), stroke=sw, wrap=True, font=s.get("font"))
        font = load_font(size, s.get("font"))
        lines = wrap_lines(draw, txt, font, max(1, w - 2 * sw), sw)
        ref = draw.textbbox((0, 0), "Ag", font=font, stroke_width=sw)
        block = size * LINE_H * (len(lines) - 1) + (ref[3] - ref[1])
        top = y + (h - block) / 2 - ref[1]
        align = s.get("align", "center")
        for i, ln in enumerate(lines):
            bb = draw.textbbox((0, 0), ln, font=font, stroke_width=sw)
            tw = bb[2] - bb[0]
            tx = {"center": x + (w - tw) / 2, "left": x, "right": x + w - tw}[align]
            draw.text((tx - bb[0], top + i * size * LINE_H), ln, font=font, fill=colour,
                      stroke_width=sw, stroke_fill=hex_rgb(text_stroke_hex(s, theme, palette)))
        return

    # SHRINK TO FIT, because that is what TextScaled does.
    #
    # Drawing at height*textScale regardless of WIDTH let the PNG show text
    # spilling out of a box that Roblox would silently have shrunk - the preview
    # was pessimistic where Studio was fine, and it hid the real problem, which is
    # not overflow but ILLEGIBILITY: TextScaled will happily shrink to unreadable
    # rather than overflow. verify_ui's text_fit check measures that shrink and
    # fails when it goes too far.
    size = fit_text_size(draw, txt, font_size=size, box=(w, h), stroke=sw, font=s.get("font"))
    font = load_font(size, s.get("font"))

    # Centre on the INK, not the em box. Fredoka's ascent leaves a large gap above
    # the caps, so centring on the nominal size lifts every label off centre and
    # clips the tall glyphs.
    bbox = draw.textbbox((0, 0), txt, font=font, stroke_width=sw)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    align = s.get("align", "center")
    tx = {"center": x + (w - tw) / 2, "left": x, "right": x + w - tw}[align]
    draw.text((tx - bbox[0], y + (h - th) / 2 - bbox[1]), txt, font=font,
              fill=colour, stroke_width=sw, stroke_fill=hex_rgb(text_stroke_hex(s, theme, palette)))


def render(root: Node, theme, palette, icons, size) -> Image.Image:
    w, h = int(size[0] * SS), int(size[1] * SS)
    bd = theme.get("backdrop", "#7FB2E5")
    if theme.get("backdropImage"):
        # PREVIEW ONLY: a screenshot of your game world, so the UI is
        # judged over the world it has to sit on. Never emitted - a ScreenGui has
        # no backdrop; the 3D world is behind it.
        img = Image.open(theme["backdropImage"]).convert("RGBA").resize((w, h), Image.LANCZOS)
    elif isinstance(bd, list):
        img = v_gradient((w, h), hex_rgb(bd[0]), hex_rgb(bd[1])).convert("RGBA")
    else:
        img = Image.new("RGBA", (w, h), hex_rgb(bd) + (255,))
    draw = ImageDraw.Draw(img)

    # Painter's order follows the TREE. z only reorders SIBLINGS. Sorting every
    # node by a flat z instead puts a z=0 child behind its own z=5 parent, which
    # renders as the child silently vanishing - and the .model.json, where ZIndex
    # is genuinely global under Sibling behaviour, would then disagree with the
    # preview. Keeping z sibling-local is what keeps the two consistent.
    # ROTATION IS RENDERED HERE AND EMITTED IN to_instances, IN THE SAME CHANGE.
    # Added 2026-09-09 for the held-trigger cast HUD, whose panels sit on an arc.
    # Before this, `rotation` was a key verify_ui knew about (it checks the
    # ClipsDescendants trap) and ui_build silently DROPPED - so a spec asking for
    # an arc produced a flat row in the PNG *and* a flat row in the .model.json.
    # The two agreed, which is exactly why it would have shipped: the preview
    # cannot flag a value neither half of the pipeline implements.
    #
    # A rotated node takes its whole subtree with it, which is Roblox's own
    # behaviour, so the subtree is painted to its own transparent layer and the
    # layer is rotated about the node's centre. PIL rotates counter-clockwise and
    # Roblox's Rotation is clockwise, hence the negation.
    def paint(n, target, tdraw):
        if n.spec.get("type") != "root":
            draw_node(target, tdraw, n, theme, palette, icons)
        for c in sorted(n.children, key=lambda k: k.spec.get("z", 0)):
            rot = float(c.spec.get("rotation", 0) or 0)
            if c.spec.get("scroll") and not rot:
                layer = Image.new("RGBA", target.size, (0, 0, 0, 0))
                paint(c, layer, ImageDraw.Draw(layer))
                m = Image.new("L", target.size, 0)
                cx0, cy0, cw0, ch0 = (v * SS for v in c.rect)
                ImageDraw.Draw(m).rectangle([cx0, cy0, cx0 + cw0, cy0 + ch0], fill=255)
                target.alpha_composite(Image.composite(layer, Image.new("RGBA", target.size, (0, 0, 0, 0)), m))
                # The bar (2026-10-08): Roblox draws the thumb at the right edge,
                # scrolled to the top, its length = window / canvas. Before this
                # the mockup showed no bar at all, so "is the list scrollable?"
                # could not be judged from the PNG.
                bar = int(c.spec.get("scrollBar", 8))
                pad = c.spec.get("padding", 0)
                bottoms = [k.rect[1] + k.rect[3] for k in c.children]
                content = (max(bottoms) - c.rect[1] + pad) if bottoms else 0
                if bar and content > c.rect[3] + 0.5:
                    th = c.rect[3] * c.rect[3] / content
                    col = resolve_colour(c.spec.get("scrollBarColour", "#FFFFFF"), palette)[1]
                    x1 = (c.rect[0] + c.rect[2]) * SS
                    tdraw.rectangle([x1 - bar * SS, cy0, x1, cy0 + th * SS],
                                    fill=tuple(int(v) for v in col) + (255,))
                continue
            if not rot:
                paint(c, target, tdraw)
                continue
            layer = Image.new("RGBA", target.size, (0, 0, 0, 0))
            paint(c, layer, ImageDraw.Draw(layer))
            cx = (c.rect[0] + c.rect[2] / 2) * SS
            cy = (c.rect[1] + c.rect[3] / 2) * SS
            target.alpha_composite(
                layer.rotate(-rot, resample=Image.BICUBIC, center=(cx, cy)))

    paint(root, img, draw)
    return img.resize((int(size[0]), int(size[1])), Image.LANCZOS)


# --------------------------------------------------------------------------- roblox

def udim2_tag(v):
    sx, ox, sy, oy = v
    return {"UDim2": [[sx, int(round(ox))], [sy, int(round(oy))]]}


def col3(rgb):
    return {"Color3": [round(c / 255, 4) for c in rgb]}


def instance(name, cls, props=None, children=None, attributes=None):
    n = {"className": cls}
    if name:
        n["name"] = name
    if props:
        n["properties"] = props
    if attributes:
        n["attributes"] = attributes
    if children:
        n["children"] = children
    return n


def to_instances(spec, theme, palette, counter=None):
    """Spec node -> Rojo .model.json nodes, plus the node's own custom attributes (2026-12-03): any spec key
    "attrs": {Name: value} lands on the node's top instance in the model AND the Luau builder (e.g. a ViewportFrame's
    ViewModel/ViewPose for references/ViewportArt.client.lua, or a tab's ScrollTo)."""
    out = _to_instances(spec, theme, palette, counter)
    if spec.get("attrs") and out:
        out[0].setdefault("attributes", {}).update(spec["attrs"])
    return out


def _to_instances(spec, theme, palette, counter=None):
    """Spec node -> a list of Rojo .model.json nodes.

    One spec element can become several instances: the depth stack is a Shadow
    frame, a Face frame and a Highlight frame, which is exactly what a person
    builds by hand in Studio.
    """
    counter = counter if counter is not None else [0]
    kind = spec.get("type", "frame")
    counter[0] += 1
    name = spec.get("name") or f"{kind.capitalize()}{counter[0]}"
    size, pos = spec.get("size", [1, 0, 1, 0]), spec.get("pos", [0, 0, 0, 0])
    anchor = spec.get("anchor", [0, 0])
    z = spec.get("z", 0)

    base = {"Size": udim2_tag(size), "Position": udim2_tag(pos),
            "AnchorPoint": {"Vector2": anchor}, "ZIndex": z}

    # The emitter half of the rotation change described in render(). Only
    # written when non-zero, so every existing spec stays byte-identical.
    if float(spec.get("rotation", 0) or 0):
        base["Rotation"] = float(spec["rotation"])

    # `visible: false` ships an element hidden. Only emitted when explicitly
    # asked for, so every existing spec is byte-identical to before.
    #
    # Added 2026-08-31: a result banner had no way to ship hidden, so it appeared
    # for the quarter-second before the first state push reached the controller
    # and hid it. The PNG renderer keeps drawing it on purpose - a mockup exists
    # to show you the element, and a hidden one you cannot see is not a preview.
    # That is the one place the "same tree" guarantee is deliberately relaxed.
    if spec.get("visible") is False:
        base["Visible"] = False

    kids = []
    for order, k in enumerate(spec.get("children") or []):
        # PREVIEW-ONLY (2026-10-07): a mockup-only clone of a Template row, so a
        # list the code fills at runtime is judged FULL in the PNG and by verify_ui
        # while the model ships only the hidden Template. Declared per node, like
        # "samples": measured and drawn, never shipped.
        if k.get("previewOnly"):
            continue
        made = to_instances(k, theme, palette, counter)
        # LAYOUTORDER IS NOT OPTIONAL under a UIListLayout or UIGridLayout.
        # SortOrder is LayoutOrder and every child defaulted to 0, so Roblox was
        # free to order them however it liked - the shop grid came back as
        # Tomato, Wheat, Carrot, Pumpkin against a spec that says Wheat, Carrot,
        # Tomato, Pumpkin. The PNG renderer walks the children in spec order and
        # therefore never showed it: another case where the two agreed on every
        # value and disagreed on arrangement.
        if made and spec.get("layout"):
            made[0].setdefault("properties", {})["LayoutOrder"] = order
        kids.extend(made)

    if spec.get("layout"):
        kids.insert(0, _layout_instance(spec["layout"]))
    if spec.get("padding"):
        p = {"UDim": [0, int(spec["padding"])]}
        kids.insert(0, instance("Padding", "UIPadding", {
            "PaddingTop": p, "PaddingBottom": p, "PaddingLeft": p, "PaddingRight": p}))
    depth_stack = kind in ("panel", "button")
    if spec.get("aspect") and not depth_stack:
        kids.insert(0, instance("Aspect", "UIAspectRatioConstraint",
                                {"AspectRatio": spec["aspect"],
                                 "DominantAxis": "Height"}))

    if kind == "label":
        tstroke = spec.get("textStroke", theme["textStroke"])
        # "noLocalize": a name, a number, a code - text automatic translation must
        # never touch (references/localization.md). "readout": the label shows a
        # player setting's value, written by SettingsController.client.lua.
        lattrs = {"SettingReadout": spec["readout"]} if spec.get("readout") else None
        return [instance(name, "TextLabel", {
            **base, "BackgroundTransparency": 1,
            "Text": str(spec.get("text", "")), "TextScaled": True, "TextWrapped": True,
            "FontFace": font_face(spec.get("font")),
            "TextColor3": col3(resolve_colour(spec.get("textColour", "#FFFFFF"), palette)[1]),
            "TextXAlignment": {"center": "Center", "left": "Left",
                               "right": "Right"}[spec.get("align", "center")],
            **({"TextWrapped": True} if spec.get("wrap") else {}),
            **({"AutoLocalize": False} if spec.get("noLocalize") else {}),
        }, ([_stroke(tstroke, text_stroke_hex(spec, theme, palette), "Bevel", mode="Contextual")] if tstroke else [])
           + _text_shadow_inst(spec, palette) + _text_cap(spec) + kids, attributes=lattrs)]

    if kind == "input":
        # Added 2026-10-15 (roblox-liveops feedback mailbox): a typed text field.
        # Ships empty with a PlaceholderText; ClearTextOnFocus is off so a player
        # who taps away and back does not lose what they wrote. `wrap` makes it a
        # multi-line note box, top-aligned like every text editor.
        # A multi-line box uses a FIXED TextSize ("textSize", default 24): TextScaled
        # would blow a two-word note up to fill a 200px box and shrink a long one.
        multi = bool(spec.get("wrap"))
        return [instance(name, "TextBox", {
            **base, "BackgroundTransparency": 1,
            "Text": "", "PlaceholderText": str(spec.get("placeholder", "")),
            "PlaceholderColor3": col3(resolve_colour(
                spec.get("placeholderColour", "#9AA3B5"), palette)[1]),
            "ClearTextOnFocus": False,
            "FontFace": font_face(),
            "TextColor3": col3(resolve_colour(spec.get("textColour", "#FFFFFF"), palette)[1]),
            "TextXAlignment": {"center": "Center", "left": "Left",
                               "right": "Right"}[spec.get("align", "left")],
            **({"TextWrapped": True, "MultiLine": True, "TextYAlignment": "Top",
                "TextScaled": False, "TextSize": int(spec.get("textSize", 24))}
               if multi else {"TextScaled": True, "TextWrapped": True}),
        }, ([] if multi else _text_cap(spec)) + kids)]

    if kind == "icon" and spec.get("slice"):
        # A 9-sliced image: same IconName contract as any icon, plus the slice.
        return [instance(name, "ImageLabel", {**base, **slice_props(spec, palette)}, kids,
                         attributes=slice_attrs(spec))]

    if kind == "icon":
        # A real asset id when one is known, a NAMED placeholder otherwise. The
        # placeholder is deliberately not a valid id: a wrong-but-valid id renders
        # some other creator's image and reads as a design mistake, whereas this
        # renders nothing and greps out of the file in one line.
        asset = ICON_IDS.get(spec["icon"])
        props = {**base, "BackgroundTransparency": 1, "ScaleType": spec.get("scaleType", "Fit"),
                 "Image": f"rbxassetid://{asset}" if asset else ""}
        # TINT (2026-12-08): "tint" is ImageColor3 (white art drawn in ink on paper), "alpha" is
        # ImageTransparency. Absent, neither property is emitted, so older specs are unchanged.
        if spec.get("tint"):
            props["ImageColor3"] = col3(resolve_colour(spec["tint"], palette)[1])
        if spec.get("alpha"):
            props["ImageTransparency"] = float(spec["alpha"])
        # An EMPTY image, not a fake id: an invalid rbxassetid spams the output
        # with load failures while empty renders nothing quietly. The ATTRIBUTE is
        # what makes the gap findable - and it has to be a real Rojo `attributes`
        # field, not a property called "Attributes", which Rojo rejects outright.
        # THE ATTRIBUTE IS CLEARED, NOT OMITTED, once the id is known.
        #
        # Rojo updates a PROPERTY that changed in source but does not necessarily
        # remove an ATTRIBUTE that has disappeared from it, so emitting nothing
        # here left a resolved icon still carrying PendingIcon="move_e" from an
        # earlier unresolved build - a live pass then reports a placeholder that
        # was fixed hours ago, and the next person believes the report. Writing
        # the empty string overwrites the stale value on the same sync.
        # IconName is ALWAYS emitted, resolved or not. It is what lets the icon
        # id be applied at RUNTIME instead of travelling through Rojo - see
        # strip_content_for_rojo below for why that became necessary.
        attrs = {"PendingIcon": spec["icon"] if not asset else "",
                 "IconName": spec["icon"]}
        return [instance(name, "ImageLabel", props, kids, attributes=attrs)]

    # A transparent frame needs no colour. Resolving one first crashed every theme
    # without a "panel" key (the default theme always had one).
    # RING (2026-10-07): a stroke-only circle (timing ring, rim, socket edge). A
    # UIStroke drawn OUTSIDE the frame edge (Roblox's default BorderStrokePosition),
    # which is how the renderer draws it too. Not a theme outline, so it is not
    # counted by stroke_mix.
    if kind == "frame" and spec.get("ring"):
        rg = spec["ring"]
        sp = {"Thickness": rg.get("thickness", 4), "ApplyStrokeMode": "Border",
              "Color": col3(resolve_colour(rg.get("colour", "#FFFFFF"), palette)[1])}
        if rg.get("alpha"):
            sp["Transparency"] = float(rg["alpha"])
        return [instance(name, "Frame", {**base, "BackgroundTransparency": 1},
                         [instance("Corner", "UICorner", {"CornerRadius": {"UDim":
                                   [0, int(rg["corner"])] if rg.get("corner") is not None
                                   else [0.5, 0]}}),
                          instance("Ring", "UIStroke", sp)] + kids)]
    # SCROLL (2026-10-07): a transparent ScrollingFrame whose canvas grows with its
    # layout. The PNG clips the subtree to the frame, as Roblox does.
    if kind == "frame" and spec.get("scroll"):
        sp = {**base, "BackgroundTransparency": 1, "BorderSizePixel": 0,
              "ScrollBarThickness": int(spec.get("scrollBar", 8)),
              "ScrollBarImageColor3": col3(resolve_colour(spec.get("scrollBarColour", "#FFFFFF"), palette)[1]),
              "ScrollingDirection": "Y", "AutomaticCanvasSize": "Y",
              "CanvasSize": {"UDim2": [[0, 0], [0, 0]]}}
        # scrollInset (2026-10-08): the bar takes its own strip instead of lying
        # over the rows; resolve() narrows the content box by the same amount.
        if spec.get("scrollInset"):
            sp["VerticalScrollBarInset"] = "ScrollBar"
        # A list centred inside a scroller overflows ABOVE the canvas and those rows can
        # never be scrolled to (2026-11-01: the first 4 rows of an unlock screen, on a
        # screen every gate passed). A vertical list in a scroller always starts at the top.
        for kid in kids:
            kp = kid.get("properties", {})
            if kid.get("className") == "UIListLayout" and kp.get("FillDirection") == "Vertical":
                kp["VerticalAlignment"] = "Top"
        return [instance(name, "ScrollingFrame", sp, kids)]
    # frameClass: a transparent frame may ship as another GuiObject
    # class, e.g. "ViewportFrame" for a spinning 3D model (the reveal screen). The
    # PNG draws it as the transparent frame it is; a previewOnly child stands in
    # for the 3D content in the mockup.
    if kind == "frame" and (spec.get("transparent") or not spec.get("colour")):
        return [instance(name, spec.get("frameClass", "Frame"),
                         {**base, "BackgroundTransparency": 1}, kids)]
    col = resolve_colour(spec.get("colour", "panel"), palette)
    corner = spec.get("corner", theme["corner"])
    corner_inst = _corner_inst(spec, corner)

    if kind == "frame":
        props = {**base}
        if spec.get("transparent") or not spec.get("colour"):
            props["BackgroundTransparency"] = 1
            return [instance(name, "Frame", props, kids)]
        # WHITE under the gradient: UIGradient.Color MULTIPLIES the background, so
        # the base colour here plus a base-to-light gradient rendered base*base in
        # Studio - darker and more saturated than the PNG, which draws the
        # gradient's own colours. White x gradient = the gradient, which is what
        # the renderer shows.
        props["BackgroundColor3"] = col3((255, 255, 255))
        if spec.get("alpha"):
            props["BackgroundTransparency"] = float(spec["alpha"])
        extra = [corner_inst, _gradient(col, spec.get("glow"))]
        # PAINTABLE FRAME: a frame a controller
        # recolours by writing BackgroundColor3 (a meter fill turning red, a fade
        # to black). Under the white-plus-gradient construction that write is
        # MULTIPLIED by the gradient, so the runtime colour comes out darker than
        # the code asked for. Paintable ships the real colour and no gradient.
        if spec.get("paintable"):
            props["BackgroundColor3"] = col3(col[1])
            extra = [corner_inst]
        if spec.get("outline", True):
            extra.append(_stroke(theme["stroke"], spec.get("outlineColour", theme["outline"])))
        extra += _rim_inst(spec, theme, col) + _well_inst(spec, palette)
        return [instance(name, "Frame", props,
                         extra + _patterned(spec, palette, corner_inst, z, kids))]

    # DEPTH STACK, WRAPPED. The shadow and the face MUST live inside a container
    # that is itself the single layout item.
    #
    # THE BUG THIS FIXES, and only a Studio render could show it: emitting Shadow
    # and Face as SIBLINGS works fine when the parent positions children by
    # Position, and breaks completely under a UIListLayout or UIGridLayout, which
    # lays out EVERY child - so four tabs became eight cells, each shadow claiming
    # its own slot, and the row overflowed the panel. The PNG renderer draws the
    # shadow as a paint operation rather than a node, so it never saw the
    # duplication. Same tree, different instance COUNT: that is the one way the
    # preview and the emitted model could still disagree, and this closes it.
    #
    # For a button the WRAPPER is the TextButton, so the clickable region is the
    # whole element and a scripter finds it under the name they asked for, with
    # Shadow and Face as inert decoration inside it.
    # THREE OPTIONS, all for the same reason: a controller that already binds to
    # this UI BY NAME decides which instance must carry the name.
    #
    #   wrapperClass  "TextButton" (default) or "ImageButton". A controller that
    #                 writes `.Text` on whatever it found writes the WRAPPER's own
    #                 text - which renders BEHIND the Face, invisibly - while the
    #                 caption the player sees stays stale. An ImageButton has no
    #                 Text, so such a controller falls through to a child called
    #                 "Text" instead (pair it with captionName "Text").
    #   captionName   the name of the caption TextLabel (default "Label").
    #   selfFace      the NAMED instance is the FACE button itself, and the shadow
    #                 moves to a transparent `<name>Cell` frame around it. For a
    #                 control whose controller recolours it by writing
    #                 BackgroundColor3/BackgroundTransparency on the named node: on
    #                 the default wrapper that paints a square box behind the
    #                 rounded face. Pair with "paintable": true so the gradient is
    #                 neutral and the runtime colour shows true.
    # The PNG draws all of these identically - they change which instance holds
    # the name, not a pixel - so the preview and the model still agree.
    off = spec.get("depth", theme["shadowOffset"])
    is_button = kind == "button"
    cls = spec.get("wrapperClass", "TextButton") if is_button else "Frame"
    self_face = bool(spec.get("selfFace"))
    if spec.get("paintable"):
        grey = int(round(255 * PAINT_SHADE))
        grad = _gradient(((255, 255, 255), (grey, grey, grey)))
        face_bg = col3(col[1])
    else:
        # WHITE under the gradient: UIGradient.Color MULTIPLIES the background
        # colour. See the note on `frame` above.
        grad = _gradient(col, spec.get("glow"))
        face_bg = col3((255, 255, 255))

    def button_props(props):
        if cls == "TextButton":
            props.update({"Text": "", "AutoButtonColor": False})
        elif cls == "ImageButton":
            props.update({"AutoButtonColor": False})
        return props

    shadow = None
    if off:
        # SOLID SHADOW (a playtest: "the shadow on everything sometimes
        # looks weird"). It was a copy of the face (a shade of its colour) with its OWN
        # 4px outline, offset down: that second outline peeked out beside the face's
        # rounded bottom corners as a thin doubled line, and under the face it left a
        # band of a second colour between two dark lines. Now it is one solid shape in
        # the outline colour, exactly the face's OUTER outline (face + stroke each
        # side, radius + stroke), dropped `off` px: a clean thick bottom edge.
        t = int(theme["stroke"])
        sh_corner = _corner_inst(spec, corner, grow=t)
        shadow = instance("Shadow", "Frame", {
            "Size": {"UDim2": [[1, 2 * t], [1, 2 * t]]},
            "Position": {"UDim2": [[0, -t], [0, int(off) - t]]},
            "ZIndex": z, "BackgroundColor3": col3(hex_rgb(theme["outline"])),
        }, [sh_corner])

    face_kids = [corner_inst, grad]
    if spec.get("outline", True) and float(spec.get("outlineAlpha", 0.0)) < 1:
        st = _stroke(theme["stroke"], spec.get("outlineColour", theme["outline"]))
        if spec.get("outlineAlpha"):
            st["properties"]["Transparency"] = float(spec["outlineAlpha"])
        face_kids.append(st)
    face_kids += _rim_inst(spec, theme, face_colours(spec, palette)) + _well_inst(spec, palette)

    # The highlight is a SIBLING of the face, not a child of it.
    #
    # Same bug as the shadow, one level down and it survived the first fix: a
    # UIListLayout lays out every GuiObject child, so a decorative Highlight frame
    # inside the face claimed a slot in the row and shoved the price text out past
    # the button. UICorner, UIGradient and UIStroke are not GuiObjects so the
    # layout ignores them - only a Frame is caught, which is exactly why this one
    # was easy to miss and only a Studio render showed it.
    highlight = None
    if spec.get("highlight", theme.get("highlight", False)):
        t = theme["stroke"]
        highlight = instance("Highlight", "Frame", {
            "Size": {"UDim2": [[1, -int(3.2 * t)], [1, -int(3.2 * t)]]},
            "Position": {"UDim2": [[0.5, 0], [0.5, 0]]},
            "AnchorPoint": {"Vector2": [0.5, 0.5]},
            "BackgroundTransparency": 1, "ZIndex": z + 3,
        }, [corner_inst, _stroke(max(1, t // 2), None, colour=lighten(col[0], 0.34))])

    # A BUTTON'S LABEL. Without this a `button` node carrying "text" emitted a
    # TextButton whose Text was hard-coded to "" and no label anywhere, so every
    # button in the game shipped as a blank coloured rectangle - STABLE, the shop
    # prices and LEAVE FOR THE PASS all invisible. The mockup agreed with the
    # model because both are built from this same tree, and verify_ui.py passed
    # it because that checks LAYOUT, not content. Caught 2026-09-09 by reading
    # the emitted model.json rather than by any gate.
    #
    # The label is a SIBLING of the face rather than a child of it, for the same
    # reason the highlight is: a UIListLayout lays out every GuiObject child, so
    # a label inside the face would claim a layout slot and shove the content out.
    caption = None
    if is_button and str(spec.get("text", "")):
        tstroke = spec.get("textStroke", theme["textStroke"])
        caption = instance(spec.get("captionName", "Label"), "TextLabel", {
            "Size": {"UDim2": [[1, 0], [1, 0]]},
            "Position": {"UDim2": [[0, 0], [0, 0]]},
            "ZIndex": z + 2, "BackgroundTransparency": 1,
            "Text": str(spec["text"]), "TextScaled": True, "TextWrapped": True,
            "FontFace": font_face(spec.get("font")),
            "TextColor3": col3(resolve_colour(spec.get("textColour", "#FFFFFF"), palette)[1]),
            "TextXAlignment": "Center",
            **({"TextWrapped": True} if spec.get("wrap") else {}),
            **({"AutoLocalize": False} if spec.get("noLocalize") else {}),
        }, ([_stroke(tstroke, text_stroke_hex(spec, theme, palette), "Bevel", mode="Contextual")] if tstroke else [])
           + _text_shadow_inst(spec, palette) + _text_cap(spec))

    aspect = None
    if spec.get("aspect"):
        aspect = instance("Aspect", "UIAspectRatioConstraint",
                          {"AspectRatio": spec["aspect"], "DominantAxis": "Height"})

    attrs = motion_attrs(spec) if is_button else {}
    if spec.get("opens"):
        attrs["OpensPage"] = spec["opens"]
    if spec.get("closes"):
        attrs["ClosesPage"] = True
    if spec.get("toggles"):
        attrs["TogglesPage"] = spec["toggles"]
    # GAMEPAD (2026-12-02), read by UIController.client.lua:
    #   "gamepad": "ButtonY"  a controller button that presses this one (a HUD
    #                         button that opens a page needs one, or a console
    #                         player cannot reach the page at all)
    #   "next": {"down": "BuyButton", ...}  explicit NextSelection* neighbours,
    #                         by element NAME, for where the engine's geometric
    #                         guess picks the wrong control
    if spec.get("gamepad"):
        attrs["GamepadKey"] = str(spec["gamepad"])
    for side, target in (spec.get("next") or {}).items():
        attrs["Next" + side.capitalize()] = str(target)
    # SETTINGS (2026-12-02), read by SettingsController.client.lua: a button that
    # flips a boolean setting, or steps a number one by "step".
    if spec.get("setting"):
        attrs["Setting"] = str(spec["setting"])
        if spec.get("step") is not None:
            attrs["SettingStep"] = float(spec["step"])

    if spec.get("slice"):
        # SLICED SURFACE (2026-12-01): the Face is the 9-sliced ImageLabel and the
        # art carries the look, so no Shadow, gradient, stroke or highlight - the
        # PNG draws none either (draw_node). The wrapper, caption, motion and page
        # attributes are unchanged, so a controller binds to it like any button.
        for bad in ("selfFace", "ownText", "pattern", "paintable"):
            if spec.get(bad):
                raise ValueError(f"{name}: '{bad}' is not supported on a sliced {kind}")
        face = instance("Face", "ImageLabel", {
            "Size": {"UDim2": [[1, 0], [1, 0]]},
            "Position": {"UDim2": [[0, 0], [0, 0]]},
            "ZIndex": z + 1, **slice_props(spec, palette)}, kids, attributes=slice_attrs(spec))
        inner = [c for c in (aspect, face, caption) if c]
        return [instance(name, cls, button_props({**base, "BackgroundTransparency": 1}), inner,
                         attributes=attrs or None)]

    if self_face:
        # The named node IS the face: the controller's BackgroundColor3 write lands
        # on the rounded, stroked, gradient-lit surface the player sees. Children
        # (content, caption) render above its own background, as a face's should.
        face_props = button_props({
            "Size": {"UDim2": [[1, 0], [1, 0]]},
            "Position": {"UDim2": [[0, 0], [0, 0]]},
            "ZIndex": z + 1, "BackgroundColor3": face_bg,
            **({"BackgroundTransparency": float(spec["alpha"])} if spec.get("alpha") else {})})
        # ownText: the named TextButton face CARRIES
        # the caption as its own Text instead of a child "Label". For a controller
        # that does `FindFirstChild("ReadyButton").Text = "Not ready"`: with a child
        # caption that write lands on a Text nobody renders (or, on a self face,
        # renders UNDER a stale "Ready" label - two captions at once). Same pixels
        # in the PNG; the caption's stroke and size cap move onto the face.
        if spec.get("ownText") and caption and cls == "TextButton":
            for k in ("Text", "TextScaled", "FontFace", "TextColor3",
                      "TextXAlignment", "TextWrapped"):
                if k in caption["properties"]:
                    face_props[k] = caption["properties"][k]
            face_kids = face_kids + caption.get("children", [])
            caption = None
            # A UIGradient on a TextButton tints its TEXT as well as its
            # background. The face's gradient carries the panel colour over a
            # white BackgroundColor3, so the cream caption was multiplied to
            # near-black (0.91 x 0.10): a Ready button rendered as
            # an empty box in play, while the PNG (which draws text
            # unmultiplied), verify_ui.py and the label gate all passed. On an
            # ownText face the gradient goes and its colour moves into the
            # background, so the text is drawn in its own colour.
            grads = [k for k in face_kids if k.get("className") == "UIGradient"]
            if grads:
                face_kids = [k for k in face_kids if k.get("className") != "UIGradient"]
                seq = grads[0].get("properties", {}).get("Color")
                first = None
                if isinstance(seq, dict):
                    kp = seq.get("ColorSequence", {}).get("keypoints") or []
                    if kp:
                        first = kp[0].get("color")
                if first:
                    face_props["BackgroundColor3"] = {"Color3": first}
        face = instance(name, cls, face_props,
                        face_kids + _patterned(spec, palette, corner_inst, z, kids)
                        + [c for c in (caption, highlight) if c],
                        attributes=attrs or None)
        cell = [c for c in (aspect, shadow) if c] + [face]
        return [instance(spec.get("cellName", f"{name}Cell"), "Frame",
                         {**base, "BackgroundTransparency": 1}, cell)]

    # DEPTH STACK, WRAPPED (the default). The shadow and the face MUST live inside
    # a container that is itself the single layout item: emitted as SIBLINGS, a
    # UIListLayout gave each shadow its own cell and four tabs became eight. For a
    # button the wrapper IS the button, so the clickable region is the whole
    # element and a scripter finds it under the name they asked for.
    wrapper_props = button_props({**base, "BackgroundTransparency": 1})
    inner = [c for c in (aspect, shadow) if c]
    # Padding, layout and the content all belong to the FACE, because that is the
    # rect the content is meant to sit inside.
    inner.append(instance("Face", "Frame", {
        "Size": {"UDim2": [[1, 0], [1, 0]]},
        "Position": {"UDim2": [[0, 0], [0, 0]]},
        "ZIndex": z + 1, "BackgroundColor3": face_bg,
        **({"BackgroundTransparency": float(spec["alpha"])} if spec.get("alpha") else {}),
    }, face_kids + _patterned(spec, palette, corner_inst, z, kids)))
    inner += [c for c in (caption, highlight) if c]
    return [instance(name, cls, wrapper_props, inner, attributes=attrs or None)]


def _text_cap(spec):
    """Cap TextScaled at the size the PNG was designed to.

    TextScaled fills the WHOLE label box while the renderer draws at
    height * textScale, so Studio text comes out visibly larger. A
    UITextSizeConstraint keeps TextScaled's shrink-to-fit behaviour - which is what
    stops long text overflowing - and caps the grown size at the designed one.

    The height comes from RESOLVED_H, filled by resolving the tree at the
    reference resolution before emitting. The first version only handled labels
    whose height was pure offset, which silently skipped every scale-sized label -
    the shop tabs among them, and they were the most visibly wrong things on the
    screen.
    """
    h = RESOLVED_H.get(id(spec))
    if h is None:
        size = spec.get("size", [1, 0, 1, 0])
        if size[2] != 0 or not size[3]:
            return []
        h = abs(size[3])
    px = int(h * spec.get("textScale", 0.62))
    if px < 6:
        return []
    props = {"MaxTextSize": px}
    # "textMin": a FLOOR under TextScaled's shrink, so a runtime string longer
    # than every sample overflows legibly instead of shrinking to a smear. Use
    # 11 (the phone-legibility floor in pt): it is safe whether Roblox applies
    # the constraint before or after the CanvasFrame UIScale. verify_ui's
    # text_fit already proves the samples fit far above it.
    if spec.get("textMin"):
        props["MinTextSize"] = min(int(spec["textMin"]), px)
    return [instance("SizeCap", "UITextSizeConstraint", props)]


FADE_ROTATION = {"right": 0, "left": 180, "down": 90, "up": -90}


def _patterned(spec, palette, corner_inst, z, kids):
    """Pattern layer + content, for a surface that has a pattern.

    THE LAYOUT TRAP AGAIN: the pattern is an ImageLabel, a GuiObject, so inside a
    face with a UIListLayout it would be laid out as one more item - the same bug
    that made four tabs render as eight. So a patterned surface holds the Pattern
    and a transparent "Content" frame, and the padding, layout and children move
    into Content. Without a pattern nothing changes, so existing name contracts
    hold; with one, a controller must find children recursively (FindFirstChild
    with recursive=true), which every controller in this skill already does.
    """
    p = spec.get("pattern")
    if not p:
        return kids
    stretch = p["name"] in _patterns.STRETCH
    key = f"pattern_{p['name']}"
    asset = ICON_IDS.get(key)
    props = {"Size": {"UDim2": [[1, 0], [1, 0]]}, "BackgroundTransparency": 1,
             "ZIndex": z + 1, "Image": f"rbxassetid://{asset}" if asset else "",
             "ImageColor3": col3(resolve_colour(p.get("colour", "#FFFFFF"), palette)[1]),
             "ImageTransparency": round(1 - float(p.get("opacity", 0.2)), 3),
             "ScaleType": "Stretch" if stretch else "Tile"}
    if not stretch:
        t = int(p.get("tile", 128))
        props["TileSize"] = {"UDim2": [[0, t], [0, t]]}
    pk = [corner_inst]
    fade = p.get("fade", "none")
    if fade != "none":
        pk.append(instance("Fade", "UIGradient", {
            "Rotation": FADE_ROTATION[fade],
            "Transparency": {"NumberSequence": {"keypoints": [
                {"time": 0, "value": 1, "envelope": 0},
                {"time": 1, "value": 0, "envelope": 0}]}}}))
    # IconName ALWAYS (2026-10-07): Rojo strips Image, so without it a pattern
    # has no way back to its id at runtime and verify_icon_wiring fails it.
    pattern = instance("Pattern", "ImageLabel", props, pk,
                       attributes={"IconName": key, **({} if asset else {"PatternName": key})})
    content = instance("Content", "Frame", {"Size": {"UDim2": [[1, 0], [1, 0]]},
                                            "BackgroundTransparency": 1, "ZIndex": z + 1}, kids)
    return [pattern, content]


def _gradient(col, glow=None):
    top, bottom = col
    if glow:
        # Elliptical/Radial: time 0 is the CENTRE (the light colour), time 1 the edge.
        g = glow if isinstance(glow, dict) else {}
        props = {"Type": "Radial" if g.get("type") == "radial" else "Elliptical",
                 "Color": {"ColorSequence": {"keypoints": [
                     {"time": 0, "color": col3(top)["Color3"]},
                     {"time": 1, "color": col3(bottom)["Color3"]}]}}}
        cx, cy = g.get("centre", [0.5, 0.5])
        if (cx, cy) != (0.5, 0.5):
            props["Offset"] = {"Vector2": [cx - 0.5, cy - 0.5]}
        if g.get("scale", 1.0) != 1.0:
            props["Scale"] = float(g["scale"])
        return instance("Gradient", "UIGradient", props)
    return instance("Gradient", "UIGradient", {
        "Rotation": -90,
        "Color": {"ColorSequence": {"keypoints": [
            {"time": 0, "color": col3(bottom)["Color3"]},
            {"time": 1, "color": col3(top)["Color3"]}]}},
    })


NATIVE_PROPS = {"BorderStrokePosition", "StrokeSizingMode", "BorderOffset", "TopLeftRadius", "TopRightRadius",
                "BottomLeftRadius", "BottomRightRadius", "TileMode"}


def _native_features(node, found=None):
    """Names of 2025-26 UI modifier features in a tree (for the Rojo version warning)."""
    found = set() if found is None else found
    if node.get("className") == "UIShadow":
        found.add("UIShadow")
    props = node.get("properties") or {}
    found |= NATIVE_PROPS & set(props)
    if node.get("className") == "UIGradient" and "Type" in props:
        found.add("UIGradient.Type")
    for c in node.get("children") or []:
        _native_features(c, found)
    return found


def _corner_inst(spec, corner, grow=0):
    """UICorner, per-corner when the spec has "corners": [TL, TR, BR, BL] in px."""
    if spec.get("corners"):
        tl, tr, br, bl = (int(c) + grow for c in spec["corners"])
        return instance("Corner", "UICorner", {
            "TopLeftRadius": {"UDim": [0, tl]}, "TopRightRadius": {"UDim": [0, tr]},
            "BottomRightRadius": {"UDim": [0, br]}, "BottomLeftRadius": {"UDim": [0, bl]}})
    return instance("Corner", "UICorner", {"CornerRadius": {"UDim": [corner if corner <= 1 else 0,
                                                                   0 if corner <= 1 else int(corner) + grow]}})


def _rim_inst(spec, theme, col):
    """Inner rim: a SECOND UIStroke (multiple border strokes, full release 2025-12-04) drawn
    Inner, in a lighter tint of the face. Replaces the old Highlight frame, which sat inset with a
    visible gap and read as a second border."""
    rim = spec.get("rim", theme.get("rim"))
    if not rim:
        return []
    rim = rim if isinstance(rim, dict) else {}
    colour = hex_rgb(rim["colour"]) if rim.get("colour") else lighten(col[0], float(rim.get("lighten", 0.30)))
    return [instance("Rim", "UIStroke", {"Thickness": float(rim.get("thickness", 3)), "ApplyStrokeMode": "Border",
                                         "BorderStrokePosition": "Inner", "Color": col3(colour)})]


def _well_inst(spec, palette):
    """UIShadow Inset: a recessed slot or well (full release 2026-11-05)."""
    well = spec.get("well")
    if not well:
        return []
    well = well if isinstance(well, dict) else {}
    return [instance("Well", "UIShadow", {
        "Inset": True, "BlurRadius": {"UDim": [0, int(well.get("blur", 8))]},
        "Offset": {"UDim2": [[0, 0], [0, int(well.get("offset", 4))]]},
        "Color": col3(resolve_colour(well.get("colour", "#000000"), palette)[1]),
        "Transparency": float(well.get("alpha", 0.45))})]


def _text_shadow_inst(spec, palette):
    """UIShadow Mode = Text: a hard (blur 0) or soft drop shadow that follows the glyphs."""
    ts = spec.get("textShadow")
    if not ts:
        return []
    ts = ts if isinstance(ts, dict) else {}
    ox, oy = ts.get("offset", [0, 3])
    return [instance("TextShadow", "UIShadow", {
        "Mode": "Text", "BlurRadius": {"UDim": [0, int(ts.get("blur", 0))]},
        "Offset": {"UDim2": [[0, int(ox)], [0, int(oy)]]},
        "Color": col3(resolve_colour(ts.get("colour", "#000000"), palette)[1]),
        "Transparency": float(ts.get("alpha", 0))})]


def _stroke(thickness, outline_hex, join=None, colour=None, mode="Border"):
    # mode="Contextual" for TEXT outlines. A UIStroke in Border mode on a
    # TextLabel strokes the label's RECTANGLE, not its glyphs: measured
    # in a real build, every outlined label drew a dark box round its
    # text in play while the mockup, which renders text outlines itself, looked
    # right. verify_text_strokes.py fails a Border stroke on a text object.
    props = {"Thickness": thickness, "ApplyStrokeMode": mode,
             "Color": col3(colour if colour else hex_rgb(outline_hex))}
    if join:
        props["LineJoinMode"] = join
    return instance("Stroke", "UIStroke", props)


def _layout_instance(lay):
    if lay.get("type") == "grid":
        cw, ch = lay["cell"]
        gap = lay.get("gap", 8)
        gx, gy = (gap if isinstance(gap, (list, tuple)) else (gap, gap))
        return instance("Layout", "UIGridLayout", {
            "CellSize": {"UDim2": [[0, int(cw)], [0, int(ch)]]},
            "CellPadding": {"UDim2": [[0, int(gx)], [0, int(gy)]]},
            "SortOrder": "LayoutOrder"})
    if lay.get("dir") != "x" and lay.get("vAlign"):
        amap = {"start": "Top", "center": "Center", "end": "Bottom"}
        return instance("Layout", "UIListLayout", {
            "FillDirection": "Vertical",
            "Padding": {"UDim": [0, int(lay.get("gap", 8))]},
            "SortOrder": "LayoutOrder",
            "HorizontalAlignment": "Center",
            "VerticalAlignment": amap[lay["vAlign"]]})
    return instance("Layout", "UIListLayout", {
        "FillDirection": "Horizontal" if lay.get("dir") == "x" else "Vertical",
        "Padding": {"UDim": [0, int(lay.get("gap", 8))]},
        "SortOrder": "LayoutOrder",
        "HorizontalAlignment": {"start": "Left", "center": "Center",
                                "end": "Right"}[lay.get("align", "start")],
        "VerticalAlignment": "Center"})


# --------------------------------------------------------------------------- luau

def luau(root):
    """The ScreenGui instance tree as a script that builds it in place.

    Same transport choice as roblox-animation's to_roblox.py, and for the same
    reason: a UI tree is dozens of instances, so execute_luau needs no Rojo
    session and no plugin, and there is no live connection to wedge.

    IT TAKES THE WHOLE ROOT, the same dict the .model.json is written from. The
    root's properties used to be hardcoded here while the .model.json path set
    `Enabled` from the page kind - installed through Rojo you got a hidden page,
    installed through execute_luau every page was Enabled at once. Later the
    CanvasFrame was missing from this path too. Emitting from the one root makes
    both impossible.

    A same-named ScreenGui already in StarterGui is replaced, so re-pasting a
    page does not stack two copies.
    """
    name = root["name"]
    lines = ["-- generated by ui_build.py; paste into execute_luau",
             "local StarterGui = game:GetService('StarterGui')",
             f"local old = StarterGui:FindFirstChild('{name}')",
             "if old then old:Destroy() end",
             ""]
    idx = [0]

    def emit(node, parent):
        idx[0] += 1
        v = f"o{idx[0]}"
        lines.append(f"local {v} = Instance.new('{node['className']}')")
        if node.get("name"):
            lines.append(f"{v}.Name = {lua_value(node['name'], prop='Name')}")
        for k, val in (node.get("properties") or {}).items():
            lines.append(f"{v}.{k} = {lua_value(val, prop=k)}")
        for k, val in (node.get("attributes") or {}).items():
            # An attribute can NEVER be an Enum - SetAttribute does not accept
            # one - so the enum guess must not run here at all.
            lines.append(f'{v}:SetAttribute("{k}", {lua_value(val, is_attribute=True)})')
        if parent:
            lines.append(f"{v}.Parent = {parent}")
        for c in node.get("children") or []:
            emit(c, v)
        return v

    top = emit(root, None)
    lines += ["", f"{top}.Parent = StarterGui",
              f"print('[ui] built {name} with', #{top}:GetDescendants(), 'descendants')"]
    return "\n".join(lines)


# Properties whose value is ALWAYS a plain string, never an enum shorthand.
# Deciding by property name is the only correct way: an all-caps label like
# "VICTORY" is indistinguishable from an enum member by shape alone, and the old
# value-shape heuristic turned it into `Enum.VICTORY`.
STRING_PROPS = {
    "Text", "Image", "Name", "PlaceholderText", "TextureID", "Texture",
    "SoundId", "Value", "Title", "ImageRectOffset", "ContentId",
}

# An enum shorthand is one or more CamelCase tokens joined by dots. BOTH forms
# occur in a spec: the bare member ("Fit", "Sibling") and the fully qualified
# path ("ApplyStrokeMode.Border", "TextXAlignment.Center"), because Enum.<v>
# produces valid Luau either way. An earlier version of this pattern allowed
# only the bare form, which sent every qualified enum down the string branch and
# made Roblox reject it at ASSIGN time with
#   Unable to assign property ApplyStrokeMode. Invalid value
#   "ApplyStrokeMode.Border" for enum ApplyStrokeMode
# - a failure that parses cleanly and only shows up when the script actually runs.
_ENUM_TOKEN = __import__("re").compile(r"^[A-Z][A-Za-z0-9]*(?:\.[A-Za-z0-9]+)*$")


# Content-typed properties CANNOT travel through a live Rojo session.
#
# Measured 2026-09-06, with the exact error kept because the symptom is so
# misleading: connecting a session died with
#
#   RbxDom.EncodedValue:196: unexpected Content value 'rbxassetid://<an image id>'
#
# and NOTHING synced - no code, no GUI, an untouched place. `rojo build` (the
# Rust CLI) accepts the same file happily, so every offline gate passed. The
# mismatch is between the CLI's encoder and the PLUGIN's bundled Lua decoder for
# Roblox's newer Content type, and it is not fixable from the spec: tagging it as
# {"Content": "..."} fails identically, because the CLI re-encodes it either way.
#
# So the .model.json - the file Rojo serves - carries NO Content property at all.
# The icon's NAME rides along as an attribute instead, and the id is applied at
# runtime from a generated bank. The PNG mockup and the Luau builder are
# unaffected and still carry the real id.
CONTENT_PROPS = {"Image", "TextureID", "Texture", "SoundId", "MeshId", "ContentId"}


# WHICH LAYER DRAWS ON TOP. Every ScreenGui shipped at DisplayOrder 0, which
# does not mean "in spec order" - it means UNDEFINED, and Roblox is free to
# draw a modal page underneath the HUD. It did: the fighter-select scrim
# rendered BELOW the round timer, so a "NEXT ROUND / 0:06" panel sat on top of
# "CHOOSE YOUR FIGHTER" and the select screen read as broken UI rather than as
# a modal. Nothing catches this offline - the tree is correct, the mockup is
# correct (it composites in spec order), and only the engine disagrees.
#
# The order is the obvious one: the HUD is the floor, transient overlays sit
# above it, and a modal page that takes input covers everything.
DISPLAY_ORDER = {"hud": 1, "overlay": 5, "page": 10}


def strip_content_for_rojo(node):
    """Remove Content-typed properties from the tree Rojo will serve, in place."""
    if not isinstance(node, dict):
        return node
    props = node.get("properties")
    if isinstance(props, dict):
        for k in list(props):
            if k in CONTENT_PROPS:
                props.pop(k)
    for child in node.get("children") or []:
        strip_content_for_rojo(child)
    return node


def lua_value(v, prop: str | None = None, is_attribute: bool = False):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        # THREE REASONS A STRING IS NEVER AN ENUM, all of which shipped invalid
        # Luau before this was fixed (2026-09-05, four of five screens failed to
        # COMPILE with "Expected identifier, got ')'"):
        #   1. An EMPTY string. "" passed every clause of the old shape
        #      heuristic and emitted the bare token `Enum.`, which is a syntax
        #      error. It reached the emitter through Text="" and, ironically,
        #      through the PendingIcon="" that exists to overwrite a stale Rojo
        #      attribute - so the fix for one defect created another.
        #   2. An ATTRIBUTE. SetAttribute cannot take an Enum at all.
        #   3. A property that is always textual - see STRING_PROPS.
        if not v or is_attribute or prop in STRING_PROPS:
            return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
        # A bare string property is either a real string or an enum shorthand.
        if "://" in v or " " in v or not _ENUM_TOKEN.match(v):
            return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
        return f"Enum.{v}"
    if isinstance(v, dict):
        if "UDim2" in v:
            (sx, ox), (sy, oy) = v["UDim2"]
            return f"UDim2.new({sx}, {ox}, {sy}, {oy})"
        if "UDim" in v:
            s, o = v["UDim"]
            return f"UDim.new({s}, {o})"
        if "Color3" in v:
            r, g, b = v["Color3"]
            return f"Color3.new({r}, {g}, {b})"
        if "Vector3" in v:
            x, y, z = v["Vector3"]
            return f"Vector3.new({x}, {y}, {z})"
        if "Vector2" in v:
            x, y = v["Vector2"]
            return f"Vector2.new({x}, {y})"
        if "Rect" in v:  # SliceCenter; Rojo's explicit form is {"Rect": [[minX, minY], [maxX, maxY]]}
            (x0, y0), (x1, y1) = v["Rect"]
            return f"Rect.new({x0}, {y0}, {x1}, {y1})"
        if "ColorSequence" in v:
            kps = ", ".join(
                f"ColorSequenceKeypoint.new({k['time']}, Color3.new({k['color'][0]}, "
                f"{k['color'][1]}, {k['color'][2]}))" for k in v["ColorSequence"]["keypoints"])
            return f"ColorSequence.new({{{kps}}})"
        if "NumberSequence" in v:  # pattern fades (added with patterns.py)
            kps = ", ".join(
                f"NumberSequenceKeypoint.new({k['time']}, {k['value']}, {k.get('envelope', 0)})"
                for k in v["NumberSequence"]["keypoints"])
            return f"NumberSequence.new({{{kps}}})"
        if "Font" in v:
            # Until 2026-12-08 this always emitted FredokaOne, so the .lua builder drew every
            # theme in Fredoka while the .model.json carried the right face.
            f = v["Font"]
            return (f"Font.new(\"{f.get('family', 'rbxasset://fonts/families/FredokaOne.json')}\", "
                    f"Enum.FontWeight.{f.get('weight', 'Regular')}, Enum.FontStyle.{f.get('style', 'Normal')})")
    return "nil"


# --------------------------------------------------------------------------- enum fix

ENUM_PROPS = {"ScaleType", "TextXAlignment", "ApplyStrokeMode", "LineJoinMode",
              "ZIndexBehavior", "TextYAlignment",
              "SortOrder", "FillDirection", "HorizontalAlignment",
              "VerticalAlignment", "DominantAxis",
              "ScrollingDirection", "AutomaticCanvasSize", "VerticalScrollBarInset",
              "BorderStrokePosition", "StrokeSizingMode", "Mode", "Type", "TileMode"}
# A property whose enum TYPE is not named after the property. Before 2026-10-08
# this map did not exist and every scroll list emitted
# `Enum.AutomaticCanvasSize.Y`, which is not an Enum: the pasted builder threw
# "AutomaticCanvasSize is not a valid member of Enums" at that line. The
# .model.json was fine (Rojo resolves the bare string by property), so rojo build
# never saw it.
ENUM_TYPE = {"AutomaticCanvasSize": "AutomaticSize", "VerticalScrollBarInset": "ScrollBarInset",
             "Mode": "ApplyShadowMode", "Type": "GradientType", "TileMode": "GradientTileMode"}


def qualify_enums(node):
    """Rojo takes enums as bare strings; Luau needs Enum.Type.Value.

    Kept as a separate pass so the .model.json stays in Rojo's dialect and only
    the Luau emitter sees the qualified form.
    """
    for k, v in (node.get("properties") or {}).items():
        if k in ENUM_PROPS and isinstance(v, str) and not v.startswith("Enum."):
            node["properties"][k] = f"{ENUM_TYPE.get(k, k)}.{v}"
    for c in node.get("children") or []:
        qualify_enums(c)
    return node


# --------------------------------------------------------------------------- cli

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    ap.add_argument("--icons", default=None)
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--model", action="store_true")
    ap.add_argument("--luau", action="store_true")
    ap.add_argument("--icon-map", default=None,
                    help="icons.json from upload_icons.py; without it the emitted "
                         "tree carries named placeholders instead of asset ids")
    ap.add_argument("--keep-content", action="store_true",
                    help="keep Image ids in the .model.json (default strips them; "
                         "see strip_content_for_rojo for the live-sync risk)")
    args = ap.parse_args()
    if not (args.png or args.model or args.luau):
        args.png = args.model = args.luau = True  # no output named = build all three

    if args.icon_map and Path(args.icon_map).exists():
        ICON_IDS.update({k: v for k, v in
                         json.loads(Path(args.icon_map).read_text()).items()
                         if not k.startswith("_")})
    elif args.icon_map:
        print(f"[icons] {args.icon_map} not found; emitting empty images")

    spec_path = Path(args.spec)
    global SPEC_DIR
    SPEC_DIR = spec_path.resolve().parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    theme = spec["theme"]
    if isinstance(theme, str):
        theme = json.loads(resolve_theme_path(spec_path.parent, theme).read_text(encoding="utf-8"))
    palette = theme.get("palette", {})
    set_style(theme)
    size = spec.get("resolution", [1280, 720])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = spec.get("name", Path(args.spec).stem)

    icons = {}
    if args.icons:
        icons = {p.stem: p for p in Path(args.icons).glob("*.png")}
        _patterns.EXTRA_DIRS.append(Path(args.icons))  # motif tiles: pattern_<name>.png beside the icons

    root_spec = {"type": "root", "name": stem, "size": [1, 0, 1, 0],
                 "children": spec["children"]}

    if args.png:
        root = resolve(root_spec, (0, 0, size[0], size[1]), theme)
        img = render(root, theme, palette, icons, size)
        img.convert("RGB").save(out / f"{stem}.png")
        print(f"[png]   {out / f'{stem}.png'}  {size[0]}x{size[1]}"
              f"  {sum(1 for _ in walk(root))} nodes")

    if args.model or args.luau:
        # Measure BEFORE emitting: the emitter needs resolved pixel heights.
        measure_heights(root_spec, theme, size)
        tree = [i for c in spec["children"] for i in to_instances(c, theme, palette)]
        root = build_root(spec, stem, tree)
        # ONE ROOT, TWO TRANSPORTS, and the copy is the point. The .model.json and
        # the Luau builder used to be assembled separately: the Luau had NO
        # CanvasFrame at all (so a pasted page and a Rojo page were different
        # trees), and strip_content_for_rojo mutated the SHARED tree in place, so
        # with --model --luau together the Luau builder silently lost every icon
        # id as well. Found in a real build.
        if args.model:
            rojo_root = copy.deepcopy(root)
            # --keep-content ships the real rbxassetid in the .model.json. `rojo
            # build` accepts it; the measured risk is the LIVE plugin (7.2.1 here),
            # which died on a Content value and synced nothing. IconName still
            # rides along, so a runtime applier works either way.
            if not args.keep_content:
                strip_content_for_rojo(rojo_root)
            # The root's name comes from the FILE name; Rojo 6+ ignores (and
            # warns on) a top-level name field, once per screen.
            rojo_root.pop("name", None)
            (out / f"{stem}.model.json").write_text(json.dumps(rojo_root, indent=2), encoding="utf-8")
            print(f"[model] {out / f'{stem}.model.json'}")
            # NATIVE MODIFIERS NEED A NEWER ROJO (measured 2026-12-03). Rojo 7.4.1's property
            # database predates UIShadow and the newer UIStroke/UICorner/UIGradient properties, and
            # `rojo build` REFUSES the file ("Unknown property UIShadow.Transparency"). The Luau
            # builder has no such limit. Upgrading Rojo is your call: the Studio plugin must
            # match the server version.
            newer = _native_features(rojo_root)
            if newer:
                print(f"[model] WARNING: uses {', '.join(sorted(newer))}; needs Rojo 7.7.1+ "
                      "(rbx-dom database v741+). Rojo 7.4.1 refuses it: use the .lua builder, or upgrade.")
        if args.luau:
            (out / f"{stem}.lua").write_text(luau(qualify_enums(copy.deepcopy(root))), encoding="utf-8")
            print(f"[luau]  {out / f'{stem}.lua'}")
    return 0


def _open_attrs() -> dict:
    o = STYLE["motion"].get("open")
    if not o:
        return {}
    return {"OpenStyle": str(o.get("style", "pop")), "OpenFrom": float(o.get("from", 0.85)),
            "OpenTime": float(o.get("time", 0.16))}


def build_root(spec, stem, tree):
    """The ScreenGui instance tree both transports emit.

    The CanvasFrame convention: one full-size transparent parent so the page
    never floats on the ScreenGui and 0-1 means the screen. RESPONSIVENESS lives
    in ONE UIScale, mapping the reference resolution to the player's viewport.

    `scaleOn` says where that UIScale goes:
      "canvas" (default)  under the CanvasFrame, driven by the skill's
                          references/UIController.client.lua.
      "screen"            directly under the ScreenGui. For a game whose own
                          controller does `screen:FindFirstChildOfClass("UIScale")
                          or Instance.new("UIScale")` - shipping it on the canvas
                          there gives TWO UIScales, which multiply.

    `enabled` overrides the page-kind default (only "hud" starts Enabled), for a
    screen that must start exactly as some existing code expects.
    """
    ref = spec.get("resolution", [1280, 720])
    page_kind = spec.get("kind", "page")
    scale = instance("Scale", "UIScale", {"Scale": 1})
    on_screen = spec.get("scaleOn", "canvas") == "screen"
    canvas = instance("CanvasFrame", "Frame", {
        "Size": {"UDim2": [[1, 0], [1, 0]]},
        "Position": {"UDim2": [[0.5, 0], [0.5, 0]]},
        "AnchorPoint": {"Vector2": [0.5, 0.5]},
        "BackgroundTransparency": 1},
        ([] if on_screen else [scale]) + tree,
        attributes={"RefWidth": ref[0], "RefHeight": ref[1]})
    enabled = spec.get("enabled", page_kind == "hud")
    bb = spec.get("billboard")
    if bb is not None:
        # BILLBOARD ROOT (2026-10-07): a world overlay (a reticle over a target).
        # The resolution IS the billboard's pixel size and there is no UIScale:
        # billboard pixels are screen pixels already.
        canvas["children"] = tree
        props = {"Size": {"UDim2": [[0, ref[0]], [0, ref[1]]]},
                 "AlwaysOnTop": bool(bb.get("alwaysOnTop", True)), "LightInfluence": 0,
                 "ResetOnSpawn": False, "ZIndexBehavior": "Sibling", "Enabled": bool(enabled)}
        if bb.get("studsOffsetWorldSpace"):
            props["StudsOffsetWorldSpace"] = {"Vector3": list(bb["studsOffsetWorldSpace"])}
        return instance(stem, "BillboardGui", props, [canvas],
                        attributes={"UIKind": page_kind, **(spec.get("attributes") or {})})
    return instance(stem, "ScreenGui", {
        "DisplayOrder": spec.get("displayOrder",
                                 DISPLAY_ORDER.get(page_kind, DISPLAY_ORDER["page"])),
        "ResetOnSpawn": False,
        "ZIndexBehavior": "Sibling",
        "IgnoreGuiInset": bool(spec.get("ignoreGuiInset", False)),
        "Enabled": bool(enabled)},
        ([scale] if on_screen else []) + [canvas],
        # Page-level attributes pass straight through, so a spec can tell the
        # client something about the SCREEN that no element carries.
        attributes={"UIKind": page_kind, **_open_attrs(),
                    # verify_ui judges the page at this orientation and
                    # UIController locks PlayerGui.ScreenOrientation to match
                    # (landscape when no page says otherwise).
                    **({"Orientation": spec["orientation"]} if spec.get("orientation") else {}),
                    **(spec.get("attributes") or {})})


if __name__ == "__main__":
    raise SystemExit(main())
