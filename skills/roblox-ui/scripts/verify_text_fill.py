"""Text that is SMALL FOR ITS PANEL - the gate for "tiny writing in a big box".

    python verify_text_fill.py specs/*.json [--min-w 0.6] [--min-h 0.5] [--all]

THE DEFECT (live 7-player playtest): "make panels that
contain writing have the writing approximate to the panel size so there's no
small text compared to the panel". Banners 600x64 carried 27px text, the battle
log 600x80 carried a 24px cap, the hint 640x64 a 22px one. Every one of them
passed verify_ui, because text_fit only asks whether text got TOO SMALL TO READ
(a shrink measurement). Nothing asked the opposite question - whether the panel
is far bigger than what it holds. A legible label floating in a big panel looks
like a layout nobody finished.

WHAT IT MEASURES, at the reference resolution, with the real font and the same
shrink-to-fit maths as verify_ui (ui_build.fit_text_size):

  A TEXT CONTAINER is a panel or an opaque frame (never a button, never a
  transparent positioning frame) whose subtree holds only
  labels, icons and frames of labels, with at least one label. Its PRIMARY label
  is the largest label by box area - the text the container exists to show.

  For every string that label can show (static text and every "samples" entry;
  the <unbound> sentinel is skipped) the rendered ink block is measured. The
  container FAILS when its LONGEST string uses less than --min-w of the
  container's inner width AND less than --min-h of its inner height: room to grow
  on both axes means either the text should be bigger or the panel smaller.

Only the longest string is judged, because a short sample ("Tap!") is SUPPOSED
to leave room - that is what the label's MaxTextSize cap is for.

--all prints every container's numbers, not just failures. --self-test shrinks a
banner's text and asserts the check goes red; a check that cannot fail is not a
check.

Exit 0 clean, 1 any failure.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ui_build  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

_draw = ImageDraw.Draw(Image.new("RGB", (8, 8)))
SENTINEL = "<unbound>"


def load(path: Path):
    spec = json.loads(path.read_text(encoding="utf-8"))
    if "theme" not in spec or "children" not in spec:
        return None, None
    theme = spec["theme"]
    if isinstance(theme, str):
        theme = json.loads(ui_build.resolve_theme_path(path.parent, theme).read_text(encoding="utf-8"))
    return spec, theme


def text_only(node) -> bool:
    """True when the subtree is labels, icons and plain frames of them."""
    for c in node.children:
        k = c.spec.get("type", "frame")
        if k in ("label", "icon"):
            continue
        if k == "frame" and not c.spec.get("ring") and text_only(c):
            continue
        return False
    return True


def labels(node):
    for c in node.children:
        if c.spec.get("type") == "label":
            yield c
        elif c.spec.get("type", "frame") == "frame":
            yield from labels(c)


def ink(label, txt, theme):
    """(ink width, ink height, fitted px) of txt as Roblox would draw it."""
    s = label.spec
    _, _, w, h = label.rect
    designed = int(h * s.get("textScale", 0.62))
    stroke = int(s.get("textStroke", theme["textStroke"]))
    size = ui_build.fit_text_size(_draw, txt, designed, (w, h), stroke,
                                  wrap=bool(s.get("wrap")))
    font = ui_build.load_font(size)
    if s.get("wrap"):
        lines = ui_build.wrap_lines(_draw, txt, font, max(1, w - 2 * stroke), stroke)
    else:
        lines = [txt]
    widths = []
    for ln in lines:
        bb = _draw.textbbox((0, 0), ln, font=font, stroke_width=stroke)
        widths.append(bb[2] - bb[0])
    ref = _draw.textbbox((0, 0), "Ag", font=font, stroke_width=stroke)
    tall = size * ui_build.LINE_H * (len(lines) - 1) + (ref[3] - ref[1])
    return max(widths), tall, size


def check(spec, theme, name, min_w, min_h, show_all):
    ref = spec.get("resolution", [1280, 720])
    root = ui_build.resolve({"type": "root", "size": [1, 0, 1, 0],
                             "children": spec["children"]}, (0, 0, *ref), theme)
    fails, rows = 0, []
    for node in ui_build.walk(root):
        s = node.spec
        # Only a DRAWN surface can look too big for its text. A transparent frame
        # that only positions labels draws no box, so it is never judged.
        if not node.children or not (s.get("type") == "panel" or (
                s.get("type", "frame") == "frame" and not s.get("transparent"))):
            continue
        if s.get("previewOnly") or not text_only(node):
            continue
        labs = [l for l in labels(node)]
        if not labs:
            continue
        prim = max(labs, key=lambda l: l.rect[2] * l.rect[3])
        texts = [t for t in ([prim.spec.get("text")] + list(prim.spec.get("samples") or []))
                 if t and t != SENTINEL]
        if not texts:
            continue
        pad = s.get("padding", 0)
        iw, ih = node.rect[2] - 2 * pad, node.rect[3] - 2 * pad
        best = max((ink(prim, t, theme) + (t,) for t in texts), key=lambda r: r[0] * r[1])
        tw, th, px, txt = best
        fw, fh = tw / iw, th / ih
        bad = fw < min_w and fh < min_h
        fails += bad
        line = (f"  [{'FAIL' if bad else 'ok  '}] {s.get('name')}/{prim.spec.get('name')}: "
                f"{txt!r} {px}px, ink {tw:.0f}x{th:.0f} in {iw:.0f}x{ih:.0f} "
                f"= {fw:.0%} wide, {fh:.0%} tall")
        if bad or show_all:
            rows.append(line)
    print(f"{name}: {fails} fail")
    for r in rows:
        print(r)
    return fails


def self_test(paths, min_w, min_h) -> int:
    """Sabotage: shrink the primary label of the first container that passes."""
    for p in paths:
        spec, theme = load(p)
        if spec is None:
            continue
        for lab in _iter(spec):
            if lab.get("type") == "label" and lab.get("samples"):
                bad = copy.deepcopy(spec)
                for l2 in _iter(bad):
                    if l2.get("name") == lab.get("name"):
                        l2["textScale"] = 0.12
                if check(bad, theme, f"[self-test] {p.name}", min_w, min_h, False):
                    print("self-test PASS: a shrunk label went red")
                    return 0
    print("self-test FAIL: no sabotage was detected")
    return 1


def _iter(n):
    for c in n.get("children") or []:
        yield c
        yield from _iter(c)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("specs", nargs="+", type=Path)
    ap.add_argument("--min-w", type=float, default=0.6,
                    help="fail when the longest text uses less than this of the width...")
    ap.add_argument("--min-h", type=float, default=0.5,
                    help="...AND less than this of the height")
    ap.add_argument("--all", action="store_true", help="print passing containers too")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test(a.specs, a.min_w, a.min_h)
    total = 0
    for p in a.specs:
        spec, theme = load(p)
        if spec is None:
            continue
        total += check(spec, theme, p.name, a.min_w, a.min_h, a.all)
    print(f"text fill: {total} container(s) with text small for the panel")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
