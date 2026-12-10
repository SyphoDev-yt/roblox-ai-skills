#!/usr/bin/env python3
"""Play a harvested pack effect in the sim, with the pack's own timing.

    python -P scripts/offline/os_to_sim.py <lib>/os-packs-.../effects/<pack>/<effect>.json [--name os_x] [--scale-time 1]

Writes sim/effects/<name>.json and copies the 420 px previews of its textures into sim/textures/os/<id>.png
(from <lib root>/.cache/tex_hi). It is a STUDY VIEW of someone else's effect: reference only, never shipped.

What is carried over: every Part (as an invisible carrier at its place relative to the effect root), Attachments
(nested ones flattened), ParticleEmitters with all properties, Beams with their endpoints, PointLights, and the timeline
the pack recorded in attributes (EmitDelay, EmitCount, EmitDuration; beams: EmitDelay, EffectDuration, Width0/1 Start -> End,
Transparency_Scale).
What is NOT (v1, 2026-11-28): MeshParts / SpecialMeshes (their geometry is a Roblox asset we do not hold), Trails on
bezier carriers, Size_/Squash_ curve attributes (already baked into the emitter's own sequences by the pack's tool).
The result lists what was skipped. Previews are 420 px, so an 8x8 sheet is soft: judge layering and timing, not crispness.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil

SKILL = pathlib.Path(__file__).resolve().parents[2]


def aid(s):
    m = re.search(r"(\d{5,})", str(s or ""))
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("effect")
    ap.add_argument("--name")
    ap.add_argument("--lib-root", help="library root holding .cache/tex_hi (default: three levels above the effect file)")
    ap.add_argument("--y", type=float, default=None, help="force the root height (default: keep the pack's)")
    a = ap.parse_args()
    src = pathlib.Path(a.effect).resolve()
    eff = json.loads(src.read_text(encoding="utf8"))
    lib = pathlib.Path(a.lib_root).resolve() if a.lib_root else src.parents[3]
    texdir = SKILL / "sim" / "textures" / "os"
    texdir.mkdir(parents=True, exist_ok=True)
    name = a.name or ("os_" + re.sub(r"[^A-Za-z0-9]+", "_", eff["pack"])[:16] + "__" + re.sub(r"[^A-Za-z0-9]+", "_", src.stem))
    instances, timeline = [], []
    skipped = {"mesh": 0, "trail": 0, "tex_missing": 0}
    n = [0]
    root_pos = [None]
    pathmap = {}

    def uid(prefix):
        n[0] += 1
        return f"{prefix}{n[0]}"

    def tex(v):
        i = aid(v)
        if not i:
            return v
        srcp = lib / ".cache" / "tex_hi" / f"{i}.png"
        if srcp.exists():
            dst = texdir / f"{i}.png"
            if not dst.exists():
                shutil.copy(srcp, dst)
            return f"sim:os/{i}"
        skipped["tex_missing"] += 1
        return "sim:soft_dot"

    def place(cf):
        c = list(cf or [0, 0, 0, 0, 0, 0])
        if root_pos[0] is None:
            root_pos[0] = c[:3]
        y = c[1] if a.y is None else a.y + (c[1] - root_pos[0][1])
        return [round(c[0] - root_pos[0][0], 4), round(y, 4), round(c[2] - root_pos[0][2], 4)] + c[3:6]

    def emit_events(node, path):
        at = node.get("attrs") or {}
        p = node["props"]
        delay = at.get("EmitDelay", 0) or 0
        if p.get("Enabled"):
            return
        cnt = at.get("EmitCount")
        dur = at.get("EmitDuration", 0) or 0
        if cnt is None:
            cnt = max(1, min(60, round((p.get("Rate") or 10) * 0.1)))
        timeline.append({"t": round(delay, 4), "do": "emit", "target": path, "count": int(cnt) if float(cnt).is_integer() else cnt})
        # ForgeVFX-style emitters repeat nothing by themselves; a window (EmitDuration) keeps the emitter open
        if dur and (p.get("Rate") or 0) > 0:
            timeline.append({"t": round(delay, 4), "do": "enable", "target": path, "duration": round(dur, 4)})

    def beam_events(node, path):
        at = node.get("attrs") or {}
        delay = at.get("EmitDelay", 0) or 0
        ed = at.get("EffectDuration")
        dur = ed["NumberRange"][1] if isinstance(ed, dict) else (ed or 0.6)
        timeline.append({"t": round(delay, 4), "do": "enable", "target": path, "duration": round(dur, 4)})
        for w in ("Width0", "Width1", "CurveSize0", "CurveSize1"):
            if w + "_Start" in at and w + "_End" in at:
                timeline.append({"t": round(delay, 4), "do": "tween", "target": path, "prop": w, "from": at[w + "_Start"], "to": at[w + "_End"], "time": round(dur, 4), "style": "Quad", "dir": "Out"})
        if (at.get("Transparency_Scale_End") or 1) > (at.get("Transparency_Scale_Start") or 1):
            timeline.append({"t": round(delay + dur * 0.35, 4), "do": "tween", "target": path, "prop": "Transparency",
                             "to": {"NumberSequence": [[0, 1, 0], [1, 1, 0]]}, "time": round(dur * 0.65, 4), "style": "Quad", "dir": "In"})

    def kids_of(node, part, part_path, base, origin_path):
        """Attach VFX children of `node` to the sim part; `base` = accumulated attachment offset."""
        for ch in node.get("children", []):
            c = ch["class"]
            if c in ("Attachment", "Bone"):
                cf = ((ch.get("props") or {}).get("CFrame") or {}).get("CFrame") or [0, 0, 0, 0, 0, 0]
                pos = [base[i] + cf[i] for i in range(3)]
                an = uid("a")
                att = {"class": "Attachment", "name": an, "label": ch["name"], "CFrame": [round(x, 4) for x in pos] + cf[3:6], "children": []}
                part["children"].append(att)
                pathmap[origin_path + "/" + ch["name"]] = f"{part_path}.{an}"
                for g in ch.get("children", []):
                    gc = g["class"]
                    if gc == "ParticleEmitter":
                        en = uid("e")
                        props = dict(g["props"])
                        props["Texture"] = tex(props.get("Texture"))
                        if not props.get("Enabled"):
                            props["Rate"] = props.get("Rate") or 0
                        att["children"].append({"class": "ParticleEmitter", "name": en, "label": g["name"], "props": props})
                        emit_events(g, f"{part_path}.{an}.{en}")
                    elif gc == "Beam":
                        beams.append((g, att, f"{part_path}.{an}"))
                    elif gc == "PointLight":
                        att["children"].append({"class": "PointLight", "name": uid("l"), "props": g["props"]})
                    elif gc == "Trail":
                        skipped["trail"] += 1
                kids_of(ch, part, part_path, pos, origin_path + "/" + ch["name"])
            elif c == "ParticleEmitter":
                en = uid("e")
                props = dict(ch["props"])
                props["Texture"] = tex(props.get("Texture"))
                part["children"].append({"class": "ParticleEmitter", "name": en, "label": ch["name"], "props": props})
                emit_events(ch, f"{part_path}.{en}")
            elif c == "Beam":
                beams.append((ch, part, part_path))
            elif c in ("Part", "MeshPart", "UnionOperation", "WedgePart"):
                walk_part(ch, origin_path + "/" + ch["name"])
            elif c in ("Model", "Folder", "Configuration"):
                walk_group(ch, origin_path + "/" + ch["name"])
            elif c == "Trail":
                skipped["trail"] += 1
            elif c == "SpecialMesh":
                skipped["mesh"] += 1

    beams = []

    def walk_part(node, origin_path):
        p = node.get("props") or {}
        if node["class"] == "MeshPart":
            skipped["mesh"] += 1
        pn = uid("p")
        size = (p.get("Size") or {}).get("Vector3") or [1, 1, 1]
        part = {"class": "Part", "name": pn, "label": node["name"], "CFrame": place((p.get("CFrame") or {}).get("CFrame")), "Size": size, "Transparency": 1, "children": []}
        instances.append(part)
        kids_of(node, part, pn, [0, 0, 0], origin_path)

    def walk_group(node, origin_path):
        # a Model / Folder / bare Attachment root: give loose VFX children a carrier part at the origin
        carrier = None
        for ch in node.get("children", []):
            if ch["class"] in ("Part", "MeshPart", "UnionOperation", "WedgePart"):
                walk_part(ch, origin_path + "/" + ch["name"])
            elif ch["class"] in ("Model", "Folder", "Configuration"):
                walk_group(ch, origin_path + "/" + ch["name"])
            else:
                if carrier is None:
                    pn = uid("p")
                    carrier = {"class": "Part", "name": pn, "label": node["name"], "CFrame": place(None) if root_pos[0] else [0, 3, 0, 0, 0, 0], "Size": [1, 1, 1], "Transparency": 1, "children": []}
                    if root_pos[0] is None:
                        root_pos[0] = [0, 0, 0]
                    instances.append(carrier)
                kids_of({"children": [ch]}, carrier, carrier["name"], [0, 0, 0], origin_path)

    t = eff["tree"]
    if t["class"] in ("Part", "MeshPart", "UnionOperation", "WedgePart"):
        walk_part(t, "")
    else:
        walk_group({"name": t["name"], "children": [t] if t["class"] in ("Attachment", "ParticleEmitter", "Beam") else t.get("children", [])}, "")

    nb = 0
    for g, holder, hpath in beams:
        p = dict(g["props"])
        ends = []
        for key in ("Attachment0", "Attachment1"):
            ref = p.get(key) or {}
            sp = pathmap.get("/" + ref.get("path", "")) if isinstance(ref, dict) and ref.get("path") is not None else None
            ends.append(sp)
        if not all(ends):
            continue
        p["Attachment0"], p["Attachment1"] = ends
        p["Texture"] = tex(p.get("Texture"))
        p["Enabled"] = False
        bn = uid("b")
        holder["children"].append({"class": "Beam", "name": bn, "label": g["name"], "props": p})
        beam_events(g, f"{hpath}.{bn}")
        nb += 1

    timeline.sort(key=lambda e: e["t"])
    dur = max([eff["summary"].get("duration") or 2] + [e["t"] + e.get("duration", 0) + e.get("time", 0) for e in timeline]) + 0.3
    # frame it: aim at the middle of the emitters, stand back by the biggest sprite
    pts, big = [], 4.0
    for part in instances:
        for ch in part["children"]:
            if ch["class"] == "Attachment":
                ems = [e for e in ch["children"] if e["class"] in ("ParticleEmitter", "Beam")]
                if ems:
                    pts.append([part["CFrame"][i] + ch["CFrame"][i] for i in range(3)])
            else:
                ems = [ch] if ch["class"] in ("ParticleEmitter", "Beam") else []
                if ems:
                    pts.append(part["CFrame"][:3])
            for e in ems:
                sz = (e.get("props") or {}).get("Size")
                if isinstance(sz, dict) and "NumberSequence" in sz:
                    big = max(big, max(k[1] for k in sz["NumberSequence"]))
                elif e["class"] == "Beam":
                    big = max(big, (e["props"].get("Width0") or 1))
    pts = pts or [[0, 3, 0]]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    mid = [(lo[i] + hi[i]) / 2 for i in range(3)]
    span = max(hi[i] - lo[i] for i in range(3))
    dist = max(16.0, min(140.0, 1.5 * big + 0.9 * span + 8))
    cam = {"pos": [round(mid[0] + dist * 0.55, 2), round(mid[1] + dist * 0.28, 2), round(mid[2] + dist * 0.78, 2)], "at": [round(x, 2) for x in mid], "fov": 55}
    out = {"name": name, "duration": round(dur, 2), "note": f"STUDY VIEW of {eff['pack']} / {eff['name']} (open-source pack, reference only)",
           "camera": cam, "stage": {"ground": "dark", "sky": "overcast", "dummy": False, "grid": {"tile": 4, "base": "#3a3d43", "line": "#7f848c", "width": 3}},
           "instances": instances, "timeline": timeline}
    dst = SKILL / "sim" / "effects" / f"{name}.json"
    dst.write_text(json.dumps(out), encoding="utf8")
    ne = sum(1 for e in timeline if e["do"] == "emit")
    print(f"{dst.name}: parts={len(instances)} emit events={ne} beams={nb}/{len(beams)} duration={out['duration']}s skipped={skipped}")


if __name__ == "__main__":
    main()
