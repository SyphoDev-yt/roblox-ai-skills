#!/usr/bin/env python3
"""Fail any UIStroke on a text object that is not in Contextual mode.

DEFECT IT EXISTS FOR (found in a real build): ui_build.py emitted
every text outline with ApplyStrokeMode=Border. On a TextLabel/TextButton that
strokes the RECTANGLE, so in play each outlined label (e.g. "[Q] Throw Seed")
sat inside a dark box. The PNG mockup draws text outlines itself, so it looked
right, and verify_ui.py (which reads the spec) could not see it. This reads the
SHIPPED .model.json files instead.

NARROWED later: a Border stroke on a text object whose OWN
background is visible (BackgroundTransparency < 1) is a surface outline, not a text
outline - a self-faced TextButton that carries its caption as its own Text
(ui_build "ownText") has exactly that, and the box IS what it means to stroke.
Those are allowed; a Border stroke on a see-through text object still fails.

Usage: verify_text_strokes.py --ui src/ui      (exit 1 on any offender)
"""
import argparse, glob, json, os, sys

TEXT = {"TextLabel", "TextButton", "TextBox"}


def g(n, k):  # Rojo .model.json is lowercase (name/className/...); accept both
    return n.get(k[0].lower() + k[1:], n.get(k))


SEEN = {"text": 0}


def surface(n):
    t = (g(n, "Properties") or {}).get("BackgroundTransparency", 0)
    return isinstance(t, (int, float)) and t < 1


def walk(node, path, parent_cls, bad):
    for c in g(node, "Children") or []:
        p = f"{path}/{g(c, 'Name') or '?'}"
        cls = g(c, "ClassName")
        if cls in TEXT:
            SEEN["text"] += 1
        if cls == "UIStroke" and parent_cls in TEXT and not surface(node):
            mode = json.dumps((g(c, "Properties") or {}).get("ApplyStrokeMode", "Contextual"))
            if "Contextual" not in mode:
                bad.append(f"{p}  ApplyStrokeMode={mode}")
        walk(c, p, cls, bad)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ui", required=True, help="folder of .model.json screens")
    a = ap.parse_args()
    bad = []
    files = sorted(glob.glob(os.path.join(a.ui, "*.model.json")))
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        walk(d, os.path.basename(f), g(d, "ClassName"), bad)
    for b in bad[:40]:
        print("FAIL", b)
    print(f"{len(files)} screens, {SEEN['text']} text objects, {len(bad)} text strokes not Contextual")
    if not files or not SEEN["text"]:
        print("FAIL found no text objects: the verifier did not find its own target")
        return 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
