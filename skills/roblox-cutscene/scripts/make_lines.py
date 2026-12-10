"""Speed-line overlays for the cutscene GUI: radial focus lines and horizontal motion lines.

White streaks on transparent, tinted at runtime with ImageColor3. Several random variants of each
so the overlay can flip every two frames, which is what makes manga speed lines feel alive.

    python make_lines.py [out_dir]   -> <out_dir>/lines_radial_<n>.png, lines_horizontal_<n>.png

out_dir defaults to ./lines (run it from the project root). Upload with upload_images.py.
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "lines")
W, H = 1024, 576  # 16:9, stretched to the screen
S = 2


def radial(seed):
    rng = random.Random(seed)
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = W * S / 2, H * S / 2
    far = math.hypot(cx, cy) * 1.05
    for _ in range(150):
        a = rng.uniform(0, math.tau)
        inner = rng.uniform(0.34, 0.62) * far          # clear centre: the subject lives there
        width = rng.uniform(4, 22) * S
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa, ca
        x0, y0 = cx + ca * inner, cy + sa * inner * 0.62
        x1, y1 = cx + ca * far, cy + sa * far
        d.polygon([(x0, y0), (x1 + px * width, y1 + py * width), (x1 - px * width, y1 - py * width)],
                  fill=(255, 255, 255, rng.randint(150, 255)))
    return img.resize((W, H), Image.LANCZOS)


def horizontal(seed):
    rng = random.Random(seed)
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(70):
        y = rng.uniform(0, H * S)
        if abs(y - H * S / 2) < H * S * 0.16 and rng.random() < 0.8:
            continue                                     # keep the middle band mostly clear
        length = rng.uniform(0.2, 0.7) * W * S
        x = rng.uniform(-0.2, 1.0) * W * S
        t = rng.uniform(2, 9) * S
        d.polygon([(x, y), (x + length, y - t / 2), (x + length, y + t / 2)],
                  fill=(255, 255, 255, rng.randint(120, 230)))
    return img.filter(ImageFilter.GaussianBlur(0.6 * S)).resize((W, H), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    for i in range(3):
        radial(10 + i).save(os.path.join(OUT, f"lines_radial_{i}.png"))
        horizontal(20 + i).save(os.path.join(OUT, f"lines_horizontal_{i}.png"))
    sheet = Image.new("RGBA", (W, H * 2), (30, 40, 60, 255))
    sheet.alpha_composite(Image.open(os.path.join(OUT, "lines_radial_0.png")), (0, 0))
    sheet.alpha_composite(Image.open(os.path.join(OUT, "lines_horizontal_0.png")), (0, H))
    sheet.resize((W // 2, H)).save(os.path.join(OUT, "lines_sheet.png"))
    print("ok", OUT)


if __name__ == "__main__":
    main()
