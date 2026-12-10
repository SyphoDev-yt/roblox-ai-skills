"""Index the harvested KeyframeSequences and measure their timing (holds, snaps, strike times).
usage: python -P tools/anim_index.py <anim dir> <out.json>
"""
import glob
import json
import math
import os
import sys

SRC, OUT = sys.argv[1], sys.argv[2]


def angdiff(a, b):
    return max(abs(((b[i] - a[i] + 180) % 360) - 180) for i in (3, 4, 5))


idx = []
seen = set()
for f in sorted(glob.glob(os.path.join(SRC, "*.json"))):
    pack = os.path.basename(f)[:-5]
    for n, a in enumerate(json.load(open(f, encoding="utf8"))):
        ks = a["keyframes"]
        if len(ks) < 2:
            continue
        parts = sorted({p["part"] for k in ks for p in k["poses"]})
        sig = (pack, len(ks), round(ks[-1]["t"], 2), tuple(parts), json.dumps(ks[len(ks) // 2]["poses"][:3]))
        if sig in seen:
            continue
        seen.add(sig)
        rig = "camera" if "CamPart" in parts or "FovPart" in parts else ("R6" if "Left Arm" in parts or "Right Arm" in parts else ("R15" if "UpperTorso" in parts else "other"))
        length = ks[-1]["t"]
        dts = [ks[i + 1]["t"] - ks[i]["t"] for i in range(len(ks) - 1)]
        fps = round(1 / (sorted(dts)[len(dts) // 2] or 1 / 60))
        # per-step peak joint speed (deg/s) across all parts
        speeds = []
        last = {}
        for k in ks:
            cur = {p["part"]: p["cf"] for p in k["poses"] if "cf" in p}
            if last:
                dt = max(1e-4, k["t"] - last["__t"])
                sp = max([angdiff(last[p], cur[p]) / dt for p in cur if p in last and p not in ("HumanoidRootPart",)] or [0])
                root = 0
                for nm in ("Torso", "LowerTorso", "HumanoidRootPart", "CamPart"):
                    if nm in cur and nm in last:
                        root = max(root, math.dist(cur[nm][:3], last[nm][:3]) / dt)
                speeds.append((k["t"], sp, root))
            last = dict(cur)
            last["__t"] = k["t"]
        hold = [s for s in speeds if s[1] < 30 and s[2] < 0.5]
        # longest run of hold steps
        best = run = 0.0
        prev_t = None
        for t, sp, root in speeds:
            if sp < 30 and root < 0.5:
                run += (t - prev_t) if prev_t is not None else 0
                best = max(best, run)
            else:
                run = 0.0
            prev_t = t
        peaks = sorted(speeds, key=lambda s: -s[1])[:3]
        snaps = sum(1 for s in speeds if s[1] > 900)
        idx.append({
            "pack": pack, "name": a["name"], "path": a["path"], "index_in_file": n, "rig": rig, "length_s": round(length, 3), "keys": len(ks),
            "baked_fps": fps, "parts": parts, "markers": [{"t": k["t"], "name": m["name"], "value": m.get("value")} for k in ks for m in k["markers"]],
            "easing": sorted({p.get("style") for k in ks for p in k["poses"] if p.get("style")}),
            "hold_share": round(len(hold) / max(1, len(speeds)), 2), "longest_hold_s": round(best, 2),
            "snap_steps_over_900dps": snaps, "peak_joint_speed_dps": round(peaks[0][1]) if peaks else 0,
            "strike_times_s": sorted(round(p[0], 2) for p in peaks),
            "peak_root_speed_studs_s": round(max([s[2] for s in speeds] or [0]), 1),
        })
json.dump(idx, open(OUT, "w", encoding="utf8"), indent=1)
for a in idx:
    print(f"{a['pack'][:20]:20s} {a['name'][:18]:18s} {a['rig']:6s} {a['length_s']:5.2f}s keys={a['keys']:3d} fps={a['baked_fps']:2d} hold={a['hold_share']:.2f} longest_hold={a['longest_hold_s']:.2f}s snaps={a['snap_steps_over_900dps']:3d} peak={a['peak_joint_speed_dps']:5d} deg/s strikes@{a['strike_times_s']} rootpeak={a['peak_root_speed_studs_s']}")
