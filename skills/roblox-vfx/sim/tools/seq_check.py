"""Every NumberSequence / ColorSequence in an effect must start at time 0, end at time 1 and never go backwards.
Roblox THROWS on a bad one ("NumberSequence must end at time=1.0") and the whole kit's buildTemplate fails; the sim
and the Lune build check both accept it (found in Studio 2026-11-28: Squash written as [[0, a], [0.4, b]]).

    python sim/tools/seq_check.py sim/effects/<name>.json [...]        exit 1 on any bad sequence
    python sim/tools/seq_check.py --fix sim/effects/<name>.json        hold the first / last value out to 0 / 1
"""
import json, sys

def walk(o, path, bad, fix):
    if isinstance(o, dict):
        for key in ("NumberSequence", "ColorSequence"):
            ks = o.get(key)
            if isinstance(ks, list) and ks and isinstance(ks[0], list):
                ts = [k[0] for k in ks]
                if abs(ts[0]) > 1e-9 or abs(ts[-1] - 1) > 1e-9 or any(a > b for a, b in zip(ts, ts[1:])) or len(ks) < 2 or len(ks) > 20:
                    bad.append((path, key, ts[:2], ts[-2:], len(ks)))
                    if fix:
                        ks.sort(key=lambda k: k[0])
                        if ks[0][0] > 1e-9: ks.insert(0, [0] + ks[0][1:])
                        if ks[-1][0] < 1 - 1e-9: ks.append([1] + ks[-1][1:])
                        ks[0][0], ks[-1][0] = 0, 1
        for k, v in o.items():
            walk(v, path + "." + str(o.get("name", k)) if k in ("children", "instances") else path + "/" + k if isinstance(v, (dict, list)) else path, bad, fix)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + (("." + str(v.get("name"))) if isinstance(v, dict) and v.get("name") else ""), bad, fix)

fix = "--fix" in sys.argv
rc = 0
for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
    d = json.load(open(f, encoding="utf8"))
    bad = []
    walk(d, "", bad, fix)
    if bad:
        rc = 1
        print(f"{f}: {len(bad)} bad sequence(s)" + (" FIXED" if fix else ""))
        for b in bad[:12]:
            print("   ", b)
        if fix:
            json.dump(d, open(f, "w", encoding="utf8"))
    else:
        print(f"{f}: sequences OK")
sys.exit(0 if fix else rc)
