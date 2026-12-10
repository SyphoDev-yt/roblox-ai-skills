"""Contact sheet of catalogued assets. usage: python -P tools/sheet.py <lib> <kind:textures|meshes> <use|all> <out.jpg> [n] [cols] [offset]"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

LIB, KIND, USE, OUTP = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 96
COLS = int(sys.argv[6]) if len(sys.argv) > 6 else 12
OFF = int(sys.argv[7]) if len(sys.argv) > 7 else 0
assets = json.load(open(os.path.join(LIB, "assets.json"), encoding="utf8"))[KIND]
items = []
for i, e in assets.items():
    if USE != "all" and USE not in e["uses"]:
        continue
    if not os.path.exists(os.path.join(LIB, ".cache", "tex_hi", i + ".png")):
        continue
    items.append((e["count"], i, e))
items.sort(key=lambda x: -x[0])
items = items[OFF:OFF + N]
C = 150
rows = (len(items) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * C, rows * (C + 30)), (38, 38, 44))
dr = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("arial.ttf", 11)
except Exception:
    font = ImageFont.load_default()
for k, (cnt, i, e) in enumerate(items):
    x, y = (k % COLS) * C, (k // COLS) * (C + 30)
    im = Image.open(os.path.join(LIB, ".cache", "tex_hi", i + ".png")).convert("RGBA").resize((C - 6, C - 6), Image.LANCZOS)
    bg = Image.new("RGBA", im.size, (70, 70, 80, 255) if KIND == "textures" else (38, 38, 44, 255))
    bg.alpha_composite(im)
    sheet.paste(bg.convert("RGB"), (x + 3, y + 3))
    name = max(e["names"], key=e["names"].get)
    fb = ""
    if "flipbook" in e:
        f = max(e["flipbook"], key=e["flipbook"].get)
        fb = "" if f in ("None", "") else " " + f.replace("Grid", "")
    dr.text((x + 3, y + C - 1), f"{k + OFF + 1}. {name[:22]}", fill=(235, 235, 235), font=font)
    dr.text((x + 3, y + C + 12), f"x{cnt}{fb} ..{i[-6:]}", fill=(160, 200, 255), font=font)
sheet.save(OUTP, quality=88)
print(OUTP, len(items), sheet.size)
