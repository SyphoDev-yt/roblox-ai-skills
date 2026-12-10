"""Upload every PNG in a folder as a Roblox Image (Open Cloud) and record 'name id' lines.

    python upload_images.py faces/out faces/ids.txt --prefix Cutscene_face_

Idempotent: names already in the ids file are skipped, so re-running after adding one expression
uploads only that one. Uses roblox-3d-model's upload_asset.py (ROBLOX_API_KEY + ROBLOX_USER_ID).
Images, never Decals: a Decal id wraps a different image id and silently renders nothing.
"""
import argparse
import os
import re
import subprocess
import sys


def _uploader():
    """roblox-3d-model's upload_asset.py: next to this skill first, then ~/.claude/skills."""
    here = os.path.dirname(os.path.abspath(__file__))
    for skills in (os.path.dirname(os.path.dirname(here)), os.path.expanduser("~/.claude/skills")):
        p = os.path.join(skills, "roblox-3d-model", "scripts", "upload_asset.py")
        if os.path.exists(p):
            return p
    sys.exit("upload_asset.py not found: install the roblox-3d-model skill next to roblox-cutscene")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("ids")
    ap.add_argument("--prefix", default="Cutscene_")
    ap.add_argument("--skip", default="sheet", help="substring of files not to upload")
    a = ap.parse_args()
    uploader = _uploader()
    have = {}
    if os.path.exists(a.ids):
        for line in open(a.ids, encoding="utf-8"):
            if line.strip():
                k, v = line.split()
                have[k] = v
    for f in sorted(os.listdir(a.folder)):
        if not f.endswith(".png") or a.skip in f:
            continue
        name = f[:-4]
        if name in have:
            continue
        r = subprocess.run([sys.executable, uploader, "--file", os.path.join(a.folder, f), "--name", a.prefix + name,
                            "--asset-type", "Image"], capture_output=True, text=True)
        ids = re.findall(r"\d{9,}", r.stdout + r.stderr)
        if r.returncode != 0 or not ids:
            print(f"FAILED {name}: {(r.stdout + r.stderr)[-300:]}")
            continue
        have[name] = ids[-1]
        with open(a.ids, "a", encoding="utf-8") as fh:
            fh.write(f"{name} {ids[-1]}\n")
        print(name, ids[-1])
    print(f"{len(have)} ids in {a.ids}")


if __name__ == "__main__":
    main()
