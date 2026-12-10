"""Contact sheet of a recorded take at chosen CUTSCENE times (not video times).

    python <roblox-cutscene>/scripts/sheet.py work/rec/take2.mp4 --times 1,4,6,9.6,15.02,21.95 --out work/rec/sheet_a.jpg

The cutscene opens on a fade from black (timeline 0-1.4 s), so the start is found as the last
near-black frame before the picture comes up; --offset overrides it. Frames are labelled with
their cutscene time so a defect can be traced straight back to build/timeline.py.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageStat


def frame_at(video, t, w):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "f.png"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
                        "-vf", f"scale={w}:-2", str(out)], check=True)
        return Image.open(out).convert("RGB").copy()


def find_start(video, probe_w=160):
    """Scan the first 30 s at 10 fps for the black fade; return the video time of cutscene t=0.
    Play can take 10+ s to start, and the fade decays fast, so the darkest dip may be one sample;
    the Studio loading screen sits at ~28, the fade dips well under it."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-t", "30", "-i", video, "-vf", f"fps=10,scale={probe_w}:-2",
                        str(Path(d) / "p_%04d.png")], check=True)
        # measure the CENTRE of the frame only: Studio's panels (explorer, toolbox) are bright and
        # never fade, so a whole-frame mean missed the fade once the layout had side panels open
        lum = []
        for p in sorted(Path(d).glob("p_*.png")):
            im = Image.open(p).convert("L")
            w, h = im.size
            lum.append(ImageStat.Stat(im.crop((int(w * 0.35), int(h * 0.35), int(w * 0.65), int(h * 0.65)))).mean[0])
    dark = [i for i, v in enumerate(lum) if v < 16]
    if not dark:
        raise SystemExit("no black fade found; pass --offset")
    # first run of dark frames = the fade's darkest stretch; cutscene t=0 is its first frame
    return dark[0] / 10.0, lum


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--times", required=True)
    ap.add_argument("--offset", type=float)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    off = a.offset
    if off is None:
        off, _ = find_start(a.video)
    print(f"cutscene t=0 at video {off:.2f}s")
    times = [float(x) for x in a.times.split(",")]
    frames = [frame_at(a.video, off + t, a.w) for t in times]
    fw, fh = frames[0].size
    rows = (len(frames) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (fw * a.cols, fh * rows), (20, 20, 20))
    for i, (t, f) in enumerate(zip(times, frames)):
        d = ImageDraw.Draw(f)
        d.rectangle([0, 0, 64, 18], fill=(0, 0, 0))
        d.text((4, 3), f"t={t:.2f}", fill=(255, 255, 0))
        sheet.paste(f, ((i % a.cols) * fw, (i // a.cols) * fh))
    sheet.save(a.out, quality=88)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
