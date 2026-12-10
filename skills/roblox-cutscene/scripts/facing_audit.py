#!/usr/bin/env python3
"""Facing audit: does every actor walk the way it is FACING? Exits 1 if any actor moves backwards.

    python facing_audit.py <project>/build/cutscene.json [more.json ...] [--min-dot 0.5] [--min-speed 0.4]

DEFECT IT EXISTS FOR (review note: "the characters in the cutscenes walk
backwards"): a scene's carriers were authored with yaw=180 - facing +Z - while their gait carried
them toward -Z. Every pose, foot height and camera check passed; only a viewer saw it.

For each actor and each pair of consecutive keys whose root moves faster than --min-speed studs/s
(a walk, not a lean or a settle), the facing at the start of the segment (the engine's convention:
yaw 0 faces -Z, LookVector = (-sin yaw, 0, -cos yaw)) is dotted with the direction of travel.
dot 1 = walking straight ahead, 0 = sidestepping, < 0 = backwards. A hidden segment is skipped.
"""
from __future__ import annotations

import argparse
import json
import math
import sys


def audit(path: str, min_dot: float, min_speed: float) -> tuple[list[str], float]:
    data = json.load(open(path, encoding="utf-8"))
    bad, worst = [], 1.0
    for name, track in data.get("actors", {}).items():
        keys = track.get("keys", [])
        yaw = 0.0
        prev = None
        for k in keys:
            yaw = k.get("yaw", yaw)
            k = dict(k, yaw=yaw)
            if prev is not None:
                dt = k["t"] - prev["t"]
                dx = k["pos"][0] - prev["pos"][0]
                dz = k["pos"][2] - prev["pos"][2]
                d = math.hypot(dx, dz)
                if dt > 1e-6 and d / dt >= min_speed and not (prev.get("hide") or k.get("hide")):
                    ya = math.radians(prev["yaw"])
                    look = (-math.sin(ya), -math.cos(ya))
                    dot = (look[0] * dx + look[1] * dz) / d
                    worst = min(worst, dot)
                    if dot < min_dot:
                        bad.append(f"  {name} {prev['t']:.2f}-{k['t']:.2f}s: moves ({dx:+.2f},{dz:+.2f}) at "
                                   f"{d / dt:.1f} studs/s facing yaw {prev['yaw']:.0f} -> dot {dot:+.2f}")
            prev = k
    return bad, worst


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--min-dot", type=float, default=0.5)
    ap.add_argument("--min-speed", type=float, default=0.4)
    a = ap.parse_args()
    fail = False
    for f in a.files:
        bad, worst = audit(f, a.min_dot, a.min_speed)
        print(f"{'FAIL' if bad else 'PASS'} {f}: worst facing dot {worst:+.2f} over moving segments")
        for line in bad:
            print(line)
        fail = fail or bool(bad)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
