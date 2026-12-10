#!/usr/bin/env python3
"""Push a Rojo project's Luau sources into the open Studio place WITHOUT Rojo.

DEFECT IT EXISTS FOR (2026-10-07, a creature game, section 3): Rojo dropped its
session mid-section (the Creator Store plugin 7.2.1 aborted a patch on a Content
value from the 7.4.1 server), its panel would not come back on screen, and two
workers had edited src/client while it was down. Nothing tells you which edits
reached Studio. This reads default.project.json, maps every .luau file under a
`$path` directory the way Rojo does (init.server/init.client/init make the folder
a script; .server.luau -> Script, .client.luau -> LocalScript, else
ModuleScript), and emits ONE Luau script that compares each Source and writes
only the ones that differ, creating missing scripts. It returns the changed and
created paths, so the push is also the check.

It only touches scripts; .rbxmx/.model.json are left to Rojo or rbxmx_apply.py.

Usage:
  push_sources.py --project default.project.json --out push.luau
  studio_mcp.py luau --file push.luau
"""
from __future__ import annotations

import argparse
import json
import os


def lua_long(s: str) -> str:
    eq = "="
    while f"]{eq}]" in s or f"[{eq}[" in s:
        eq += "="
    return f"[{eq}[\n{s}]{eq}]"


def walk(dirpath: str, svc_path: list[str], out: list[tuple[list[str], str, str]]) -> None:
    entries = sorted(os.listdir(dirpath))
    for init, cls in (("init.server.luau", "Script"), ("init.client.luau", "LocalScript"), ("init.luau", "ModuleScript")):
        if init in entries:
            out.append((svc_path, cls, open(os.path.join(dirpath, init), encoding="utf-8").read()))
    for e in entries:
        full = os.path.join(dirpath, e)
        if os.path.isdir(full):
            walk(full, svc_path + [e], out)
        elif e.endswith(".luau") and not e.startswith("init."):
            if e.endswith(".server.luau"):
                name, cls = e[: -len(".server.luau")], "Script"
            elif e.endswith(".client.luau"):
                name, cls = e[: -len(".client.luau")], "LocalScript"
            else:
                name, cls = e[: -len(".luau")], "ModuleScript"
            out.append((svc_path + [name], cls, open(full, encoding="utf-8").read()))


def collect(node: dict, path: list[str], base: str, out: list) -> None:
    if "$path" in node:
        p = os.path.join(base, node["$path"])
        if os.path.isdir(p):
            walk(p, path, out)
    for k, v in node.items():
        if not k.startswith("$") and isinstance(v, dict):
            collect(v, path + [k], base, out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="default.project.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    base = os.path.dirname(os.path.abspath(a.project))
    tree = json.load(open(a.project, encoding="utf-8"))["tree"]
    items: list = []
    collect(tree, [], base, items)
    L = [
        "local changed, created = {}, {}",
        "local function node(path, cls)",
        "  local x = game:GetService(path[1])",
        "  for i = 2, #path do",
        "    local c = x:FindFirstChild(path[i])",
        "    local want = (i == #path) and cls or 'Folder'",
        "    if not c then c = Instance.new(want) c.Name = path[i] c.Parent = x table.insert(created, table.concat(path, '/', 1, i)) end",
        "    x = c",
        "  end",
        "  return x",
        "end",
        "local function put(path, cls, src)",
        "  local s = node(path, cls)",
        "  if s:IsA('LuaSourceContainer') and s.Source ~= src then s.Source = src table.insert(changed, table.concat(path, '/')) end",
        "end",
    ]
    for path, cls, src in items:
        lua_path = "{" + ", ".join(json.dumps(p) for p in path) + "}"
        L.append(f"put({lua_path}, {json.dumps(cls)}, {lua_long(src)})")
    L.append("return game:GetService('HttpService'):JSONEncode({scripts = %d, changed = changed, created = created})" % len(items))
    open(a.out, "w", encoding="utf-8", newline="\n").write("\n".join(L))
    print(f"wrote {a.out}: {len(items)} scripts")


if __name__ == "__main__":
    main()
