"""Overlap between DIFFERENT ScreenGuis that are on screen together.

    python verify_screen_stack.py specs/*.json [--gap 8] [--names A B ...]

THE DEFECT it exists for: verify_ui checks one spec at a time, so two screens
drawn at the same moment (HUD + Banners + a PvpInvite popup) can sit on top of
each other and every per-page check stays green. In one build the
invite card had to sit "below the zone label, clear of the top strip" and
the new ObjectivePanel below that, in three different ScreenGuis. That is a
cross-screen measurement and nothing made it.

WHAT IT MEASURES, at the reference resolution: every top-level element of every
"hud" and "overlay" spec (pages and modals bring a scrim and cover everything, so
they are skipped), plus every element named with --names wherever it is nested.
Rects are taken AS DRAWN: grown by the theme stroke on every side and by the
shadow offset below for panels/buttons, the same rule verify_ui uses for
sibling_gap. Hidden elements are included, because "hidden" in a spec means
"shown at runtime". Elements marked "overhang" (full-screen effect layers) are
skipped.

Reports every cross-screen pair closer than --gap px as drawn (overlap is a
negative gap). Exit 1 on any.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ui_build  # noqa: E402


def load(path: Path):
    spec = json.loads(path.read_text(encoding="utf-8"))
    if "theme" not in spec or "children" not in spec:
        return None, None
    theme = spec["theme"]
    if isinstance(theme, str):
        theme = json.loads(ui_build.resolve_theme_path(path.parent, theme).read_text(encoding="utf-8"))
    return spec, theme


def drawn(node, theme):
    x, y, w, h = node.rect
    s = node.spec
    k = s.get("type", "frame")
    st = theme.get("stroke", 0) if k in ("panel", "button") or (
        k == "frame" and not s.get("transparent") and s.get("outline", True)) else 0
    sh = theme.get("shadowOffset", 0) if k in ("panel", "button") and s.get("depth", 1) else 0
    return (x - st, y - st, x + w + st, y + h + st + sh)


def gap(a, b):
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    if dx < 0 and dy < 0:
        return max(dx, dy)          # overlap depth (negative)
    return max(dx, dy)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("specs", nargs="+", type=Path)
    ap.add_argument("--gap", type=float, default=8)
    ap.add_argument("--names", nargs="*", default=[],
                    help="nested element names to include as well as top-level ones")
    a = ap.parse_args()
    items = []
    for p in a.specs:
        spec, theme = load(p)
        if spec is None or spec.get("kind") not in ("hud", "overlay"):
            continue
        if spec.get("kind") == "world" or "billboard" in spec:
            continue
        ref = spec.get("resolution", [1280, 720])
        root = ui_build.resolve({"type": "root", "size": [1, 0, 1, 0],
                                 "children": spec["children"]}, (0, 0, *ref), theme)
        top = {id(n) for n in root.children}
        for n in ui_build.walk(root):
            s = n.spec
            if n is root or s.get("previewOnly") or s.get("overhang"):
                continue
            if id(n) in top or s.get("name") in a.names:
                items.append((spec["name"], s.get("name"), drawn(n, theme)))
    bad = 0
    for i, (sa, na, ra) in enumerate(items):
        for sb, nb, rb in items[i + 1:]:
            if sa == sb:
                continue
            g = gap(ra, rb)
            if g < a.gap:
                bad += 1
                what = f"overlap {-g:.0f}px" if g < 0 else f"{g:.0f}px apart"
                print(f"  [FAIL] {sa}/{na} and {sb}/{nb}: {what} as drawn "
                      f"(minimum {a.gap:.0f})")
    print(f"screen stack: {len(items)} elements, {bad} cross-screen pair(s) too close")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
