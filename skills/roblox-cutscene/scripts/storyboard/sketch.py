"""Low-fidelity storyboard sketch primitives: one 800x450 SVG per shot.

Import this from a project's design/storyboard/panels.py, build one SVG string per shot with
svg(body), and write them to design/storyboard/svg/pNN.svg. Then run render.py on the folder.
examples/example_panels.py is a full worked storyboard (6 shots).

Conventions (keep them, so every storyboard reads the same):
  - RED (CAM) is the camera: the label in the top-left names the shot size, angle and move
    ("LOW ANGLE · PUSH IN"), push_in()/pull_out() arrows, cam_icon() positions, orbit paths.
  - BLUE is magic, water and effects. GOLD is a hero prop. INK line figures are people.
  - One idea per panel. Low fidelity on purpose: the panel is for staging, not looks.

Figures:
  fig(x, ground_y, height_px, ...) draws a mannequin. Limbs are point chains in body units
  (feet at y=0, head top ~1.0, +x is screen right). For close-ups of hands use hand_block():
  R15 avatars have BLOCK hands with no fingers, so never draw a finger or thumb action for an
  R15 avatar (a first storyboard had a finger spin that had to be redrawn).
"""
import math

INK = "#222"
PAPER = "#f6f3ec"
WATER = "#d3e5f6"
WLINE = "#5f97cc"
BLUE = "#2f7fd6"
GLOW = "#9fd3ff"
GOLD = "#e9b737"
CAM = "#d23b3b"
FONT = "Arial, Helvetica, sans-serif"
W, H = 800, 450


def svg(body, dark=False):
    """Wrap one panel's body in an 800x450 SVG with a paper (or night) background and a frame line."""
    bg = "#1f2a44" if dark else PAPER
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="{bg}"/>{body}'
            f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{INK}" stroke-width="3"/></svg>')


def label(x, y, text, color=CAM, size=20, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="bold" '
            f'fill="{color}" text-anchor="{anchor}">{text}</text>')


def horizon(y, color="#9a9488"):
    return f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{color}" stroke-width="2"/>'


def water(y, x0=0, x1=W, waves=4):
    """A water band from y down to the bottom, with wavy lines."""
    s = f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="{H - y}" fill="{WATER}"/>'
    for i in range(waves):
        yy = y + 18 + i * (H - y) / waves
        d = f"M{x0} {yy:.0f} " + " ".join("q 20 -8 40 0 t 40 0" for _ in range(int((x1 - x0) / 80) + 1))
        s += f'<path d="{d}" fill="none" stroke="{WLINE}" stroke-width="2" opacity="0.7"/>'
    return s


def _pts(x, gy, s, p):
    return x + p[0] * s, gy - p[1] * s


def _limb(x, gy, s, chain, w):
    c = [_pts(x, gy, s, p) for p in chain]
    d = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in c)
    return f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'


def fig(x, gy, s, face=True, larm=None, rarm=None, lleg=None, rleg=None, fill="#fff"):
    """Mannequin standing on ground_y=gy, s px tall. face=False draws the back of the head.

    Default chains (body units): shoulders (+-0.13, 0.78), hips (+-0.07, 0.47), feet (+-0.09, 0).
    Example raised right arm: rarm=[(0.13, 0.78), (0.2, 0.96), (0.22, 1.12)].
    """
    w = 0.055 * s
    larm = larm or [(-0.13, 0.78), (-0.16, 0.62), (-0.17, 0.47)]
    rarm = rarm or [(0.13, 0.78), (0.16, 0.62), (0.17, 0.47)]
    lleg = lleg or [(-0.07, 0.47), (-0.08, 0.24), (-0.09, 0.0)]
    rleg = rleg or [(0.07, 0.47), (0.08, 0.24), (0.09, 0.0)]
    out = _limb(x, gy, s, lleg, w * 1.2) + _limb(x, gy, s, rleg, w * 1.2)
    tx, ty = _pts(x, gy, s, (-0.14, 0.81))
    out += (f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{0.28 * s:.1f}" height="{0.36 * s:.1f}" '
            f'rx="{0.06 * s:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{0.02 * s + 1:.1f}"/>')
    bx, by = _pts(x, gy, s, (-0.14, 0.5))
    out += f'<rect x="{bx:.1f}" y="{by:.1f}" width="{0.28 * s:.1f}" height="{0.035 * s:.1f}" fill="#7a5a3a"/>'
    out += _limb(x, gy, s, larm, w) + _limb(x, gy, s, rarm, w)
    hx, hy = _pts(x, gy, s, (0, 0.91))
    out += f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{0.075 * s:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{0.02 * s + 1:.1f}"/>'
    if face:
        e = 0.025 * s
        out += (f'<circle cx="{hx - e:.1f}" cy="{hy - 0.005 * s:.1f}" r="{0.008 * s + 1:.1f}" fill="{INK}"/>'
                f'<circle cx="{hx + e:.1f}" cy="{hy - 0.005 * s:.1f}" r="{0.008 * s + 1:.1f}" fill="{INK}"/>')
    else:
        for i in range(-2, 3):
            out += (f'<line x1="{hx + i * 0.02 * s:.1f}" y1="{hy - 0.07 * s:.1f}" x2="{hx + i * 0.025 * s:.1f}" '
                    f'y2="{hy + 0.02 * s:.1f}" stroke="{INK}" stroke-width="1.5" opacity="0.6"/>')
    return out


def hand_block(forearm, hand, top):
    """R15 close-up: forearm and hand as blocks. Each argument is a list of 4 (x, y) corners;
    `top` is the hand's lit top face. Returns the SVG. Hands have no fingers: hook props on a
    corner or lay them on the flat face."""
    poly = lambda pts, fill, w: (f'<path d="M{" L".join(f"{a} {b}" for a, b in pts)} Z" fill="{fill}" '
                                 f'stroke="{INK}" stroke-width="{w}" stroke-linejoin="round"/>')
    return poly(forearm, "#fff", 5) + poly(hand, "#fff", 5) + poly(top, "#ddd", 4)


def arrow(x1, y1, x2, y2, color=CAM, w=4, dash=None, head=14):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    a = math.atan2(y2 - y1, x2 - x1)
    hx1, hy1 = x2 - head * math.cos(a - 0.45), y2 - head * math.sin(a - 0.45)
    hx2, hy2 = x2 - head * math.cos(a + 0.45), y2 - head * math.sin(a + 0.45)
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w}"{d} stroke-linecap="round"/>'
            f'<path d="M{hx1:.1f} {hy1:.1f} L{x2} {y2} L{hx2:.1f} {hy2:.1f}" fill="none" stroke="{color}" '
            f'stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')


def push_in():
    """Four corner arrows pointing in. Keep the top-left label starting at x>=110 so they don't cross it."""
    return arrow(30, 30, 90, 75) + arrow(770, 30, 710, 75) + arrow(30, 420, 90, 375) + arrow(770, 420, 710, 375)


def pull_out():
    return arrow(200, 160, 110, 95) + arrow(650, 120, 760, 40) + arrow(150, 330, 40, 410) + arrow(650, 330, 760, 410)


def orbit(cx, cy, rx, ry, start=(140, 335), end=(230, 368)):
    """Dashed camera orbit ellipse round a subject, with a direction arrow."""
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{CAM}" stroke-width="4" '
            f'stroke-dasharray="14 10"/>' + arrow(*start, *end))


def cam_icon(x, y, ang=0):
    """A small red camera at (x, y) pointing along angle ang (degrees, 0 = right)."""
    return (f'<g transform="translate({x},{y}) rotate({ang})"><rect x="-16" y="-11" width="24" height="22" rx="3" fill="{CAM}"/>'
            f'<path d="M8 -6 L20 -12 L20 12 L8 6 Z" fill="{CAM}"/></g>')


def stars(seed=1, n=14, ymax=230, color="#b9b2a0"):
    import random
    r = random.Random(seed)
    return "".join(f'<circle cx="{r.randint(10, 790)}" cy="{r.randint(10, ymax)}" r="{r.choice([1.5, 2, 2.5])}" fill="{color}"/>'
                   for _ in range(n))


def burst(x, y, r1, r2, n=12, color=BLUE, w=3, op=0.8):
    """Radial lines: impact flashes, glows, speed lines (big r2)."""
    out = ""
    for i in range(n):
        a = i * 2 * math.pi / n
        out += (f'<line x1="{x + r1 * math.cos(a):.1f}" y1="{y + r1 * math.sin(a):.1f}" x2="{x + r2 * math.cos(a):.1f}" '
                f'y2="{y + r2 * math.sin(a):.1f}" stroke="{color}" stroke-width="{w}" opacity="{op}" stroke-linecap="round"/>')
    return out


def ripples(cx, cy, radii=(70, 125, 190, 265, 350), squash=0.32):
    """Concentric ripple rings on a water plane, fading outward (a white crest over a blue trough)."""
    out = ""
    for i, rx in enumerate(radii):
        op = max(0.95 - i * 0.15, 0.2)
        ry = rx * squash
        out += f'<ellipse cx="{cx}" cy="{cy - 3}" rx="{rx}" ry="{ry:.0f}" fill="none" stroke="#fff" stroke-width="{max(6 - i, 1)}" opacity="{op:.2f}"/>'
        out += f'<ellipse cx="{cx}" cy="{cy + 3}" rx="{rx + 6}" ry="{ry + 2:.0f}" fill="none" stroke="{BLUE}" stroke-width="{max(5 - i * 0.7, 1):.1f}" opacity="{op:.2f}"/>'
    return out


def write_panels(panels, out_dir):
    """panels: {shot_number: svg_string}. Writes out_dir/svg/pNN.svg. Returns the paths."""
    import os
    d = os.path.join(out_dir, "svg")
    os.makedirs(d, exist_ok=True)
    paths = []
    for n, body in sorted(panels.items()):
        p = os.path.join(d, f"p{n:02d}.svg")
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        paths.append(p)
    return paths
