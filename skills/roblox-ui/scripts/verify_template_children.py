"""Prove the children code looks up INSIDE a cloned template are really there.

    python verify_template_children.py --ui src/ui \
        --require PartyScreen:PartyRowTemplate/FeedButton:button \
                  PartyScreen:DenCellTemplate/FeedButton:button \
                  TreatShop:OfferRowTemplate/OfferName:text

THE DEFECT (found in a real build). The generated name contract
(your name_contract.json, checked by verify_name_contract.py)
lists only names OUTSIDE templates, because a template's children are found per
clone (`row:FindFirstChild("FeedButton", true)`) rather than from the ScreenGui.
So deleting FeedButton from DenCellTemplate, or renaming OfferPrice inside
OfferRowTemplate, left every gate green: the contract never mentioned them and
verify_labels only checks the other direction (a label nobody writes). At
runtime that is a FindFirstChild returning nil - silently, every feed button
missing - which is exactly the class of bug those gates were written to stop.

Each --require is  Screen:Template/Child[:kind]  where kind is one of
  text    the child is a TextLabel/TextButton/TextBox
  button  the child is an ImageButton/TextButton (code connects .Activated)
  any     (default) it exists
The child is searched RECURSIVELY under the template, like FindFirstChild(n, true)
(patterned surfaces put children under Face/Content). "Template" may also be the
literal name of a non-template container. A requirement that matches no screen or
no template is a FAILURE, not a skip: a verifier that cannot find its target has
failed.

--self-test removes one required child from a copy of the tree and asserts the
check goes red.

Exit 0 all present, 1 any missing.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

TEXT = {"TextLabel", "TextButton", "TextBox"}
BUTTON = {"ImageButton", "TextButton"}


def _n(node, key):
    return node.get(key[0].lower() + key[1:], node.get(key))


def find_all(node, name):
    out = []
    for c in _n(node, "Children") or []:
        if _n(c, "Name") == name:
            out.append(c)
        out.extend(find_all(c, name))
    return out


def check(trees, reqs):
    bad = []
    for req in reqs:
        try:
            screen, rest = req.split(":", 1)
            kind = "any"
            if rest.count(":"):
                rest, kind = rest.rsplit(":", 1)
            tmpl, child = rest.split("/", 1)
        except ValueError:
            bad.append(f"{req}: malformed (want Screen:Template/Child[:kind])")
            continue
        root = trees.get(screen)
        if root is None:
            bad.append(f"{req}: no screen {screen}.model.json")
            continue
        holders = find_all(root, tmpl)
        if not holders:
            bad.append(f"{req}: no '{tmpl}' in {screen}")
            continue
        for h in holders:
            hits = find_all(h, child)
            if not hits:
                bad.append(f"{req}: '{child}' missing inside {tmpl}")
                continue
            cls = _n(hits[0], "ClassName")
            if kind == "text" and cls not in TEXT:
                bad.append(f"{req}: '{child}' is a {cls}, code writes .Text")
            if kind == "button" and cls not in BUTTON:
                bad.append(f"{req}: '{child}' is a {cls}, code connects .Activated")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ui", required=True, type=Path, help="folder of <Screen>.model.json")
    ap.add_argument("--require", nargs="+", required=True)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    trees = {}
    for f in sorted(a.ui.glob("*.model.json")):
        trees[f.name[: -len(".model.json")]] = json.loads(f.read_text(encoding="utf-8"))
    if not trees:
        print(f"no .model.json under {a.ui}")
        return 1
    if a.self_test:
        screen, rest = a.require[0].split(":", 1)
        tmpl, child = rest.split(":")[0].split("/", 1)
        broken = copy.deepcopy(trees)

        def strip(n):
            kids = _n(n, "Children") or []
            kids[:] = [c for c in kids if _n(c, "Name") != child]
            for c in kids:
                strip(c)
        for h in find_all(broken[screen], tmpl):
            strip(h)
        red = check(broken, a.require[:1])
        print("self-test:", "PASS (went red)" if red else "FAIL (stayed green)")
        return 0 if red else 1
    bad = check(trees, a.require)
    for b in bad:
        print("  [FAIL]", b)
    print(f"template children: {len(a.require)} required, {len(bad)} missing")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
