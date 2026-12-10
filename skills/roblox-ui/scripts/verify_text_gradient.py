#!/usr/bin/env python3
"""Fail any .model.json where a UIGradient sits directly on a TEXT object.

    python verify_text_gradient.py src/StarterGui/*.model.json

THE DEFECT (found in a real build): a UIGradient on a
TextLabel/TextButton/TextBox tints the object's TEXT as well as its background.
The builder lit button faces with a near-black panel gradient over a white
BackgroundColor3, and on a face that owns its own Text (ReadyButton) the cream
caption was multiplied to near-black: the Ready button rendered in play as an
empty box. The PNG mockup draws text unmultiplied, and verify_ui.py, the label
gate and the stroke check all passed, so only a live look found it.

A gradient whose every keypoint is white is harmless (it only carries a
transparency or rotation) and is allowed. Exit 1 on any other.
"""
from __future__ import annotations

import argparse
import json
import sys

TEXT = {"TextLabel", "TextButton", "TextBox"}


def tinting(grad: dict) -> bool:
    seq = (grad.get("properties") or {}).get("Color")
    if not isinstance(seq, dict):
        return False  # default ColorSequence is white
    kps = (seq.get("ColorSequence") or {}).get("keypoints") or []
    return any(min(k.get("color", [1, 1, 1])) < 0.999 for k in kps)


def walk(node: dict, path: str, bad: list[str]) -> None:
    name = node.get("name", "?")
    here = f"{path}/{name}"
    kids = node.get("children") or []
    if node.get("className") in TEXT:
        for k in kids:
            if k.get("className") == "UIGradient" and tinting(k):
                bad.append(f"{here} ({node['className']}) has tinting UIGradient '{k.get('name')}'")
    for k in kids:
        walk(k, here, bad)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    bad: list[str] = []
    for f in a.files:
        walk(json.load(open(f, encoding="utf8")), f, bad)
    for b in bad:
        print("FAIL", b)
    print(f"{'FAIL' if bad else 'PASS'}: {len(bad)} text object(s) tinted by a gradient in {len(a.files)} file(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
