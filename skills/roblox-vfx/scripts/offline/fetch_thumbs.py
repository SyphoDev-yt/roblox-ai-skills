"""Fetch Roblox preview thumbnails (420 px) for every texture and mesh id in assets.json.
Read-only GETs against thumbnails.roblox.com (no auth; the endpoint classify_lib.py already uses).
usage: python -P tools/fetch_thumbs.py library_os
"""
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.request

LIB = sys.argv[1]
UA = {"User-Agent": "roblox-vfx/fetch_thumbs"}
assets = json.load(open(os.path.join(LIB, "assets.json"), encoding="utf8"))
dst = os.path.join(LIB, ".cache", "tex_hi")
os.makedirs(dst, exist_ok=True)
ids = [i for k in ("textures", "meshes") for i in assets[k] if i.isdigit()]
todo = [i for i in ids if not os.path.exists(os.path.join(dst, i + ".png"))]
print(f"{len(ids)} ids, {len(todo)} to fetch")


def http(u, raw=False):
    for t in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45)
            return r.read() if raw else json.load(r)
        except Exception as e:
            time.sleep(1.5 * (t + 1))
    return None


state = {}
for rnd in range(4):
    pend = [i for i in todo if i not in state or state[i][0] == "Pending"]
    if not pend:
        break
    for k in range(0, len(pend), 50):
        chunk = pend[k:k + 50]
        d = http("https://thumbnails.roblox.com/v1/assets?assetIds=" + ",".join(chunk) + "&size=420x420&format=Png&isCircular=false")
        for e in (d or {}).get("data", []):
            state[str(e["targetId"])] = (e.get("state"), e.get("imageUrl"))
        time.sleep(0.25)
    time.sleep(2)


def save(i):
    st, url = state.get(i, (None, None))
    if st != "Completed" or not url:
        return i, st
    b = http(url, raw=True)
    if b:
        open(os.path.join(dst, i + ".png"), "wb").write(b)
        return i, "ok"
    return i, "dl-fail"


res = {}
with cf.ThreadPoolExecutor(8) as ex:
    for i, s in ex.map(save, todo):
        res[s] = res.get(s, 0) + 1
print(res, "cache now", len(os.listdir(dst)))
json.dump({i: state.get(i, (None,))[0] for i in todo if state.get(i, (None,))[0] != "Completed"}, open(os.path.join(LIB, ".cache", "thumb_fail.json"), "w"))
