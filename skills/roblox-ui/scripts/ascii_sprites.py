#!/usr/bin/env python3
"""Check and preview ASCII pixel sprites kept in a Luau data module (one character per pixel).

    python ascii_sprites.py check   <Sprites.luau>              # exit 1 on a bad row
    python ascii_sprites.py sheet   <Sprites.luau> --out sheet.png [--scale 8]
    python ascii_sprites.py fix     <Sprites.luau>              # replace look-alike non-ASCII letters

Why this exists (found in a pixel-art game): the game's sprites are rows of characters that
game code blits with string.sub, one byte per pixel. A hand-typed Cyrillic 'o' looks identical in an editor,
is two bytes, and shifts every pixel after it in that row: the sprite renders torn and no code gate sees it.
`check` fails on any non-ASCII byte and on rows of unequal length inside one sprite; `sheet` draws every
sprite it finds so a person (or the model) can actually look at the art before it ships.

A "sprite" is any Luau array of 3 or more consecutive quoted strings of the same field. Colours for the
sheet come from a palette given as --palette key=RRGGBB ..., with sensible defaults for common letters.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LOOKALIKE = {"о": "o", "г": "g", "с": "c", "е": "e", "а": "a", "р": "p",
             "х": "x", "у": "y", "і": "i", "ѕ": "s", "О": "O", "С": "C"}

DEFAULT = {"o": "1A1A2E", "w": "FFFFFF", "y": "FFB800", "b": "2DA8FF", "r": "E23B4E", "g": "7AD13A",
           "d": "8A5A2B", "p": "3B4A6B", "c": "BFEFFF", "k": "101018", "s": "F2C6A0", "S": "D9A57E",
           "u": "2D6BE0", "U": "2456B8", "h": "5A3A22", "t": "E2574C"}

BLOCK = re.compile(r"(\w+)\s*=\s*\{\s*((?:\"[^\"\n]*\",\s*){3,})\}", re.S)


def sprites(text: str):
    for m in BLOCK.finditer(text):
        rows = re.findall(r"\"([^\"\n]*)\"", m.group(2))
        line = text.count("\n", 0, m.start()) + 1
        yield m.group(1), rows, line


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["check", "sheet", "fix"])
    ap.add_argument("file")
    ap.add_argument("--out", default="sprites_sheet.png")
    ap.add_argument("--scale", type=int, default=8)
    ap.add_argument("--palette", nargs="*", default=[])
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # a bad row is printed, and it is not ASCII
    path = Path(a.file)
    text = path.read_text(encoding="utf-8")

    if a.cmd == "fix":
        fixed = text
        n = 0
        for bad, good in LOOKALIKE.items():
            n += fixed.count(bad)
            fixed = fixed.replace(bad, good)
        path.write_bytes(fixed.encode("utf-8"))
        print(f"replaced {n} look-alike character(s)")
        return 0

    found = list(sprites(text))
    if not found:
        print("FAIL no sprites found (a verifier that cannot find its target must fail)")
        return 1
    problems = []
    for name, rows, line in found:
        widths = {len(r) for r in rows}
        if len(widths) != 1:
            problems.append(f"{name} (line {line}): rows of unequal length {sorted(len(r) for r in rows)}")
        for i, r in enumerate(rows):
            if any(ord(ch) > 126 for ch in r):
                problems.append(f"{name} (line {line}) row {i + 1}: non-ASCII character in {r!r}")
    if a.cmd == "check":
        for p in problems:
            print("FAIL", p)
        print(f"{len(found)} sprites, {len(problems)} problem(s)")
        return 1 if problems else 0

    from PIL import Image, ImageDraw

    pal = dict(DEFAULT)
    for kv in a.palette:
        k, v = kv.split("=")
        pal[k] = v
    s = a.scale
    pad = 12
    cols = 8
    cell_w = max(max(len(r) for r in rows) for _, rows, _ in found) * s + pad
    cell_h = max(len(rows) for _, rows, _ in found) * s + pad + 14
    n_rows = (len(found) + cols - 1) // cols
    img = Image.new("RGB", (cols * cell_w + pad, n_rows * cell_h + pad), (58, 66, 84))
    d = ImageDraw.Draw(img)
    for idx, (name, rows, _) in enumerate(found):
        ox = pad + (idx % cols) * cell_w
        oy = pad + (idx // cols) * cell_h
        d.text((ox, oy), name, fill=(230, 230, 230))
        for y, r in enumerate(rows):
            for x, ch in enumerate(r):
                hexc = pal.get(ch)
                if ch != "." and hexc:
                    c = tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4))
                    d.rectangle([ox + x * s, oy + 14 + y * s, ox + x * s + s - 1, oy + 14 + y * s + s - 1], fill=c)
                elif ch != ".":
                    d.rectangle([ox + x * s, oy + 14 + y * s, ox + x * s + s - 1, oy + 14 + y * s + s - 1], fill=(255, 0, 255))
    img.save(a.out)
    print(f"wrote {a.out}: {len(found)} sprites, {len(problems)} problem(s)")
    for p in problems:
        print("FAIL", p)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
