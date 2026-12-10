#!/usr/bin/env python3
"""Apply an .rbxmx model's instance tree to the open Studio place WITHOUT Rojo.

DEFECT IT EXISTS FOR (2026-10-07, a creature game, section 3): the Rojo plugin that
answered the Connect prompt was the Creator Store copy (7.2.1) while the CLI was
7.4.1. The map file carried five floor `Texture` instances, and the old plugin
threw `RbxDom EncodedValue: unexpected Content value 'rbxassetid://...'` inside
applyPatch. Every later reconnect failed in the same place, so Studio kept the
section-2 blockout (Grass floors, box arenas) while the file on disk was the
finished map, and nothing in the Output said so. Two cheap probes caught it:
`Zone2.Floor.Material` read Grass where the file said Snow (token 1328).

This walks the rbxmx, emits ONE Luau script that finds each instance by its path
under the given parent, creates it if missing, and writes every plain property
(token/enum, float, int, bool, string, Color3, Color3uint8, Vector3,
CoordinateFrame). Instances that exist in Studio but not in the file are
destroyed, so the result matches the file. Content properties (MeshId,
TextureID, Texture) are skipped on purpose: MeshId is not script-writable, and
Content is the thing that broke the plugin.

It is a recovery tool. When Rojo reconnects later the tree already matches, so
the patch is near-empty.

Usage:
  rbxmx_apply.py --rbxmx src/workspace/Map.rbxmx --parent workspace --out apply_map.luau
  studio_mcp.py luau --file apply_map.luau
"""
from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET

ENUM_PROPS = {  # property name -> Enum type, for <token> values
    "Material": "Material", "Shape": "PartType", "Face": "NormalId",
    "TopSurface": "SurfaceType", "BottomSurface": "SurfaceType",
    "LeftSurface": "SurfaceType", "RightSurface": "SurfaceType",
    "FrontSurface": "SurfaceType", "BackSurface": "SurfaceType",
    "FormFactor": None, "formFactorRaw": None, "shape": "PartType",
}
RENAME = {"size": "Size", "shape": "Shape", "Color3uint8": "Color"}
SKIP = {"Name", "Tags", "AttributesSerialize", "SourceAssetId", "UniqueId",
        "HistoryId", "Capabilities", "DefinesCapabilities", "formFactorRaw",
        "FormFactor", "PhysicalConfigData", "Velocity", "RotVelocity",
        "AssemblyLinearVelocity", "AssemblyAngularVelocity", "CollisionGroupId",
        "ScriptGuid", "MaterialVariantSerialized"}


def lua_str(s: str) -> str:
    return json.dumps(s)


def value(tag: str, el: ET.Element, name: str) -> str | None:
    t = lambda k: el.find(k).text  # noqa: E731
    if tag == "token":
        # Roblox accepts an enum property assigned its integer Value, so no
        # per-property Enum table is needed (the old table missed every UI enum)
        return str(int(el.text))
    if tag == "UDim2":
        return f"UDim2.new({t('XS')}, {t('XO')}, {t('YS')}, {t('YO')})"
    if tag == "UDim":
        return f"UDim.new({t('S')}, {t('O')})"
    if tag == "Vector2":
        return f"Vector2.new({t('X')}, {t('Y')})"
    if tag == "Rect2D":
        mn, mx = el.find("min"), el.find("max")
        return (f"Rect.new({mn.find('X').text}, {mn.find('Y').text}, "
                f"{mx.find('X').text}, {mx.find('Y').text})")
    if tag == "ColorSequence":
        v = [float(x) for x in el.text.split()]
        kps = [f"ColorSequenceKeypoint.new({v[i]}, Color3.new({v[i+1]}, {v[i+2]}, {v[i+3]}))"
               for i in range(0, len(v), 5)]
        return "ColorSequence.new({" + ", ".join(kps) + "})"
    if tag == "NumberSequence":
        v = [float(x) for x in el.text.split()]
        kps = [f"NumberSequenceKeypoint.new({v[i]}, {v[i+1]}, {v[i+2]})" for i in range(0, len(v), 3)]
        return "NumberSequence.new({" + ", ".join(kps) + "})"
    if tag == "NumberRange":
        a, b = el.text.split()[:2]
        return f"NumberRange.new({a}, {b})"
    if tag == "Font":
        fam = el.find("Family/url").text
        w, st = el.find("Weight").text, el.find("Style").text
        return f"Font.new({lua_str(fam)}, Enum.FontWeight:FromValue({int(w)}), Enum.FontStyle.{st})"
    if tag in ("float", "double", "int", "int64"):
        return repr(float(el.text)) if tag in ("float", "double") else str(int(el.text))
    if tag == "bool":
        return "true" if el.text.strip() == "true" else "false"
    if tag == "string":
        return lua_str(el.text or "")
    if tag == "Color3":
        return f"Color3.new({t('R')}, {t('G')}, {t('B')})"
    if tag == "Color3uint8":
        v = int(el.text)
        return f"Color3.fromRGB({(v >> 16) & 255}, {(v >> 8) & 255}, {v & 255})"
    if tag == "Vector3":
        return f"Vector3.new({t('X')}, {t('Y')}, {t('Z')})"
    if tag == "CoordinateFrame":
        k = ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"]
        return "CFrame.new(" + ", ".join(t(x) for x in k) + ")"
    return None


def name_of(item: ET.Element) -> str:
    for p in item.find("Properties"):
        if p.get("name") == "Name":
            return p.text or ""
    return item.get("class")


def attributes(b64: str) -> list[tuple[str, str]]:
    """Decode AttributesSerialize into (name, luau literal) pairs.

    DEFECT IT FIXES (2026-10-15, a feedback screen): attributes were in
    SKIP, so a screen applied with this tool shipped without its IconName,
    ClosesPage and OpensPage attributes - the close button drew as an empty red
    square and could not close the page, while every edit-mode gate was green.
    Format: u32 count, then per attribute u32 name length + name, u8 type, value.
    Handled: 0x02 string, 0x03 bool, 0x05 float, 0x06 double, 0x0E Vector2,
    0x0F Color3, 0x11 Vector3. Anything else is reported and
    skipped (it would need its own encoder, and UI specs only use these three)."""
    import base64
    import struct
    raw = base64.b64decode(b64 or "")
    if len(raw) < 4:
        return []
    out, (count,), i = [], struct.unpack_from("<I", raw, 0), 4
    for _ in range(count):
        (ln,) = struct.unpack_from("<I", raw, i)
        name = raw[i + 4:i + 4 + ln].decode("utf-8")
        i += 4 + ln
        typ = raw[i]
        i += 1
        if typ == 0x02:
            (sl,) = struct.unpack_from("<I", raw, i)
            out.append((name, lua_str(raw[i + 4:i + 4 + sl].decode("utf-8"))))
            i += 4 + sl
        elif typ == 0x03:
            out.append((name, "true" if raw[i] else "false"))
            i += 1
        elif typ == 0x06:
            (d,) = struct.unpack_from("<d", raw, i)
            out.append((name, repr(d)))
            i += 8
        elif typ == 0x05:  # float32
            (f,) = struct.unpack_from("<f", raw, i)
            out.append((name, repr(f)))
            i += 4
        elif typ == 0x0E:  # Vector2: 2 x float32
            x, y = struct.unpack_from("<ff", raw, i)
            out.append((name, f"Vector2.new({x!r}, {y!r})"))
            i += 8
        elif typ == 0x11:  # Vector3: 3 x float32
            # 2026-11-09 DUSKFIRE section 2: map cover nodes carry a Vector3
            # "Protects" direction; skipping it silently left every bot with no
            # usable cover while the instance count looked complete.
            x, y, z = struct.unpack_from("<fff", raw, i)
            out.append((name, f"Vector3.new({x!r}, {y!r}, {z!r})"))
            i += 12
        elif typ == 0x0F:  # Color3: 3 x float32
            r, g, b = struct.unpack_from("<fff", raw, i)
            out.append((name, f"Color3.new({r!r}, {g!r}, {b!r})"))
            i += 12
        else:
            print(f"  attribute {name}: type 0x{typ:02x} not handled; skipped (and every attribute after it)")
            break
    return out


def emit(item: ET.Element, var: str, parent: str, lines: list[str], n: list[int], k: int = 1) -> None:
    """`k` is this item's 1-based ordinal among its siblings of the same name.

    DEFECT (2026-11-09, DUSKFIRE section 2): lookups were by name alone, so 12
    sibling Parts all named "Spawn" (and 80 "CoverNode") collapsed into ONE
    instance rewritten twelve times - the map arrived with 1 spawn while the
    instance count printed by this script still read 311."""
    cls = item.get("class")
    nm = name_of(item)
    lines.append(f"local {var} = get({parent}, {lua_str(nm)}, {lua_str(cls)}, {k})")
    for p in item.find("Properties"):
        pname = p.get("name")
        if pname == "AttributesSerialize":
            for an, av in attributes(p.text or ""):
                lines.append(f"pcall(function() {var}:SetAttribute({lua_str(an)}, {av}) end)")
            continue
        if pname in SKIP or p.tag in ("Content", "BinaryString", "SharedString", "Ref"):
            continue
        v = value(p.tag, p, pname)
        if v is None:
            continue
        lines.append(f"set({var}, {lua_str(RENAME.get(pname, pname))}, {v})")
    counts: dict[str, int] = {}
    for c in item.findall("Item"):
        n[0] += 1
        cv = f"i{n[0]}"
        cn = name_of(c)
        counts[cn] = counts.get(cn, 0) + 1
        lines.append("do")
        emit(c, cv, var, lines, n, counts[cn])
        lines.append("end")
    keep = ", ".join(f"[{lua_str(k)}] = {v}" for k, v in counts.items())
    lines.append(f"prune({var}, {{{keep}}})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rbxmx", required=True)
    ap.add_argument("--parent", default="workspace", help="Luau expression for the parent")
    ap.add_argument("--out", required=True)
    ap.add_argument("--strip-root", action="store_true",
                    help="apply the ROOT item's children to --parent (for a rojo-built Folder wrapper)")
    ap.add_argument("--no-prune", action="store_true",
                    help="never destroy instances missing from the file")
    a = ap.parse_args()
    root = ET.parse(a.rbxmx).getroot()
    lines = [
        "local created, written, failed, pruned = 0, 0, {}, 0",
        "local function enumOf(e, v) for _, it in e:GetEnumItems() do if it.Value == v then return it end end end",
        "local function get(p, n, c, k) k = k or 1 local x = nil local seen = 0 "
        "for _, ch in p:GetChildren() do if ch.Name == n then seen += 1 if seen == k then x = ch break end end end "
        "if x and x.ClassName ~= c then x:Destroy() x = nil end "
        "if not x then x = Instance.new(c) x.Name = n x.Parent = p created += 1 end return x end",
        "local function set(x, k, v) if v == nil then return end local ok, e = pcall(function() x[k] = v end) "
        "if ok then written += 1 elseif #failed < 20 then table.insert(failed, x.Name .. '.' .. k .. ': ' .. tostring(e)) end end",
        "local prune",
        "prune = function(x, keep) local seen = {} "
        "for _, c in x:GetChildren() do seen[c.Name] = (seen[c.Name] or 0) + 1 "
        "if seen[c.Name] > (keep[c.Name] or 0) then c:Destroy() pruned += 1 end end end",
    ]
    n = [0]
    tops = root.findall("Item")
    if a.strip_root:
        tops = [c for t in tops for c in t.findall("Item")]
    if a.no_prune:
        lines.append("prune = function() end")
    for i, item in enumerate(tops):
        lines.append("do")
        emit(item, f"r{i}", a.parent, lines, n)
        lines.append("end")
    lines.append("pcall(function() game:GetService('ChangeHistoryService'):SetWaypoint('rbxmx_apply') end)")
    lines.append("return game:GetService('HttpService'):JSONEncode({created = created, written = written, pruned = pruned, failed = failed})")
    open(a.out, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print(f"wrote {a.out}: {n[0] + len(tops)} instances")


if __name__ == "__main__":
    main()
