"""Render storyboard SVGs to PNGs and a contact sheet with headless Edge or Chrome.

    python render.py <storyboard_dir>            # reads <dir>/svg/pNN.svg
    python render.py <storyboard_dir> --cols 6

Writes <dir>/png/pNN.png (1600x900, for a shared board or a review sheet) and <dir>/sheet.png
(all panels in a grid). Look at sheet.png before showing anyone: labels crossing arrows,
props hidden behind a figure and cramped panels show up at once.
"""
import argparse
import glob
import math
import os
import shutil
import subprocess

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]


def browser():
    for c in CANDIDATES:
        if os.path.exists(c):
            return c
    for name in ("msedge", "chrome", "google-chrome", "chromium"):
        p = shutil.which(name)
        if p:
            return p
    raise SystemExit("No Edge or Chrome found for headless rendering.")


def shot(exe, url, out, w, h, scale=1):
    out = os.path.abspath(out)  # the browser resolves a relative path against its own folder
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--force-device-scale-factor={scale}", f"--window-size={w},{h}",
                    f"--screenshot={out}", url], capture_output=True, timeout=60)
    # Edge can hand the job to a background process and exit before the PNG is written (seen 2026-12-09:
    # the file appeared ~3 s later), so wait for it instead of failing at once.
    import time
    for _ in range(60):
        if os.path.exists(out) and os.path.getsize(out) > 0:
            break
        time.sleep(0.25)
    if not os.path.exists(out):
        raise SystemExit(f"Render failed: {out}")


def uri(path):
    return "file:///" + os.path.abspath(path).replace("\\", "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--cols", type=int, default=4)
    a = ap.parse_args()
    svgs = sorted(glob.glob(os.path.join(a.dir, "svg", "p*.svg")))
    if not svgs:
        raise SystemExit("No svg/p*.svg files in " + a.dir)
    exe = browser()
    os.makedirs(os.path.join(a.dir, "png"), exist_ok=True)
    for s in svgs:
        out = os.path.join(a.dir, "png", os.path.basename(s)[:-4] + ".png")
        if os.path.exists(out):
            os.remove(out)
        shot(exe, uri(s), out, 800, 450, 2)
    cols, gap, tw, th = a.cols, 6, 400, 225
    rows = math.ceil(len(svgs) / cols)
    w, h = cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap
    html = (f'<html><body style="margin:0;background:#888;display:grid;grid-template-columns:repeat({cols},{tw}px);'
            f'gap:{gap}px;padding:{gap}px">' + "".join(f'<img src="{uri(s)}" width="{tw}" height="{th}">' for s in svgs)
            + "</body></html>")
    hp = os.path.join(a.dir, "sheet.html")
    open(hp, "w", encoding="utf-8").write(html)
    sheet = os.path.join(a.dir, "sheet.png")
    if os.path.exists(sheet):
        os.remove(sheet)
    shot(exe, uri(hp), sheet, w, h)
    print(f"{len(svgs)} panels -> {os.path.join(a.dir, 'png')}; sheet -> {sheet}")


if __name__ == "__main__":
    main()
