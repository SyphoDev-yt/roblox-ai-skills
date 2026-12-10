"""Show a page (or run any big Luau) in an open Studio with NO upload: local images + a byte-transport PNG.

    python studio_preview.py page <spec.json> --icons <dir> --tag shopv2     # prints the loader to paste into execute_luau
    python studio_preview.py run  <script.luau> --tag photo                  # any long Luau, same transport
    python studio_preview.py clean --tag shopv2                              # remove what it put in Studio's content folders

HOW IT WORKS (measured on a real shop page):
- ImageLabels accept rbxasset://<folder>/<file>.png from the running Studio's own content folder, so new art (renders,
  motif tiles) shows in Studio before anything is uploaded. Studio caches rbxasset files BY PATH: every run uses a NEW
  folder name, never one used before in that Studio's life.
- Big builders (a shop is ~170 KB of Luau) are packed into the RGB of a PNG beside it and read back with
  AssetService:CreateEditableImageAsync + ReadPixelsBuffer, then run with loadstring (alpha kept at 255 so nothing is
  premultiplied). Pasting the source instead costs tens of thousands of tokens.
- SEVERAL Studio versions can run at once (2026-12-03: two). The files go into EVERY running version's content folder,
  because which window runs which exe is not knowable from the MCP.
- The page is built into StarterGui (renders live in edit mode), enabled, and the other ScreenGuis are left alone.
  Remove it afterwards (Destroy the ScreenGui) and run `clean`; never save a place with it in.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
LOADER = '''local img = game:GetService("AssetService"):CreateEditableImageAsync(Content.fromUri("{uri}"))
local b = img:ReadPixelsBuffer(Vector2.zero, img.Size) img:Destroy()
local n = buffer.readu8(b,0) + buffer.readu8(b,1)*256 + buffer.readu8(b,2)*65536 + buffer.readu8(b,4)*16777216
local t, k = table.create(n), 0 for i = 0, buffer.len(b) - 1 do if i % 4 ~= 3 then k += 1 if k > 4 then t[k-4] = string.char(buffer.readu8(b, i)) if k - 4 >= n then break end end end end
return loadstring(table.concat(t))()'''


def content_dirs():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-Process RobloxStudioBeta -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path"],
                       capture_output=True, text=True)
    dirs = sorted({Path(p.strip()).parent / "content" for p in r.stdout.splitlines() if p.strip()})
    if not dirs:
        raise SystemExit("no running Roblox Studio found")
    return dirs


def fresh(tag, dirs):
    i = 1
    while any((d / f"{tag}{i}").exists() for d in dirs):
        i += 1
    return f"{tag}{i}"


def pack(src: bytes, tag: str):
    dirs = content_dirs()
    folder = fresh(f"{tag}run", dirs)
    data = len(src).to_bytes(4, "little") + src
    px = math.ceil(len(data) / 3)
    w = max(16, math.ceil(math.sqrt(px)))
    h = math.ceil(px / w)
    data += b"\0" * (w * h * 3 - len(data))
    im = Image.frombytes("RGB", (w, h), data).convert("RGBA")
    for d in dirs:
        (d / folder).mkdir(parents=True)
        im.save(d / folder / "p.png")
    return f"rbxasset://{folder}/p.png", dirs


def page(spec_path: Path, icons: Path, tag: str):
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    used = set()

    def walk(n):
        if n.get("type") == "icon":
            used.add(n["icon"])
        if n.get("pattern"):
            used.add("pattern_" + n["pattern"]["name"])
        if n.get("slice"):
            used.add(n["slice"]["image"])
        for k in n.get("children") or []:
            walk(k)
    walk({"children": spec["children"]})
    dirs = content_dirs()
    art = fresh(f"{tag}art", dirs)
    tmp = spec_path.parent / f"_{spec_path.stem}_studio"
    tmp.mkdir(exist_ok=True)
    (tmp / "map.json").write_text(json.dumps({n: f"LOCAL_{n}" for n in used}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(HERE / "ui_build.py"), str(spec_path), "--out", str(tmp), "--icons", str(icons),
                        "--icon-map", str(tmp / "map.json"), "--luau"], capture_output=True, text=True)
    lua = tmp / f"{spec_path.stem}.lua"
    if not lua.exists():
        raise SystemExit(r.stdout[-500:] + r.stderr[-1500:])
    for d in dirs:
        (d / art).mkdir(parents=True)
        for n in used:
            f = icons / f"{n}.png"
            if f.exists():
                shutil.copyfile(f, d / art / f.name)
    src = re.sub(r"rbxassetid://LOCAL_([A-Za-z0-9_]+)", rf"rbxasset://{art}/\1.png", lua.read_text(encoding="utf-8"))
    name = spec.get("name", spec_path.stem)
    src += f"\nlocal g = game:GetService('StarterGui'):FindFirstChild({json.dumps(name)})\nif g then g.Enabled = true end\nreturn #(g and g:GetDescendants() or {{}})\n"
    uri, _ = pack(src.encode("utf-8"), tag)
    missing = [n for n in used if not (icons / f"{n}.png").exists()]
    return uri, missing, name


def clean(tag):
    n = 0
    for d in content_dirs():
        for p in d.glob(f"{tag}*"):
            if p.is_dir() and re.fullmatch(rf"{re.escape(tag)}(art|run)\d+", p.name):
                shutil.rmtree(p)
                n += 1
    print("removed", n, "folders")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["page", "run", "clean"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--icons")
    ap.add_argument("--tag", required=True, help="letters only; names the content folders (tag+art N, tag+run N)")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z]+", a.tag):
        raise SystemExit("--tag must be lower-case letters only")
    if a.cmd == "clean":
        clean(a.tag)
        return 0
    if a.cmd == "run":
        uri, dirs = pack(Path(a.path).read_bytes(), a.tag)
    else:
        uri, missing, name = page(Path(a.path), Path(a.icons), a.tag)
        if missing:
            print("WARNING: no PNG for", ", ".join(sorted(missing)))
        print(f"-- afterwards: game.StarterGui:FindFirstChild({json.dumps(name)}):Destroy(), then: studio_preview.py clean --tag {a.tag}")
    print(LOADER.format(uri=uri))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
