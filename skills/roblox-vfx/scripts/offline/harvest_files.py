#!/usr/bin/env python3
"""Harvest Roblox VFX files (.rbxl / .rbxm) with NO Studio: one command, from downloads to library data.

    python -P scripts/offline/harvest_files.py --work <empty work dir> <file.rbxl> <file.rbxm> ...
    python -P scripts/offline/harvest_files.py --work <work dir> --no-thumbs ...     # skip the preview fetch

What it does, per file (built 2026-11-28 on 22 open-source packs: 2,955 emitters read in about a minute):
  1. copies the file into its own folder under <work>/packs/src (downloads are untrusted data: nothing in them is run)
  2. unzstd_rbx.py   rewrites the binary with uncompressed chunks and drops the `Tags` property, because the pinned
                     Lune (0.8.9) cannot read zstd chunks or type `Tags` (both made 17 of 22 files fail)
  3. dump.luau       every VFX instance with typed properties + instance Attributes; script sources saved as TEXT;
                     KeyframeSequences as JSON
  4. flipbook_fix.py fills FlipbookLayout Custom + FlipbookSizeX/Y + FlipbookBlendFrames from the raw chunks
                     (Lune 0.8.9 predates them: 678 of 2,955 emitters had no layout at all without this)
then os_harvest.py   -> <work>/library/effects/<pack>/<effect>.json (full tree + timeline), recipes/OS_*.json (library
                     format, emit data RECORDED from the pack's EmitCount / EmitDelay / EmitDuration attributes),
                     assets.json (every texture / mesh / sound id and how it is used)
     fetch_thumbs.py -> 420 px previews of every texture and mesh id (thumbnails.roblox.com, read-only)
     sheet.py        -> contact sheets; stats.py / stats2.py -> how the pack sets its emitters, beams and meshes
     anim_index.py   -> animation index with measured timing

Then, to add the result to a library:  copy <work>/library/recipes/*.json into <lib>/recipes and run
`python scripts/classify_lib.py --lib <lib>`; keep effects/, assets.json and anims next to it.

Needs: Lune through aftman (an aftman.toml listing lune is written into <work>), Python with `zstandard` and Pillow.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    if r.returncode != 0:
        print("   FAILED:", " ".join(str(c) for c in cmd[:4]), "\n   ", (r.stderr or r.stdout).strip().splitlines()[:3])
    return r.returncode == 0, tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--no-thumbs", action="store_true")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    work = pathlib.Path(a.work).resolve()
    for d in ("packs/src", "packs/raw", "out/dump", "out/anim", "out/src", "out/sheets", "tools"):
        (work / d).mkdir(parents=True, exist_ok=True)
    if not (work / "aftman.toml").exists():
        (work / "aftman.toml").write_text('[tools]\nlune = "lune-org/lune@0.8.9"\n')
    for f in ("dump.luau", "inventory.luau"):
        shutil.copy(HERE / f, work / "tools" / f)
    py = [sys.executable, "-P"]
    ok_n = 0
    for f in a.files:
        src = pathlib.Path(f)
        if src.suffix.lower() not in (".rbxl", ".rbxm"):
            print(f"skip {src.name}: not a binary .rbxl / .rbxm (XML .rbxlx / .rbxmx: read them with Lune directly)")
            continue
        slug = re.sub(r"[^A-Za-z0-9]+", "_", src.stem).strip("_")
        q = work / "packs" / "src" / slug
        q.mkdir(exist_ok=True)
        shutil.copy(src, q / src.name)
        raw = work / "packs" / "raw" / (slug + src.suffix.lower())
        ok, msg = run(py + [str(HERE / "unzstd_rbx.py"), str(q / src.name), str(raw)])
        if not ok:
            continue
        ok, msg = run(["lune", "run", "tools/dump.luau", f"packs/raw/{raw.name}", f"out/dump/{slug}.json", f"out/src/{slug}", f"out/anim/{slug}.json"], cwd=work)
        if not ok:
            continue
        run(py + [str(HERE / "flipbook_fix.py"), str(raw), str(work / "out" / "dump" / (slug + ".json"))])
        print("  ", msg)
        ok_n += 1
    print(f"dumped {ok_n} of {len(a.files)} files")
    lib = work / "library"
    for d in ("effects", "recipes"):
        shutil.rmtree(lib / d, ignore_errors=True)
    _, msg = run(py + [str(HERE / "os_harvest.py"), str(work / "out" / "dump"), str(lib)])
    print(msg)
    if not a.no_thumbs:
        _, msg = run(py + [str(HERE / "fetch_thumbs.py"), str(lib)])
        print("thumbs:", msg)
        for kind, use, name, n in (("textures", "particle", "tex_particle_top", 96), ("textures", "beam", "tex_beam", 72),
                                   ("textures", "trail", "tex_trail", 36), ("textures", "mesh_texture", "tex_mesh", 60), ("meshes", "all", "meshes_top", 96)):
            run(py + [str(HERE / "sheet.py"), str(lib), kind, use, str(work / "out" / "sheets" / (name + ".jpg")), str(n), "12"])
    run(py + [str(HERE / "stats.py"), str(work / "out" / "dump")])
    _, msg = run(py + [str(HERE / "anim_index.py"), str(work / "out" / "anim"), str(work / "out" / "anims_index.json")])
    print(f"done. library data: {lib}   sheets: {work / 'out' / 'sheets'}   stats: {work / 'out' / 'stats.json'}")
    print("verify the recipes:  python scripts/verify_vfx.py --lib", lib / "recipes", "--quiet")


if __name__ == "__main__":
    main()
