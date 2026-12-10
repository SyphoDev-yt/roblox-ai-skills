"""Every element that ships hidden must have code that shows it.

    python verify_shown.py --ui src/StarterGui --client src/client

THE DEFECT THIS EXISTS FOR, measured on a finished game. The slot
cooldowns and every toast and hint shipped with Visible = false, and nothing ever
set it true. The code wrote their text and size on time, so verify_labels passed
and the numbers in a probe looked right, while the player saw nothing at all. A
child's Visible proves nothing either: ToastText was switched on inside a
ToastPanel that stayed hidden.

The check is on the build, the same as verify_labels: walk the .model.json for
Visible = false, then look for a line that names the element and changes its
visibility, either on that line or through a local it was assigned to. An element
that is meant to stay hidden until something else reparents or clones it is listed
with --allow.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# A local read from a line is followed this far for its .Visible write.
FOLLOW_LINES = 20
SHOWS = re.compile(r"show|visible|toggle", re.I)


def hidden_names(node, out):
    props = node.get("Properties") or node.get("properties") or {}
    vis = props.get("Visible")
    if isinstance(vis, dict):
        vis = vis.get("Bool")
    name = node.get("Name") or node.get("name")
    if vis is False and name:
        out.add(name)
    for child in node.get("Children") or node.get("children") or []:
        hidden_names(child, out)


def names_it(name: str, line: str) -> bool:
    # Shop{key}Owned in a template string can only be matched against the name.
    for template in re.findall(r"`([^`]*\{[^`]*)`", line):
        parts = re.split(r"\{[^}]*\}", template)
        if re.fullmatch(".*".join(re.escape(x) for x in parts), name):
            return True
    if not re.search(r"\d", name):
        return re.search(rf"\b{re.escape(name)}\b", line) is not None
    # Slot1Shade is written `Slot{i}Shade`: every non-digit part on one line.
    return all(seg in line for seg in re.split(r"\d+", name) if seg)


def is_shown(name: str, files: list[list[str]]) -> bool:
    for lines in files:
        for i, line in enumerate(lines):
            if not names_it(name, line):
                continue
            if SHOWS.search(line):
                return True
            local = re.match(r"\s*local\s+(\w+)\b", line)
            if local:
                write = re.compile(rf"\b{local.group(1)}\.Visible\s*=")
                if any(write.search(x) for x in lines[i + 1:i + 1 + FOLLOW_LINES]):
                    return True
    return False


def run(ui: Path, client: Path, allow: set[str]) -> list[str]:
    names: set[str] = set()
    for path in ui.rglob("*.model.json"):
        hidden_names(json.loads(path.read_text(encoding="utf-8")), names)
    files = [p.read_text(encoding="utf-8").splitlines()
             for p in client.rglob("*") if p.suffix in (".luau", ".lua")]
    return sorted(n for n in names - allow if not is_shown(n, files))


def self_test() -> int:
    tree = {"Name": "Gui", "Children": [
        {"Name": "Panel", "Properties": {"Visible": False}},
        {"Name": "Slot1Shade", "Properties": {"Visible": False}},
        {"Name": "Slot1Lock", "Properties": {"Visible": False}},
        {"Name": "Stamp", "Properties": {"Visible": {"Bool": False}}}]}
    names: set[str] = set()
    hidden_names(tree, names)
    code = ['local shade = find(`Slot{i}Shade`)', 'shade.Size = size',
            'show(`Slot{n}Lock`, true)', 'local stamp = find("Stamp")', 'stamp.Visible = done']
    missing = sorted(n for n in names if not is_shown(n, [code]))
    ok = missing == ["Panel", "Slot1Shade"]
    print(f"  {'PASS' if ok else 'MISS'}  self-test found {missing}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ui", default="src/StarterGui")
    ap.add_argument("--client", default="src/client")
    ap.add_argument("--allow", default="", help="comma-separated names that stay hidden on purpose")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    missing = run(Path(a.ui), Path(a.client), {x for x in a.allow.split(",") if x})
    for name in missing:
        print(f"[fail] never_shown  {name} ships hidden and no client code shows it")
    print(f"{len(missing)} hidden element(s) nothing can show")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
