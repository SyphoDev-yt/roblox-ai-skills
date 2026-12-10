"""Gestalt checks on a UI spec: does the page GROUP the way it is meant to?

    python verify_gestalt.py specs/*.json [--strict] [--self-test]

verify_ui.py asks "will this break on a phone". This asks the other question a
render hides until someone squints at it: will a player read the groups, the
buttons and the one thing to press the way the designer meant? Every check is a
measurement on the resolved tree (the same tree the PNG, the Rojo model and the
Luau come from), not a judgement of taste.

Principles from Wagemans et al. 2012 (Psych Bull, 10.1037/a0029333).
Gestalt predicts how
things GROUP, not whether a page is fun or sells. The focal check is salience
(the isolation effect), not strictly Gestalt; it lives here because it is the
same kind of question.

THE CHECKS (all warnings; --strict makes them fail)

  g_proximity  Inside a TRANSPARENT group frame, nothing but distance says
               "these belong together". The gap BETWEEN sibling groups must be
               at least PROX_RATIO times the gap INSIDE them, or the groups read
               as one strip. Surfaces (filled panels) are skipped: their region
               does the grouping (common region beats proximity).
  g_caption    A label equally close to two different elements belongs to
               neither. Its nearer neighbour must be clearly nearer.
  g_similarity Buttons that do the same job (same role) share colour, corner
               and height. One odd Buy button reads as a different action.
               Sibling buttons in one list/grid (a nav stack) share shape.
  g_colour     Colour carries meaning across Roblox (8/8 reference games):
               green = buy/confirm, red = close/danger. A green Close or a red
               Buy is read wrongly before it is read at all.
  g_region     Each purchase sits in its own region (card). Two Buy buttons on
               one surface read as one offer. Tiers of ONE product (x1/x3/x10)
               are fine: opt out with "gestaltOk": ["region"].
  g_header     A modal window is a header band plus a body (common region), so
               the title is grouped apart from the content.
  g_scrim      FIGURE-GROUND for a modal: something must push the world back (a
               full-screen dim frame). Without it the 3D world competes with the
               window. Blur done in code: opt out with "gestaltOk": ["scrim"].
  g_contrast   Figure-ground for text on a surface: under 3:1 contrast with no
               text stroke, the text sinks into the panel.
  g_align      CONTINUITY: two manually placed siblings that are 1-6px off
               sharing an edge or centre line. A near-miss reads as a mistake;
               either align them or offset them on purpose.
  g_focal      Two different actions of equal visual weight in one window (same
               size, same saturation): the page has no focal point, so the
               player has to read both. Make one primary.

OPT-OUT. "gestaltOk": ["proximity", "region", ...] on the node a warning names
records that the break is a decision (G5's "NEW!" tags break similarity on
purpose). Like "overhang" in verify_ui: a recorded decision, not a muted check.

A check that cannot fail is not a check: --self-test plants each defect into a
copy of the first spec and asserts every check goes red.
"""

from __future__ import annotations

import argparse
import colorsys
import copy
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ui_build  # noqa: E402
import verify_ui  # noqa: E402

# Proximity: between-group gap must be this many times the within-group gap.
# A design rule of thumb (no study gives a number); 1.5 is the smallest ratio
# that reads as two groups at a glance in the eight reference games.
PROX_RATIO = 1.5
# A caption's nearer neighbour must be at least this much nearer than the next.
CAPTION_RATIO = 1.25
CAPTION_REACH = 48          # px; further than this a label is not a caption
ALIGN_MISS = (1.0, 6.0)     # px; a near-miss alignment, in reference pixels
ALIGN_MIN_SIZE = 16         # px; ignore slivers and dots
SIM_HEIGHT_TOL = 0.15       # same-role buttons may differ in height by this much
FOCAL_TOL = 0.15            # two actions within 15% salience = no focal point
MIN_CONTRAST = 3.0          # WCAG large-text ratio
SCRIM_COVER = 0.90          # share of the screen a scrim must cover

# Role words, matched against the CamelCase words of the name and the caption.
# "back" is deliberately absent: Spectate's BACK/NEXT arrows are navigation,
# and counting BACK as a close made them "inconsistent" with the red X.
# CLOSE (the corner X) and DECLINE ("No thanks") are different jobs with
# different shapes on purpose, so they are compared separately.
ROLES = {
    "close": {"close", "exit"},   # plus a caption that is exactly "X" (see role_of)
    "decline": {"cancel", "dismiss", "no", "nope", "later", "skip", "decline"},
    "danger": {"delete", "reset", "sell", "release", "remove", "leave", "quit"},
    "buy": {"buy", "purchase", "robux", "gamepass", "pass"},
    "confirm": {"claim", "confirm", "accept", "yes", "collect", "redeem", "ok", "okay", "start", "play", "go"},
}
GO_ROLES = {"buy", "confirm"}
STOP_ROLES = {"close", "decline", "danger"}
# A window smaller than this share of the screen is a card or a toast, not a
# dialog: it is MEANT to leave the world visible (QuickCheck's 470x112 ask).
WINDOW_MIN = 0.20


def words(text: str) -> list[str]:
    parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", str(text))
    return [p.lower() for p in parts]


def label_texts(node):
    s = node.spec
    out = []
    t = str(s.get("text", ""))
    if t and t not in ("--", "<unbound>"):
        out.append(t)
    for c in node.children:
        if c.spec.get("type") == "label":
            out += label_texts(c)
    return out


def role_of(node) -> str | None:
    s = node.spec
    if s.get("role"):
        return s["role"]
    name_words = words(s.get("name", ""))
    # The LAST word of a name is its job: ShopTwoXCashBuy is a buy button,
    # CloseIcon is not a button at all. Captions count too ("CLAIM!").
    # Only SHORT captions: "3. JOIN our group - Tap to join" is a description,
    # and its words made a join row a "confirm" button.
    # "x" alone is NOT a keyword: "x1" / "BuyX1" is buy-one, not close
    # (a real false alarm). Only a caption that IS an X closes.
    texts = label_texts(node)
    if any(t.strip() in ("X", "x", "✕", "✖", "×") for t in texts):
        return "close"
    alpha = [w for w in name_words if not w.isdigit()]
    cands = alpha[-1:] + [w for t in texts if len(t) <= 18 for w in words(t)]
    for w in cands:
        for role, keys in ROLES.items():
            if w in keys:
                return role
    return None


def rgb_of(value, palette):
    col = ui_build.resolve_colour(value, palette)
    return col[1] if col else None


def hue_class(rgb) -> str | None:
    if rgb is None:
        return None
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    deg = h * 360
    if s < 0.35 or v < 0.30:
        return None
    if 75 <= deg <= 165:
        return "green"
    if (deg <= 14 or deg >= 348) and s >= 0.45:
        return "red"
    return None


def lum(rgb):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def is_surface(s) -> bool:
    kind = s.get("type", "frame")
    if kind in ("panel", "button"):
        return True
    return kind == "frame" and bool(s.get("colour")) and not s.get("transparent")


def name(s) -> str:
    return s.get("name") or s.get("type", "element")


def gap_between(a, b) -> float:
    """Edge-to-edge distance between two rects; negative when they overlap."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    dx = max(bx - (ax + aw), ax - (bx + bw))
    dy = max(by - (ay + ah), ay - (by + bh))
    if dx > 0 and dy > 0:
        return (dx * dx + dy * dy) ** 0.5
    return max(dx, dy)


def live(n) -> bool:
    s = n.spec
    return not (s.get("visible") is False or s.get("modal"))


def internal_gap(node):
    """How far apart a group's own members sit."""
    lay = node.spec.get("layout")
    if lay:
        g = lay.get("gap", 8)
        return max(g) if isinstance(g, (list, tuple)) else g
    kids = [k for k in node.children if live(k)]
    if len(kids) < 2:
        return None
    best = []
    for i, a in enumerate(kids):
        ds = [gap_between(a.rect, b.rect) for j, b in enumerate(kids) if j != i]
        ds = [d for d in ds if d >= 0]
        if ds:
            best.append(min(ds))
    # The MEDIAN nearest-neighbour gap is the group's spacing. The max was tried
    # first and one stray label 74px from everything made every group "loose".
    best.sort()
    return best[len(best) // 2] if best else None


def visible_lines(n, axis):
    """Edges a player can SEE, so alignment is only judged on those.

    A transparent frame draws nothing, and a label's box is invisible: only its
    text's anchor edge (left/centre/right by align) and its vertical centre show.
    Comparing invisible boxes made 85 warnings on one page (DummyDex, 2026-11-16).
    """
    s = n.spec
    x, y, w, h = n.rect
    kind = s.get("type", "frame")
    if kind == "frame" and not is_surface(s):
        return []
    if axis == "x":   # vertical lines, for elements stacked in a column
        if kind == "label":
            a = s.get("align", "center")
            return [x] if a == "left" else [x + w] if a == "right" else [x + w / 2]
        return [x, x + w / 2, x + w]
    if kind == "label":
        return [y + h / 2]
    return [y, y + h / 2, y + h]


def check(spec, theme, path):
    issues = []
    palette = theme.get("palette", {})

    def add(code, node_spec, msg):
        if code[2:] in (node_spec.get("gestaltOk") or []):
            return
        issues.append({"level": "warn", "check": code, "where": path, "msg": msg})

    ref = spec.get("resolution", [1280, 720])
    root = verify_ui.rects(spec, theme, ref)
    parent = {}
    nodes = []

    def index(n, p, in_scroll=False):
        nodes.append((n, p, in_scroll))
        sc = in_scroll or bool(n.spec.get("scroll"))
        for c in n.children:
            parent[id(c)] = n
            index(c, n, sc)
    for c in root.children:
        index(c, None)

    def ancestors(n):
        p = parent.get(id(n))
        while p is not None:
            yield p
            p = parent.get(id(p))

    buttons = [(n, sc) for n, _, sc in nodes if n.spec.get("type") == "button" and live(n)]

    # ---------------------------------------------------------------- colour
    # A PAINTABLE face is recoloured by code at runtime (grey while locked), so
    # its design colour says nothing about what the player sees.
    for n, _ in buttons:
        if n.spec.get("paintable"):
            continue
        r = role_of(n)
        hc = hue_class(rgb_of(n.spec.get("colour"), palette))
        if r in STOP_ROLES and hc == "green":
            add("g_colour", n.spec, f"{name(n.spec)} is a {r} button coloured green; "
                "green reads as buy/confirm in every reference game")
        if r in GO_ROLES and hc == "red":
            add("g_colour", n.spec, f"{name(n.spec)} is a {r} button coloured red; "
                "red reads as close/danger, so players hesitate on it")

    # ------------------------------------------------------------ similarity
    by_role = {}
    for n, _ in buttons:
        r = role_of(n)
        if r:
            by_role.setdefault(r, []).append(n)
    for r, group in by_role.items():
        if len(group) < 2:
            continue
        cols = {}
        for n in group:
            if n.spec.get("paintable"):
                continue
            rgb = rgb_of(n.spec.get("colour"), palette)
            cols.setdefault(rgb, []).append(name(n.spec))
        if len(cols) > 1:
            odd = min(cols.values(), key=len)
            add("g_similarity", group[0].spec,
                f"{len(group)} '{r}' buttons use {len(cols)} colours; the odd one out "
                f"({', '.join(odd[:3])}) reads as a different action")
        corners = {n.spec.get("corner", theme.get("corner")) for n in group}
        if len(corners) > 1:
            add("g_similarity", group[0].spec,
                f"'{r}' buttons use {len(corners)} corner radii {sorted(map(str, corners))}")
        hs = [n.rect[3] for n in group]
        if max(hs) > min(hs) * (1 + SIM_HEIGHT_TOL):
            tall = max(group, key=lambda n: n.rect[3])
            short = min(group, key=lambda n: n.rect[3])
            add("g_similarity", group[0].spec,
                f"'{r}' buttons range {min(hs):.0f}-{max(hs):.0f}px tall "
                f"({name(short.spec)} vs {name(tall.spec)}); same job, same size")

    for n, _, _ in nodes:
        if not n.spec.get("layout"):
            continue
        sib = [k for k in n.children if k.spec.get("type") == "button" and live(k)]
        if len(sib) < 2:
            continue
        sizes = {(round(k.rect[2]), round(k.rect[3])) for k in sib}
        corners = {k.spec.get("corner", theme.get("corner")) for k in sib}
        if len(corners) > 1 or len({h for _, h in sizes}) > 1:
            add("g_similarity", n.spec,
                f"buttons in {name(n.spec)} (one row/stack) differ in "
                f"{'corner' if len(corners) > 1 else 'height'}: {sorted(sizes)}; "
                "a nav stack reads as one set only if every member has one shape")

    # ---------------------------------------------------------------- region
    owners = {}
    for n, _ in buttons:
        if role_of(n) != "buy":
            continue
        for a in ancestors(n):
            if is_surface(a.spec):
                owners.setdefault(id(a), (a, []))[1].append(n)
                break
    for a, group in owners.values():
        if len(group) >= 2:
            add("g_region", a.spec,
                f"{len(group)} purchase buttons share one surface ({name(a.spec)}: "
                f"{', '.join(name(g.spec) for g in group[:4])}); give each offer its own "
                "card, or mark gestaltOk ['region'] if they are tiers of one product")

    # ---------------------------------------------------- modal: scrim, header
    screen = ref[0] * ref[1]
    for n, _, _ in nodes:
        if not n.spec.get("modal"):
            continue
        # The modal flag sits either on a page frame holding scrim + window
        # (one game's layout) or on the WINDOW itself with the scrim as its
        # sibling (another's). Both are searched, or every page of the second
        # kind was "missing" a scrim it has.
        desc = [d for d in ui_build.walk(n) if d is not n]
        p = parent.get(id(n))
        sibs = [c for c in (p.children if p is not None else root.children) if c is not n]
        if n.spec.get("type") == "panel":
            win = n
        else:
            panels = [d for d in desc if d.spec.get("type") == "panel"
                      and d.rect[2] * d.rect[3] < SCRIM_COVER * screen]
            if not panels:
                continue
            win = max(panels, key=lambda d: d.rect[2] * d.rect[3])
        if win.rect[2] * win.rect[3] < WINDOW_MIN * screen:
            continue  # a card, a pip or a HUD slot, not a dialog
        desc = desc + sibs
        scrim = any(
            is_surface(d.spec) and float(d.spec.get("alpha", 0)) < 0.95
            and d.rect[2] * d.rect[3] >= SCRIM_COVER * screen
            and d.spec.get("type") != "button"
            for d in desc)
        if not scrim:
            add("g_scrim", n.spec,
                f"modal {name(n.spec)} has no full-screen dim frame behind it; the 3D "
                "world competes with the window (figure-ground)")
        wx, wy, ww, wh = win.rect
        header = False
        for d in ui_build.walk(win):
            if d is win or not is_surface(d.spec) or d.spec.get("type") == "button":
                continue
            x, y, w, h = d.rect
            has_text = any(k.spec.get("type") == "label" for k in ui_build.walk(d))
            if has_text and w >= 0.5 * ww and y <= wy + 0.15 * wh and h <= 0.3 * wh:
                header = True
                break
        if not header:
            add("g_header", win.spec,
                f"window {name(win.spec)} has no header band (a filled strip across "
                "the top holding the title); title and content share one region")

        # ------------------------------------------------------------- focal
        acts = [b for b in ui_build.walk(win) if b.spec.get("type") == "button"
                and live(b) and role_of(b) not in ("close",)]
        acts = [b for b in acts if not any(a.spec.get("scroll") for a in ancestors(b))]
        weighted = []
        for b in acts:
            rgb = rgb_of(b.spec.get("colour"), palette) or (128, 128, 128)
            sat = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[1]
            weighted.append((b.rect[2] * b.rect[3] * (0.4 + sat), b, rgb))
        weighted.sort(key=lambda t: -t[0])
        if len(weighted) >= 2:
            (w1, b1, c1), (w2, b2, c2) = weighted[:2]
            r1, r2 = role_of(b1), role_of(b2)
            if w2 >= w1 * (1 - FOCAL_TOL) and (r1 != r2 or r1 is None) and c1 != c2:
                add("g_focal", win.spec,
                    f"{name(b1.spec)} and {name(b2.spec)} carry the same visual weight "
                    f"in {name(win.spec)}; no single focal point, so the player reads both. "
                    "Make one primary (bigger or more saturated)")

    # ------------------------------------------------- per-container checks
    for n, _, in_scroll in nodes:
        s = n.spec
        kids = [k for k in n.children if live(k) and not k.spec.get("overhang")]

        # proximity: transparent groups, distance is the only grouping cue.
        # A group whose members are mostly CARDS (leaderboard rows, achievement
        # rows) is held together by region and similarity, not distance; its
        # row gap is not "internal spacing" (FlingRecords, DummyDex: 2026-11-16).
        def by_distance(k):
            members = [c for c in k.children if live(c)]
            cards = sum(1 for c in members if is_surface(c.spec))
            return len(members) >= 2 and cards * 2 <= len(members)
        groups = [k for k in kids if not is_surface(k.spec) and by_distance(k)]
        if len(groups) >= 2:
            lay = s.get("layout")
            if lay and lay.get("type") != "grid":
                # Only NEIGHBOURING groups can merge. Two rows with a section
                # title between them are already separated by it.
                adj = any(kids[i] in groups and kids[i + 1] in groups
                          for i in range(len(kids) - 1))
                between = lay.get("gap", 8) if adj else None
            else:
                ds = [gap_between(a.rect, b.rect) for i, a in enumerate(groups)
                      for b in groups[i + 1:]]
                ds = [d for d in ds if d >= 0]
                between = min(ds) if ds else None
            within = [g for g in (internal_gap(k) for k in groups) if g is not None]
            if between is not None and within and between < PROX_RATIO * max(within):
                add("g_proximity", s,
                    f"groups in {name(s)} sit {between:.0f}px apart but their members "
                    f"sit up to {max(within):.0f}px apart inside; the groups merge. "
                    f"Make the outer gap at least {PROX_RATIO * max(within):.0f}px, or "
                    "put each group on a surface")

        # caption ownership
        # A CAPTION is a short name for an icon or button ("Speed", "Index").
        # Descriptions and bound values are not captions: they sit inside a card
        # whose region already owns them.
        for lab in kids:
            ls = lab.spec
            txt = str(ls.get("text", ""))
            if (ls.get("type") != "label" or ls.get("wrap") or ls.get("bind")
                    or not txt or txt in ("--", "<unbound>") or len(txt) > 18
                    # "+" between Fusion's two slots is an operator, MEANT to
                    # sit between them. A caption has words.
                    or len(re.findall(r"[A-Za-z]", txt)) < 2):
                continue
            others = [(gap_between(lab.rect, k.rect), k) for k in kids
                      if k is not lab and k.spec.get("type") in ("icon", "button")]
            others = sorted([(d, k) for d, k in others if 0 <= d <= CAPTION_REACH],
                            key=lambda t: t[0])
            if len(others) >= 2:
                (d1, k1), (d2, k2) = others[:2]
                # A title ABOVE two buttons names both of them (QuickWhy's
                # question over its answers). It is ambiguous only when it sits
                # BETWEEN them, one neighbour on each side.
                def side(k):
                    lx, ly, lw, lh = lab.rect
                    x, y, w, h = k.rect
                    if x >= lx + lw:
                        return "x+"
                    if x + w <= lx:
                        return "x-"
                    return "y+" if y >= ly + lh else "y-"
                s1, s2 = side(k1), side(k2)
                between_them = s1[0] == s2[0] and s1 != s2
                if between_them and d2 < max(d1, 1) * CAPTION_RATIO:
                    add("g_caption", lab.spec,
                        f"label {name(lab.spec)} is {d1:.0f}px from {name(k1.spec)} and "
                        f"{d2:.0f}px from {name(k2.spec)}; it belongs to neither. Move it "
                        "clearly closer to the one it describes")

        # A SECTION TITLE in a vertical list sits exactly as far from the block
        # above as from the block it names, so it floats between them. Good shop
        # pages pull the title down onto its section.
        lay = s.get("layout")
        if lay and lay.get("type") == "list" and lay.get("dir", "y") == "y":
            for i in range(1, len(kids) - 1):
                lab = kids[i]
                txt = str(lab.spec.get("text", ""))
                if (lab.spec.get("type") == "label" and not lab.spec.get("bind")
                        and txt not in ("--", "<unbound>")
                        and len(re.findall(r"[A-Za-z]", txt)) >= 2
                        and kids[i - 1].spec.get("type") != "label"
                        and kids[i + 1].spec.get("type") != "label"):
                    add("g_caption", lab.spec,
                        f"section title {name(lab.spec)} is {lay.get('gap', 8)}px from the "
                        f"block above and {lay.get('gap', 8)}px from the block it names; "
                        "pull it onto its section (bigger gap above, smaller below)")

        # continuity: near-miss alignment between manually placed siblings
        if not s.get("layout"):
            placed = [k for k in kids if k.rect[2] >= ALIGN_MIN_SIZE
                      and k.rect[3] >= ALIGN_MIN_SIZE]
            # PEERS only (panel/panel, button/button, icon/icon, label/label):
            # an icon beside a two-line text block is not meant to share its
            # edges, and min() over three lines finds a 3px coincidence there.
            for i, a in enumerate(placed):
                ax, ay, aw, ah = a.rect
                for b in placed[i + 1:]:
                    if a.spec.get("type", "frame") != b.spec.get("type", "frame"):
                        continue
                    bx, by, bw, bh = b.rect
                    row = min(ay + ah, by + bh) - max(ay, by) > 0
                    col = min(ax + aw, bx + bw) - max(ax, bx) > 0
                    if row and not col:
                        la, lb = visible_lines(a, "y"), visible_lines(b, "y")
                        axis = "top/centre/bottom"
                    elif col and not row:
                        la, lb = visible_lines(a, "x"), visible_lines(b, "x")
                        axis = "left/centre/right"
                    else:
                        continue
                    if not la or not lb or len(la) != len(lb):
                        continue
                    d = min(abs(p - q) for p, q in zip(la, lb))
                    if ALIGN_MISS[0] < d <= ALIGN_MISS[1]:
                        add("g_align", a.spec,
                            f"{name(a.spec)} and {name(b.spec)} in {name(s)} miss sharing a "
                            f"{axis} line by {d:.0f}px; align them or offset them on purpose")

    # ------------------------------------------------------------- contrast
    for n, _, _ in nodes:
        sp = n.spec
        if sp.get("type") not in ("label", "button") or not str(sp.get("text", "")):
            continue
        stroke = sp.get("textStroke", theme.get("textStroke", 0))
        if stroke:
            continue
        ground = n if sp.get("type") == "button" else None
        if ground is None:
            for a in ancestors(n):
                if is_surface(a.spec):
                    ground = a
                    break
        if ground is None:
            continue  # text on the world: verify_text_strokes owns that
        bg = rgb_of(ground.spec.get("colour", "panel"), palette)
        fg = rgb_of(sp.get("textColour", "#FFFFFF"), palette)
        if bg and fg and contrast(fg, bg) < MIN_CONTRAST:
            add("g_contrast", sp,
                f"{name(sp)} text is {contrast(fg, bg):.1f}:1 against {name(ground.spec)} "
                f"with no stroke (minimum {MIN_CONTRAST}:1); it sinks into the surface")

    # One line per finding. A template repeated 26 times (Ach1..Ach26) is ONE
    # design decision, so numbered copies fold into the first with a count.
    folded, order = {}, []
    for i in issues:
        key = (i["check"], re.sub(r"\d+", "#", i["msg"]))
        if key not in folded:
            folded[key] = [i, 0]
            order.append(key)
        folded[key][1] += 1
    out = []
    for key in order:
        i, n = folded[key]
        if n > 1:
            i = dict(i, msg=i["msg"] + f"  (x{n} repeated rows)")
        out.append(i)
    return out


def run(paths, strict):
    total = []
    for p in paths:
        spec, theme = verify_ui.load(p)
        if spec is None:
            continue
        ui_build.set_style(theme)
        issues = check(spec, theme, p.name)
        if strict:
            for i in issues:
                i["level"] = "fail"
        total += issues
        print(f"\n{p.name}: {len(issues)} gestalt warning(s)")
        for i in issues:
            print(f"  [{i['level']:<4}] {i['check']:<12} {i['msg']}")
    return total


def self_test(base: Path) -> int:
    spec, theme = verify_ui.load(base)
    ui_build.set_style(theme)
    baseline = {i["check"] for i in check(spec, theme, "baseline")}
    cases = {}

    def sab(fn):
        s = copy.deepcopy(spec)
        fn(s)
        return s

    def btn(nm, col, x, y, w=180, h=70, **kw):
        return {"type": "button", "name": nm, "colour": col, "size": [0, w, 0, h],
                "pos": [0, x, 0, y], **kw}

    def lbl(nm, text, x, y, w=120, h=30, **kw):
        return {"type": "label", "name": nm, "text": text, "size": [0, w, 0, h],
                "pos": [0, x, 0, y], **kw}

    # Each sabotage is a modal so the window-level checks have a window to read.
    def modal(children, scrim=True, header=True):
        win = {"type": "panel", "name": "SabWindow", "colour": "#2B3A67",
               "size": [0, 900, 0, 600], "pos": [0, 190, 0, 60], "children": []}
        if header:
            win["children"].append({"type": "panel", "name": "SabHeader",
                                    "colour": "#FFC83D", "size": [1, 0, 0, 70],
                                    "children": [lbl("SabTitle", "SHOP", 0, 0, 300, 60)]})
        win["children"] += children
        kids = ([{"type": "frame", "name": "SabScrim", "colour": "#000000",
                  "alpha": 0.5, "size": [1, 0, 1, 0]}] if scrim else []) + [win]
        return {"type": "frame", "name": "SabPage", "modal": True, "transparent": True,
                "size": [1, 0, 1, 0], "children": kids}

    cases["g_colour"] = sab(lambda s: s["children"].append(modal([
        btn("SabClose", "#2FB84A", 700, 100)])))
    cases["g_similarity"] = sab(lambda s: s["children"].append(modal([
        btn("SabAlphaBuy", "#2FB84A", 40, 100), btn("SabBetaBuy", "#2A9CF0", 40, 300)])))
    cases["g_region"] = sab(lambda s: s["children"].append(modal([
        {"type": "panel", "name": "SabCard", "colour": "#3A4390",
         "size": [0, 600, 0, 300], "pos": [0, 40, 0, 120], "children": [
             btn("SabOneBuy", "#2FB84A", 20, 20), btn("SabTwoBuy", "#2FB84A", 20, 150)]}])))
    cases["g_scrim"] = sab(lambda s: s["children"].append(modal([], scrim=False)))
    cases["g_header"] = sab(lambda s: s["children"].append(modal([], header=False)))
    cases["g_focal"] = sab(lambda s: s["children"].append(modal([
        btn("SabClaim", "#2FB84A", 40, 400, 300, 90),
        btn("SabTrade", "#2A9CF0", 400, 400, 300, 90)])))
    cases["g_contrast"] = sab(lambda s: s["children"].append(modal([
        {"type": "panel", "name": "SabMurky", "colour": "#2B3A67",
         "size": [0, 400, 0, 100], "pos": [0, 40, 0, 120], "children": [
             lbl("SabDim", "hard to read", 10, 10, 300, 60,
                 textColour="#3B4A80", textStroke=0)]}])))

    def prox(s):
        def grp(nm, x):
            return {"type": "frame", "name": nm, "transparent": True,
                    "size": [0, 200, 0, 40], "pos": [0, x, 0, 600],
                    "layout": {"type": "list", "dir": "x", "gap": 20},
                    "children": [{"type": "icon", "icon": "x", "size": [0, 40, 0, 40]},
                                 lbl(nm + "L", "100", 0, 0, 100, 40)]}
        s["children"].append({"type": "frame", "name": "SabStrip", "transparent": True,
                              "size": [0, 900, 0, 100], "pos": [0, 0, 0, 0],
                              "children": [grp("SabGemA", 20), grp("SabGemB", 230)]})
    cases["g_proximity"] = sab(prox)

    cases["g_caption"] = sab(lambda s: s["children"].append(
        {"type": "frame", "name": "SabRow", "transparent": True,
         "size": [0, 500, 0, 80], "pos": [0, 20, 0, 600], "children": [
             {"type": "icon", "icon": "x", "size": [0, 50, 0, 50], "pos": [0, 0, 0, 0]},
             lbl("SabFloating", "Speed", 70, 10, 100, 30),
             {"type": "icon", "icon": "x", "size": [0, 50, 0, 50], "pos": [0, 190, 0, 0]}]}))
    cases["g_align"] = sab(lambda s: s["children"].append(
        {"type": "frame", "name": "SabLine", "transparent": True,
         "size": [0, 500, 0, 100], "pos": [0, 20, 0, 500], "children": [
             {"type": "panel", "name": "SabLeft", "colour": "#2B3A67",
              "size": [0, 100, 0, 60], "pos": [0, 0, 0, 0]},
             {"type": "panel", "name": "SabRight", "colour": "#2B3A67",
              "size": [0, 100, 0, 60], "pos": [0, 140, 0, 4]}]}))

    bad = 0
    for code, s in cases.items():
        # The warning must NAME the planted defect ("Sab..."): a check the clean
        # spec already trips would otherwise pass without proving anything.
        ok = any(i["check"] == code and "Sab" in i["msg"]
                 for i in check(s, theme, f"sabotage:{code}"))
        print(f"  {'PASS' if ok else 'MISS'}  {code:<12} "
              f"{'' if ok else 'sabotage did not trip the check'}")
        bad += 0 if ok else 1

    # The opt-out must actually silence: mark the colour sabotage as decided.
    s = copy.deepcopy(cases["g_colour"])
    s["children"][-1]["children"][1]["children"][-1]["gestaltOk"] = ["colour"]
    silenced = "g_colour" not in {i["check"] for i in check(s, theme, "optout")} \
        or "g_colour" in baseline
    print(f"  {'PASS' if silenced else 'MISS'}  {'gestaltOk':<12} "
          f"{'' if silenced else 'opt-out did not silence the warning'}")
    return bad + (0 if silenced else 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    paths = [Path(p) for p in args.specs]
    if args.self_test:
        print("self-test: each gestalt check must go red on a sabotaged copy")
        bad = self_test(paths[0])
        print(f"\n{'self-test PASSED' if not bad else f'self-test FAILED ({bad})'}")
        return 1 if bad else 0
    issues = run(paths, args.strict)
    print(f"\n{len(paths)} specs, {len(issues)} gestalt warning(s)")
    return 1 if (args.strict and issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
