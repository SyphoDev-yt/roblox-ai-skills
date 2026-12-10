#!/usr/bin/env python3
"""Apply the ATTRIBUTES of Rojo .model.json trees to the open Studio place, without Rojo.

DEFECT IT EXISTS FOR (2026-10-08, live-playtest fixes on a launched game): rbxmx_apply.py skips
AttributesSerialize (a binary blob in .rbxmx), so every instance it CREATED arrived with no
attributes. The UI is attribute-driven: OpensPage/ClosesPage wire page buttons, IconName is how
icons and patterns get their image at runtime, Screen names a ScreenGui. The new Travel button
opened nothing and new icons stayed blank, while every gate (verify_ui, name contract, rojo build)
was green because they read the FILES, which were correct.

.model.json stores attributes as plain JSON ("attributes": {"OpensPage": "TravelMenu"}), so this
walks each tree and emits ONE Luau script that finds every instance by its name path under
--parent and calls SetAttribute for each value (string, number, bool; typed {"Vector3": [...]}
etc. are passed through where Luau can build them). It returns how many it set and which paths it
could not find, so the push is also the check.

    apply_attributes.py --parent game.StarterGui --out work/ui/apply_attrs.luau src/ui/*.model.json
    # then: studio_mcp.py luau --file work/ui/apply_attrs.luau
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def lua_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return lua_str(v)
    if isinstance(v, dict) and len(v) == 1:
        (k, x), = v.items()
        if k in ("String", "Bool", "Float32", "Float64", "Int32", "Int64"):
            return lua_value(x)
        if k == "Vector3":
            return f"Vector3.new({x[0]}, {x[1]}, {x[2]})"
        if k == "Vector2":
            return f"Vector2.new({x[0]}, {x[1]})"
        if k == "Color3":
            return f"Color3.new({x[0]}, {x[1]}, {x[2]})"
        if k == "UDim2":
            (a, b), (c, d) = x
            return f"UDim2.new({a}, {b}, {c}, {d})"
    return None


def walk(node: dict, path: list[str], out: list[str], skipped: list[str]):
    attrs = node.get("attributes") or {}
    for k, v in attrs.items():
        lv = lua_value(v)
        if lv is None:
            skipped.append(f"{'/'.join(path)}.{k}")
            continue
        segs = ", ".join(lua_str(p) for p in path)
        out.append(f"set({{{segs}}}, {lua_str(k)}, {lv})")
    for c in node.get("children", []):
        walk(c, path + [c.get("name", c.get("className", "?"))], out, skipped)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="+")
    ap.add_argument("--parent", default="game.StarterGui")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lines, skipped = [], []
    for m in a.models:
        p = Path(m)
        tree = json.loads(p.read_text(encoding="utf-8"))
        root = p.name.removesuffix(".model.json")
        walk(tree, [root], lines, skipped)
    head = f"""local parent = {a.parent}
local setn, missing = 0, {{}}
local function set(path, k, v)
	local node = parent
	for _, seg in path do
		node = node and node:FindFirstChild(seg)
	end
	if not node then
		if #missing < 20 then table.insert(missing, table.concat(path, "/")) end
		return
	end
	node:SetAttribute(k, v)
	setn += 1
end
"""
    tail = '\nreturn string.format("set %d attributes; missing %d: %s", setn, #missing, table.concat(missing, ", "))\n'
    Path(a.out).write_text(head + "\n".join(lines) + tail, encoding="utf-8")
    print(f"wrote {a.out}: {len(lines)} attributes from {len(a.models)} tree(s)"
          + (f"; {len(skipped)} untranslatable: {skipped[:5]}" if skipped else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
