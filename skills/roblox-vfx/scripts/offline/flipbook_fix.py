"""Patch dumps with the flipbook values Lune 0.8.9 cannot read.

Newer Studio writes ParticleFlipbookLayout.Custom (enum value 4) with FlipbookSizeX / FlipbookSizeY and
FlipbookBlendFrames. Lune 0.8.9's reflection data predates them, so `emitter.FlipbookLayout` errors on those
emitters and the dump has no layout at all (678 of 2,955 emitters in the 2026-11-28 packs).
This reads the three properties straight from the binary chunks and writes them into the dump.
usage: python -P tools/flipbook_fix.py <raw file (uncompressed chunks)> <dump.json>
"""
import collections
import json
import struct
import sys

LAYOUT = {0: "None", 1: "Grid2x2", 2: "Grid4x4", 3: "Grid8x8", 4: "Custom"}


def strings(body, n):
    out, p = [], 0
    for _ in range(n):
        ln = struct.unpack_from("<I", body, p)[0]
        out.append(body[p + 4:p + 4 + ln].decode("utf8", "replace"))
        p += 4 + ln
    return out


def interleaved_u32(body, n):
    return [(body[i] << 24) | (body[n + i] << 16) | (body[2 * n + i] << 8) | body[3 * n + i] for i in range(n)]


def zigzag(u):
    return (u >> 1) ^ -(u & 1)


def main(raw, dump):
    d = open(raw, "rb").read()
    pos = 32
    classes, props = {}, collections.defaultdict(dict)
    while pos < len(d):
        name = d[pos:pos + 4]
        _, ul = struct.unpack_from("<II", d, pos + 4)
        pos += 16
        body = d[pos:pos + ul]
        pos += ul
        if name == b"INST":
            cid = struct.unpack_from("<I", body, 0)[0]
            ln = struct.unpack_from("<I", body, 4)[0]
            cname = body[8:8 + ln].decode("latin1")
            count = struct.unpack_from("<I", body, 9 + ln)[0]
            classes[cid] = (cname, count)
        elif name == b"PROP":
            cid = struct.unpack_from("<I", body, 0)[0]
            ln = struct.unpack_from("<I", body, 4)[0]
            pn = body[8:8 + ln].decode("latin1")
            props[cid][pn] = (body[8 + ln], body[9 + ln:])
        elif name == b"END\x00":
            break
    rows = []
    for cid, (cname, n) in classes.items():
        if cname != "ParticleEmitter":
            continue
        P = props[cid]
        names = strings(P["Name"][1], n)
        tex = strings(P["Texture"][1], n) if "Texture" in P and P["Texture"][0] == 1 else [None] * n
        lay = interleaved_u32(P["FlipbookLayout"][1], n) if "FlipbookLayout" in P else [0] * n
        sx = [zigzag(u) for u in interleaved_u32(P["FlipbookSizeX"][1], n)] if "FlipbookSizeX" in P else [None] * n
        sy = [zigzag(u) for u in interleaved_u32(P["FlipbookSizeY"][1], n)] if "FlipbookSizeY" in P else [None] * n
        bl = list(P["FlipbookBlendFrames"][1][:n]) if "FlipbookBlendFrames" in P else [None] * n
        for i in range(n):
            rows.append((names[i], tex[i], lay[i], sx[i], sy[i], bl[i]))
    by = collections.defaultdict(list)
    byname = collections.defaultdict(list)
    for r in rows:
        by[(r[0], r[1])].append(r)
        byname[r[0]].append(r)
    doc = json.load(open(dump, encoding="utf8"))
    fixed = amb = blend = 0
    for rec in doc["records"]:
        if rec["class"] != "ParticleEmitter":
            continue
        p = rec["props"]
        cands = by.get((rec["name"], p.get("Texture"))) or byname.get(rec["name"]) or []
        if not cands:
            continue
        vals = {c[2:] for c in cands}
        c = cands[0]
        if len(vals) > 1:
            # several emitters share name + texture with different layouts: keep the one that matches what Lune did read
            known = (p.get("FlipbookLayout") or {}).get("Enum", "").split(".")[-1]
            pick = [x for x in cands if (LAYOUT.get(x[2]) == known if known else x[2] == 4)]
            c = pick[0] if pick else c
            amb += 1
        if "FlipbookLayout" not in p:
            p["FlipbookLayout"] = {"Enum": "ParticleFlipbookLayout." + LAYOUT.get(c[2], "Custom")}
            fixed += 1
        if c[2] == 4 and c[3]:
            p["FlipbookSizeX"], p["FlipbookSizeY"] = c[3], c[4]
        if c[5] is not None:
            p["FlipbookBlendFrames"] = bool(c[5])
            blend += 1 if c[5] else 0
    json.dump(doc, open(dump, "w", encoding="utf8"))
    print(f"{dump}: emitters={len(rows)} layout filled={fixed} ambiguous={amb} blendFrames on={blend}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
