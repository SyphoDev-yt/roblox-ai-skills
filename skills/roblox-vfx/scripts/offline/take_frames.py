"""Find the takes in a Studio recording (black card -> cut to t=0) and tile frames at beat times.
usage: python -P tools/take_frames.py <video> <out.jpg> <take index (0-based)> <t1,t2,...>"""
import subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw
vid, outp, idx = sys.argv[1], sys.argv[2], int(sys.argv[3])
times = [float(x) for x in sys.argv[4].split(",")]
cap = cv2.VideoCapture(vid)
fps = cap.get(cv2.CAP_PROP_FPS); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
w, h = int(cap.get(3)), int(cap.get(4))
lum = []
sync = []
frames = []
while True:
    ok, f = cap.read()
    if not ok: break
    lum.append(float(f[::8, ::8].mean()))
    sync.append(float(f[4:26, 4:26].mean()))
lum = np.array(lum)
dark = lum < 6
# t = 0 is marked by a white square in the top-left corner for the first 0.07 s (the runner draws it)
sy = np.array(sync) > 200
starts = [i for i in range(1, len(lum)) if sy[i] and not sy[i - 1]] or [i for i in range(1, len(lum)) if dark[i - 1] and not dark[i] and dark[max(0, i - int(0.3 * fps)):i].all()]
print(f"{vid}: {w}x{h} {fps:.1f} fps {len(lum)} frames; take starts (s): {[round(s / fps, 2) for s in starts]}")
if idx >= len(starts): sys.exit("no such take")
s0 = starts[idx]
# real frame times: the recorder drops frames, so frame index x fps is wrong after a drop (pts.json, 1/90000 s)
import json, os
pp = vid.rsplit(".", 1)[0] + "_pts.json"
pts = [e["pts"] / 90000 for e in json.load(open(pp))] if os.path.exists(pp) else [i / fps for i in range(len(lum))]
gaps = [round(pts[i + 1] - pts[i], 3) for i in range(len(pts) - 1) if pts[i + 1] - pts[i] > 0.05]
print("frame gaps over 50 ms:", len(gaps), gaps[:8])
def frame_at(t):
    target = pts[s0] + t
    return min(range(len(pts)), key=lambda i: abs(pts[i] - target))
# read sequentially: seeking by frame index is not reliable in H.264 (it returned frames up to 0.15 s off)
want = {frame_at(t): t for t in times}
cap = cv2.VideoCapture(vid)
got = {}
i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    if i in want:
        t = want[i]
        im = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)).resize((640, int(640 * h / w)))
        d = ImageDraw.Draw(im); d.rectangle((0, 0, 110, 16), fill=(0, 0, 0)); d.text((4, 2), f"studio t={t:.2f}s", fill=(255, 255, 0))
        got[t] = im
    i += 1
tiles = [got[t] for t in times if t in got]
cols = 4; rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 640, rows * tiles[0].size[1]))
for i, im in enumerate(tiles): sheet.paste(im, ((i % cols) * 640, (i // cols) * tiles[0].size[1]))
sheet.save(outp, quality=88); print(outp, sheet.size)
