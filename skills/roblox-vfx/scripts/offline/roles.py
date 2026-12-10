"""Group catalogued texture / mesh ids by the role their layer names give them. usage: python -P tools/roles.py <assets.json> <out.json>"""
import collections, json, re, sys
a = json.load(open(sys.argv[1], encoding='utf8'))
ROLES = [("flame", r"fir|flame|burn(?!.*ground)|ember"), ("ground_burn", r"groundburn|ground|crack|crater|scorch"), ("smoke", r"smoke|fog|dust|cloud|mist"),
         ("wind_swirl", r"wind|swirl|twirl|spiral|vortex|tornado"), ("ring_shockwave", r"ring|shock|circle|wave|ripple|roar"),
         ("impact_star", r"impact|hit|burst|blast|explos|spark(?!le)|prong"), ("flare_glow", r"flare|glow|lens|vignette|light ?ray|ray|bloom|flash|shine"),
         ("spec", r"spec|dot|speck|particle|twinkle|sparkle|star"), ("slash_crescent", r"slash|crescent|slice|cut|arc"), ("petal_leaf", r"petal|flower|leaf|butterfly|feather|lotus"),
         ("lightning", r"lightning|bolt|electric|zap"), ("water", r"water|splash|drop|liquid|paint|bubble"), ("shard_debris", r"shard|debris|rock|glass|fragment|chunk")]
out = collections.OrderedDict((r, []) for r, _ in ROLES)
out["other"] = []
for i, e in a["textures"].items():
    if not i.isdigit() or not ({"particle", "beam", "trail"} & set(e["uses"])):
        continue
    names = " ".join(e["names"]).lower()
    role = next((r for r, pat in ROLES if re.search(pat, names)), "other")
    out[role].append({"id": i, "asset": f"rbxassetid://{i}", "count": e["count"], "names": list(e["names"])[:3], "uses": e["uses"], "flipbook": e.get("flipbook"), "packs": e["packs"][:3]})
for r in out:
    out[r].sort(key=lambda x: -x["count"])
meshes = []
RIG = re.compile(r"head|torso|arm|leg|hand|foot|handle|hair|hat|face", re.I)
for i, e in a["meshes"].items():
    names = list(e["names"])
    if all(RIG.search(n) for n in names):
        continue
    meshes.append({"id": i, "asset": f"rbxassetid://{i}", "count": e["count"], "names": names[:3], "material": e.get("material"), "packs": e["packs"][:3]})
meshes.sort(key=lambda x: -x["count"])
json.dump({"note": "Ids of other artists' open-source assets, grouped by role from their layer names. Reference / private use: check each pack's terms before shipping one.",
           "textures": out, "vfx_meshes": meshes}, open(sys.argv[2], "w", encoding="utf8"), indent=1)
print({r: len(v) for r, v in out.items()}, "vfx meshes", len(meshes))
