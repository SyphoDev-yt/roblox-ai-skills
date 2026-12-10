"""Reference board: the gate that every move has a real reference, and the reference-vs-ours sheet.

    python ref_board.py refs.json                  # GATE, before building: every move has a reference image,
                                                   # where it came from, and a line saying what must match
    python ref_board.py refs.json --sheet out.jpg  # AFTER rendering: reference | ours for every move; also fails
                                                   # when a move has no frame of ours or no verdict

refs.json (paths are relative to the manifest):
{
  "title": "Fight scene",
  "frames": "~/.claude/skills/roblox-vfx/sim/out/fsr_{clip}_{frame:05d}.jpg",   # rendered frames, optional
  "fps": 30,
  "moves": [
    {"move": "Wind orb",
     "ref": "ref/wind_orb.png",                    # a still of the real move (a view screenshot, never a download)
     "source": "Bing image search: <series> <move> anime screenshot close up hand",
     "match": "blue sphere, white core, swirl lines inside, held in the palm",
     "clip": "fs_4", "t": 2.3,                     # ours: a rendered frame ... or "ours": "path/to/still.jpg"
     "crop": [0.5, 0.5, 2.0],                      # optional: centre x, centre y (0-1), zoom, for a wide shot
     "fit": "close",                               # close | loose  (loose needs "gap": what differs)
     "gap": ""}
  ]
}
Exit code 0 = pass, 1 = fail. Needs Pillow."""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

TW, TH, LB, CAP, G = 480, 270, 34, 40, 10


def need(m, k):
    v = m.get(k)
    return isinstance(v, str) and v.strip() != ""


def ours_path(doc, m, base):
    if need(m, "ours"):
        return os.path.join(base, m["ours"])
    if need(m, "clip") and "t" in m and need(doc, "frames"):
        pat = os.path.expanduser(doc["frames"])
        return pat.format(clip=m["clip"], frame=round(m["t"] * doc.get("fps", 30)))
    return None


def check(doc, base, sheet):
    bad = []
    for i, m in enumerate(doc.get("moves", [])):
        name = m.get("move") or "move %d" % (i + 1)
        why = []
        if not need(m, "ref"):
            why.append("no reference image")
        elif not os.path.isfile(os.path.join(base, m["ref"])):
            why.append("reference file missing: " + m["ref"])
        if not need(m, "source"):
            why.append("no source (where the reference came from)")
        if not need(m, "match"):
            why.append("no match line (what must match)")
        if sheet:
            o = ours_path(doc, m, base)
            if not o:
                why.append("no frame of ours (ours, or clip + t)")
            elif not os.path.isfile(o):
                why.append("frame of ours missing: " + o)
            if m.get("fit") not in ("close", "loose"):
                why.append("no verdict (fit: close | loose)")
            elif m["fit"] == "loose" and not need(m, "gap"):
                why.append("loose without a gap line")
        print("%-28s %s" % (name[:28], "OK" if not why else "FAIL: " + "; ".join(why)))
        if why:
            bad.append(name)
    if not doc.get("moves"):
        print("FAIL: no moves listed")
        bad.append("(none)")
    return bad


def fit_tile(im, crop=None):
    im = im.convert("RGB")
    if crop:
        cw, ch = im.width / crop[2], im.height / crop[2]
        x0 = min(max(0, crop[0] * im.width - cw / 2), im.width - cw)
        y0 = min(max(0, crop[1] * im.height - ch / 2), im.height - ch)
        im = im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch)))
    k = min(TW / im.width, TH / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    bg = Image.new("RGB", (TW, TH), (12, 12, 14))
    bg.paste(im, ((TW - im.width) // 2, (TH - im.height) // 2))
    return bg


def wrap(d, text, font, width):
    out, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=font) > width and line:
            out.append(line)
            line = w
        else:
            line = t
    return out + [line]


def sheet(doc, base, out):
    try:
        F = ImageFont.truetype("arialbd.ttf", 20)
        f2 = ImageFont.truetype("arial.ttf", 14)
    except Exception:
        F = f2 = ImageFont.load_default()
    P = doc["moves"]
    cols, rows = 2, (len(P) + 1) // 2
    CW = 2 * TW + G
    RH = LB + TH + CAP + G
    im = Image.new("RGB", (cols * CW + (cols + 1) * 2 * G, rows * RH + G), (26, 26, 30))
    d = ImageDraw.Draw(im)
    for i, m in enumerate(P):
        x = 2 * G + (i % cols) * (CW + 2 * G)
        y = G + (i // cols) * RH
        d.text((x, y + 5), m["move"], font=F, fill=(255, 255, 255))
        loose = m["fit"] == "loose"
        tag = "LOOSE" if loose else "close"
        d.text((x + CW - d.textlength(tag, font=F), y + 5), tag, font=F, fill=(255, 176, 64) if loose else (120, 220, 140))
        im.paste(fit_tile(Image.open(os.path.join(base, m["ref"]))), (x, y + LB))
        im.paste(fit_tile(Image.open(ours_path(doc, m, base)), m.get("crop")), (x + TW + G, y + LB))
        d.text((x + 6, y + LB + 4), "reference", font=f2, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        d.text((x + TW + G + 6, y + LB + 4), "ours (cropped)" if m.get("crop") else "ours", font=f2, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        cap = ("Differs: " + m["gap"]) if loose else ("Must match: " + m["match"])
        for k, ln in enumerate(wrap(d, cap, f2, CW)[:2]):
            d.text((x, y + LB + TH + 3 + 17 * k), ln, font=f2, fill=(255, 200, 130) if loose else (175, 175, 185))
    im.save(out, quality=90)
    print("wrote", os.path.abspath(out), im.size)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        print(__doc__)
        sys.exit(1)
    base = os.path.dirname(os.path.abspath(a[0]))
    doc = json.load(open(a[0], encoding="utf-8"))
    want = "--sheet" in a
    bad = check(doc, base, want)
    if bad:
        print("\nREFERENCE GATE FAILED: %d of %d moves. Find a real reference for each before building it." % (len(bad), max(1, len(doc.get("moves", [])))))
        sys.exit(1)
    print("\nreference gate passed: %d moves" % len(doc["moves"]))
    if want:
        sheet(doc, base, a[a.index("--sheet") + 1])
