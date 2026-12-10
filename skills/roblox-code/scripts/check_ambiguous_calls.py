#!/usr/bin/env python3
"""Find Luau lines that start with "(" right after a statement that ends in a value: Luau parses
them as a CALL of that value, not as a new statement.

DEFECT IT EXISTS FOR (2026-10-08, a live game's travel system): the code was

    lastTravel[player] = now
    (char :: Model):PivotTo(cf)

which Luau reads as `lastTravel[player] = now(char :: Model):PivotTo(cf)`, a runtime error
("attempt to call a number value"). rojo build, selene, stylua and 31 lune specs all passed, and
stylua then JOINED the two lines, hiding it further. Only a playtest found it. Fix the source by
binding a local (`local model = char :: Model; model:PivotTo(cf)`) or with a leading ";".

    check_ambiguous_calls.py [src_dir ...]      # exit 1 on any finding
    check_ambiguous_calls.py --self-test
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# a previous line ending like this opens a new statement or continues an expression: safe
SAFE_END = re.compile(r"(\bthen|\bdo|\belse|\bend|\bwhile|\bif|\belseif|\buntil|\brepeat|\breturn|\band|\bor|\bnot|\bin|[=(,{\[+\-*/%^.<>~]|\.\.|function\s*\([^)]*\))\s*$")


def scan(text: str, name: str) -> list[str]:
    out, prev = [], ""
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.split("--", 1)[0].rstrip() if not raw.lstrip().startswith("--[") else ""
        s = line.strip()
        if not s:
            continue
        if s.startswith("(") and prev and not SAFE_END.search(prev) and not prev.endswith(";"):
            out.append(f"{name}:{i}: line starts with '(' after '{prev[-40:]}' - Luau reads it as a call")
        prev = s
    return out


def self_test() -> int:
    bad = "local t = {}\nt.x = now\n(char :: Model):PivotTo(cf)\n"
    good = "if back then\n\t(char :: Model):PivotTo(back)\nend\nlocal m = char :: Model\nm:PivotTo(cf)\n"
    ok = bool(scan(bad, "bad")) and not scan(good, "good")
    print("self-test", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    roots = [Path(a) for a in sys.argv[1:]] or [Path("src")]
    found = []
    for root in roots:
        for f in sorted(root.rglob("*.luau")):
            found += scan(f.read_text(encoding="utf-8", errors="replace"), str(f))
    for x in found:
        print(x)
    print(f"{len(found)} ambiguous call(s)")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
