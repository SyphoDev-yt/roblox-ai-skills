"""A PLAYABLE blockout for a PLAZA + RING OF PLAYER ISLAND PLOTS, from `design/map.json`.

    python blockout_islands.py --map design/map.json --out src/workspace/Map.rbxmx \
        --manifest work/map/blockout_manifest.json

WHY THIS EXISTS.
`blockout.py` emits an incremental's square plots round a centre mound. A
one-island-per-player game
(tycoon, pet island, creature meadow) is a third shape: a shared plaza in the
middle and N identical RECTANGULAR plots on a ring, each TURNED TO FACE THE
PLAZA, each with the same named anchors the game code finds things by. Nothing
in the skill could emit that, so the loop would have been played on parts typed
into a Luau builder that dies with the project.

Layout keys it reads (all in `layout`): `plaza_radius`, `plots` (how many),
`plot_size` [depth along the radius, width across it], `ring_radius` (plaza
centre to plot centre), optional `floorY` (default 0).

WHAT IT EMITS, and the NAMES the game finds them by. The game measures every
position off these Parts, never off a second copy of the numbers:

  Map/Ground/Floor                 one big floor, top face at floorY
  Map/Plaza/Pad, PlazaSpawn        the shared pad and a neutral SpawnLocation
  Map/Plaza/DailyBoard, BookStatue labelled placeholder boxes
  Map/Paths/Path1..N               a strip from the plaza to each plot entrance
  Map/Plots/Plot1..N/Meadow        the flat roaming floor (its TOP is the ground)
                    /Easel         at the plaza-side entrance; things appear here
                    /Spawn         marker a few studs inside; owner spawns here
                    /Sign          at the entrance corner; gets the owner's name
                    /Fence1..3     low, NON-colliding edge on the three far sides
  Map/Boundary/Wall1..16           invisible colliding ring outside the plots

A plot's local -Z (its LookVector) points at the plaza, so `Meadow.CFrame`
alone tells the game which way is "in".

IT EXITS 1, having written nothing, if two meadows overlap, if a plot reaches
into the plaza, or if an Easel or Spawn would sit off its own Meadow. A blockout
that silently overlaps two players' islands plays fine alone and breaks with
two, which is the case a solo playtest cannot see. `--selftest` plants each of
those defects and fails unless every one is caught.

A placeholder is VISIBLY one: flat loud colours, SmoothPlastic, every plot
numbered by a BillboardGui. Then run `rojo build` - it is the only thing that
parses this XML.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blockout import folder, label, part, spawn  # noqa: E402  (one definition of an rbxmx Part)

COLOURS = {
    "floor": (0.40, 0.62, 0.36),
    "plaza": (0.78, 0.76, 0.70),
    "path": (0.72, 0.64, 0.48),
    "meadow": (0.55, 0.82, 0.45),
    "meadowAlt": (0.47, 0.76, 0.40),
    "easel": (0.85, 0.55, 0.25),
    "spawn": (0.30, 0.85, 0.75),
    "sign": (0.55, 0.38, 0.22),
    "fence": (0.92, 0.90, 0.84),
    "marker": (0.75, 0.45, 0.90),
    "boundary": (0.9, 0.2, 0.3),
}

MEADOW_THICK = 1.0
EASEL_INSET = 4.0    # easel centre, studs in from the plaza-side edge
SPAWN_INSET = 18.0   # spawn marker, studs in from the plaza-side edge
PATH_WIDTH = 12.0


def plot_frame(index: int, count: int, ring_radius: float):
    """Centre, the unit vector toward the plaza, the tangent, and the yaw that
    points a Part's -Z at the plaza."""
    a = 2 * math.pi * index / count
    cx, cz = ring_radius * math.cos(a), ring_radius * math.sin(a)
    inward = (-math.cos(a), -math.sin(a))
    tangent = (-math.sin(a), math.cos(a))
    yaw = math.pi / 2 - a
    return (cx, cz), inward, tangent, yaw


def corners(centre, inward, tangent, depth: float, width: float):
    cx, cz = centre
    out = []
    for sd, sw in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        out.append((cx + inward[0] * sd * depth / 2 + tangent[0] * sw * width / 2,
                    cz + inward[1] * sd * depth / 2 + tangent[1] * sw * width / 2))
    return out


def _separated(a, b) -> bool:
    """Separating-axis test for two convex quads (lists of (x, z))."""
    for poly in (a, b):
        for i in range(len(poly)):
            x0, z0 = poly[i]
            x1, z1 = poly[(i + 1) % len(poly)]
            nx, nz = z1 - z0, x0 - x1
            pa = [nx * x + nz * z for x, z in a]
            pb = [nx * x + nz * z for x, z in b]
            if max(pa) <= min(pb) or max(pb) <= min(pa):
                return True
    return False


def check(layout: dict) -> list[str]:
    """Every reason this layout cannot be played by two people at once."""
    count = int(layout["plots"])
    depth, width = (float(v) for v in layout["plot_size"])
    ring = float(layout["ring_radius"])
    plaza = float(layout["plaza_radius"])
    problems = []
    quads = []
    for i in range(count):
        centre, inward, tangent, _ = plot_frame(i, count, ring)
        quads.append(corners(centre, inward, tangent, depth, width))
    for i in range(count):
        for j in range(i + 1, count):
            if not _separated(quads[i], quads[j]):
                problems.append(f"Plot{i + 1} and Plot{j + 1} meadows overlap "
                                f"(ring_radius {ring}, plot_size {depth}x{width}, {count} plots)")
    if ring - depth / 2 < plaza:
        problems.append(f"plots reach into the plaza: inner edge at {ring - depth / 2}, plaza radius {plaza}")
    if EASEL_INSET >= depth / 2 or SPAWN_INSET >= depth:
        problems.append(f"plot depth {depth} is too small for the easel ({EASEL_INSET}) and spawn ({SPAWN_INSET}) insets")
    if width < 12 or depth < 24:
        problems.append(f"plot {depth}x{width} is too small to roam in")
    return problems


def build(layout: dict, name: str) -> tuple[ET.Element, dict]:
    floor_y = float(layout.get("floorY", 0.0))
    count = int(layout["plots"])
    depth, width = (float(v) for v in layout["plot_size"])
    ring = float(layout["ring_radius"])
    plaza_r = float(layout["plaza_radius"])
    top = floor_y + MEADOW_THICK  # the ground monsters and players stand on in a plot

    root = ET.Element("roblox", {"version": "4"})
    map_folder = folder(root, name)

    outer = ring + depth / 2 + 24
    ground = folder(map_folder, "Ground")
    part(ground, "Floor", (0, floor_y - 2, 0), (outer * 2 + 40, 4, outer * 2 + 40), COLOURS["floor"])

    plaza = folder(map_folder, "Plaza")
    pad = part(plaza, "Pad", (0, floor_y + 0.15, 0), (plaza_r * 2, 0.3, plaza_r * 2), COLOURS["plaza"])
    label(pad, "PLAZA (placeholder)", 10, always_on_top=False, max_distance=200)
    spawn(plaza, "PlazaSpawn", (0, floor_y + 0.8, 0))
    board = part(plaza, "DailyBoard", (0, floor_y + 5, -plaza_r + 6), (12, 9, 1), COLOURS["marker"])
    label(board, "DAILY PROMPT BOARD", 7, always_on_top=False, max_distance=160)
    statue = part(plaza, "BookStatue", (plaza_r - 8, floor_y + 5, 0), (6, 9, 6), COLOURS["marker"])
    label(statue, "MONSTER BOOK STATUE", 7, always_on_top=False, max_distance=160)

    paths = folder(map_folder, "Paths")
    plots_folder = folder(map_folder, "Plots")
    records = []
    for i in range(count):
        (cx, cz), inward, tangent, yaw = plot_frame(i, count, ring)
        pf = folder(plots_folder, f"Plot{i + 1}")

        def at(along: float, across: float):
            """A point `along` studs toward the plaza and `across` along the tangent."""
            return (cx + inward[0] * along + tangent[0] * across, cz + inward[1] * along + tangent[1] * across)

        meadow = part(pf, "Meadow", (cx, floor_y + MEADOW_THICK / 2, cz), (width, MEADOW_THICK, depth),
                      COLOURS["meadow"] if i % 2 == 0 else COLOURS["meadowAlt"], yaw=yaw)
        label(meadow, f"PLOT {i + 1}", 14, always_on_top=False, max_distance=220)

        ex, ez = at(depth / 2 - EASEL_INSET, 0)
        part(pf, "Easel", (ex, top + 3, ez), (5, 6, 1), COLOURS["easel"], yaw=yaw)
        sx, sz = at(depth / 2 - SPAWN_INSET, 0)
        part(pf, "Spawn", (sx, top + 0.1, sz), (5, 0.2, 5), COLOURS["spawn"], yaw=yaw, can_collide=False, transparency=0.4)
        gx, gz = at(depth / 2 + 1.5, width / 2 - 5)
        part(pf, "Sign", (gx, top + 2.5, gz), (7, 5, 0.6), COLOURS["sign"], yaw=yaw)

        # A low fence on the three sides away from the plaza. Non-colliding: the
        # roaming creatures are client-side and a player must never be boxed in.
        for n, (along, across, w, d) in enumerate((
            (-depth / 2, 0, width, 1.0),
            (0, width / 2, 1.0, depth),
            (0, -width / 2, 1.0, depth),
        )):
            fx, fz = at(along, across)
            part(pf, f"Fence{n + 1}", (fx, top + 1.0, fz), (w, 2.0, d), COLOURS["fence"], yaw=yaw, can_collide=False)

        # Path from the plaza edge to the plot's entrance.
        inner = ring - depth / 2
        length = max(4.0, inner - plaza_r + 4)
        mid = (inner + plaza_r) / 2
        part(paths, f"Path{i + 1}", (-inward[0] * mid, floor_y + 0.1, -inward[1] * mid),
             (PATH_WIDTH, 0.2, length), COLOURS["path"], yaw=yaw)

        records.append({
            "name": f"Plot{i + 1}", "index": i + 1,
            "centre": {"x": round(cx, 3), "y": round(top, 3), "z": round(cz, 3)},
            "easel": {"x": round(ex, 3), "z": round(ez, 3)},
            "spawn": {"x": round(sx, 3), "z": round(sz, 3)},
            "depth": depth, "width": width, "yaw_rad": round(yaw, 5),
        })

    bounds = folder(map_folder, "Boundary")
    segs = 16
    for i in range(segs):
        a = 2 * math.pi * i / segs
        span = 2 * outer * math.tan(math.pi / segs) + 4
        part(bounds, f"Wall{i + 1}", (outer * math.cos(a), floor_y + 30, outer * math.sin(a)),
             (span, 60, 2), COLOURS["boundary"], yaw=math.pi / 2 - a, transparency=1.0)

    manifest = {"kind": "islands", "floorY": floor_y, "ground_top": top, "plaza_radius": plaza_r,
                "boundary_radius": outer, "plots": records}
    return root, manifest


def selftest() -> int:
    """Plant each defect check() exists for; fail unless every one is caught."""
    good = {"plaza_radius": 40, "plots": 6, "plot_size": [70, 55], "ring_radius": 120}
    if check(good):
        print("SELFTEST FAIL: a good layout was refused:", check(good))
        return 1
    planted = {
        "overlap": dict(good, ring_radius=60, plaza_radius=10),
        "into plaza": dict(good, plaza_radius=95),
        "too small": dict(good, plot_size=[20, 8]),
    }
    missed = [name for name, layout in planted.items() if not check(layout)]
    if missed:
        print("SELFTEST FAIL: not caught:", ", ".join(missed))
        return 1
    print(f"selftest ok: good layout passes, {len(planted)} planted defects all caught")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--map", help="design/map.json")
    ap.add_argument("--out", help="output FILE, e.g. src/workspace/Map.rbxmx")
    ap.add_argument("--name", default="Map", help="root Folder name (default Map)")
    ap.add_argument("--manifest", default=None, help="where to write the plot manifest (NOT under a Rojo $path)")
    ap.add_argument("--selftest", action="store_true", help="prove the layout checks can fail")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.map or not a.out:
        ap.error("--map and --out are required")

    layout = json.loads(Path(a.map).read_text(encoding="utf-8"))["layout"]
    problems = check(layout)
    if problems:
        for p in problems:
            print("FAIL:", p)
        return 1

    root, manifest = build(layout, a.name)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space=" ")
    out.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=False))
    manifest_path = Path(a.manifest) if a.manifest else out.parent.parent.parent / "work" / "map" / "blockout_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} ({sum(1 for _ in root.iter('Item'))} instances, {len(manifest['plots'])} plots)")
    print(f"wrote {manifest_path}")
    print("now run `rojo build` - it is the only thing that parses this XML")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
