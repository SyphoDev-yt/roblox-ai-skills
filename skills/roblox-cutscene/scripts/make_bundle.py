"""Package a cutscene's install files as ONE private Model asset, for places where Studio cannot fetch
from a localhost server (the official Roblox_Studio MCP blocks that HTTP, seen 2026-11-08). Then run scripts/luau/install_bundle.lua with that asset id instead of install.lua +
install_kits.lua.

    python make_bundle.py <project>              # build work/bundle.rbxmx + .rbxm only
    python make_bundle.py <project> --upload     # ...and upload it as a PRIVATE Model, print the id

Folder "CutsceneBundle" with ModuleScripts whose Source carries:
  CutscenePlayer, CutsceneData, CutsceneBoot, VFXKit (if any)   runtime/
  KitsJson                                                      runtime/kits.json
  AssetIds                                                      kits/asset_ids.json
  Kit_<name>                                                    kits/<name>.luau, one per kit in kits.json
Upload needs ROBLOX_API_KEY and ROBLOX_USER_ID in the environment (the user's own account), and Lune
(on PATH, or `--lune-cwd` = a folder whose aftman/rokit toml lists it; default: env LUNE_CWD, else
the current folder).
Uploading publishes a private asset to the user's account: only with the user's go-ahead.
"""
import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
API = "https://apis.roblox.com/assets/v1"


def item(name, source, ref):
    assert "]]>" not in source, f"{name}: source contains ]]>"
    return (f'<Item class="ModuleScript" referent="RBX{ref}"><Properties><string name="Name">{escape(name)}</string>'
            f'<ProtectedString name="Source"><![CDATA[{source}]]></ProtectedString></Properties></Item>')


def build(project: Path) -> Path:
    rt, kd = project / "runtime", project / "kits"
    parts = {}
    for name, f in (("CutscenePlayer", "CutscenePlayer.lua"), ("CutsceneData", "CutsceneData.lua"),
                    ("CutsceneBoot", "CutsceneBoot.client.lua"), ("VFXKit", "VFXKit.lua")):
        if (rt / f).exists():
            parts[name] = (rt / f).read_text(encoding="utf8")
    for need in ("CutscenePlayer", "CutsceneData", "CutsceneBoot"):
        assert need in parts, f"missing runtime/{need}: run new_project.py --update-engine and build/timeline.py"
    kits = json.loads((rt / "kits.json").read_text()) if (rt / "kits.json").exists() else []
    parts["KitsJson"] = json.dumps(kits)
    if kits:
        parts["AssetIds"] = (kd / "asset_ids.json").read_text(encoding="utf8")
        for k in kits:
            parts["Kit_" + k] = (kd / (k + ".luau")).read_text(encoding="utf8")
    kids = "".join(item(n, s, i + 2) for i, (n, s) in enumerate(parts.items()))
    xml = ('<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" version="4">'
           f'<Item class="Folder" referent="RBX1"><Properties><string name="Name">CutsceneBundle</string></Properties>'
           f'{kids}</Item></roblox>')
    out = project / "work" / "bundle.rbxmx"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(xml, encoding="utf8", newline="\n")   # no CRLF translation on Windows
    print("bundle:", ", ".join(f"{n} {len(s)}" for n, s in parts.items()))
    return out


def call(key, method, url, body=None, headers=None):
    req = urllib.request.Request(url, data=body, method=method, headers={"x-api-key": key, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:600]


def upload(path: Path, title: str):
    key, user = os.environ["ROBLOX_API_KEY"], os.environ["ROBLOX_USER_ID"]
    meta = {"assetType": "Model", "displayName": f"CutsceneBundle {title}"[:50],
            "description": "Cutscene install bundle (private)", "creationContext": {"creator": {"userId": user}}}
    b = uuid.uuid4().hex
    body = b"".join([
        f"--{b}\r\nContent-Disposition: form-data; name=\"request\"\r\nContent-Type: application/json\r\n\r\n{json.dumps(meta)}\r\n".encode(),
        f"--{b}\r\nContent-Disposition: form-data; name=\"fileContent\"; filename=\"{path.name}\"\r\nContent-Type: model/x-rbxm\r\n\r\n".encode(),
        path.read_bytes(), f"\r\n--{b}--\r\n".encode()])
    st, res = call(key, "POST", API + "/assets", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    if st != 200:
        return None, f"POST {st}: {res}"
    op = res.get("path") or res.get("operationId")
    url = API + "/" + op if op.startswith("operations/") else API + "/operations/" + op
    for _ in range(90):
        st, res = call(key, "GET", url)
        if st == 200 and res.get("done"):
            return (res["response"]["assetId"], None) if "response" in res else (None, str(res.get("error")))
        time.sleep(2)
    return None, "timeout"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--lune-cwd", default=os.environ.get("LUNE_CWD", os.getcwd()))
    a = ap.parse_args()
    project = Path(a.project).resolve()
    xml = build(project)
    rbxm = xml.with_suffix(".rbxm")      # Open Cloud takes binary models only
    subprocess.run(["lune", "run", str(HERE / "luau" / "to_rbxm.luau"), str(xml), str(rbxm)], check=True, cwd=a.lune_cwd)
    print("rbxm", rbxm.stat().st_size, "bytes")
    if a.upload:
        aid, err = upload(rbxm, project.name)
        print("asset", aid, err or "")
        if aid:
            (project / "work" / "bundle_id.txt").write_text(str(aid))


if __name__ == "__main__":
    main()
