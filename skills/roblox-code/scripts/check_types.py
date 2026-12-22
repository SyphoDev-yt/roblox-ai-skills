#!/usr/bin/env python3
"""Gate 7: luau-lsp type check, calibrated so it only FAILS on certain bugs.

Why calibrated: on four real projects (a herding game, an arena shooter and two
obbies, 2026-12-02) a raw strict-mode analyze printed 40-153 errors each, and
most were false alarms that come from how Roblox code is written, not bugs:

  * Knit's init returns KnitServer | KnitClient, so every controller's
    Knit.CreateController reads as "Key not found in table 'KnitServer'";
  * children found by name (char.HumanoidRootPart, part.PointLight,
    FindFirstChild(...).Visible) read as "Key not found in external type".

A gate that fails on those fails on every project, gets skipped, and then
catches nothing. So this gate FAILS only on the classes that were real every
time they appeared in those four projects:

  SyntaxError      the file does not parse
  Unknown global   a name used before it exists (one obby called
                   handleUseLifeRequest before its local was declared - a nil
                   call at runtime; another read PLATFORM_SPACING, never defined)
  Unknown require  a require path that resolves to nothing
  DeprecatedApi    Humanoid:LoadAnimation, wait(), SetPrimaryPartCFrame,
                   BreakJoints, Player:LoadCharacter ... the agent's favourite
                   outdated calls; each message names the replacement

Every other TypeError is ADVISORY: counted and listed with --verbose, never a
failure. Read them when a bug is hard to find; a "Key 'X' not found in external
type 'Part'" next to a typo like 'Postion' is a real bug.

    check_types.py                     # from the project root
    check_types.py --dir <root> --verbose
    check_types.py --refresh-defs      # force a fresh Roblox definitions file

Needs luau-lsp on PATH (aftman: JohnnyMorganz/luau-lsp@1.70.1) and rojo.
Run from check.py as gate 7; analyze takes about 3 seconds.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

DEFS_URL = "https://luau-lsp.pages.dev/type-definitions/globalTypes.None.d.luau"
DEFS = Path(__file__).resolve().parent.parent / "defs" / "globalTypes.None.d.luau"
STRICT_BASE = Path(__file__).resolve().parent.parent / "defs" / "strict.luaurc"
DEFS_MAX_AGE_DAYS = 7

# The line shape: <path>[ <datamodel path>](line,col): <Class>: <message>
LINE = re.compile(r"^(?P<file>.+?)(?: \[[^\]]*\])?\((?P<pos>\d+,\d+)\): (?P<kind>[A-Za-z]+): (?P<msg>.*)$")

HARD = [
    ("SyntaxError", lambda k, m: k == "SyntaxError", "fix the syntax; nothing in this file runs"),
    ("Unknown global", lambda k, m: k == "TypeError" and m.startswith("Unknown global"),
     "declare it (local/Config) BEFORE this line, or fix the spelling"),
    ("Unknown require", lambda k, m: k == "TypeError" and m.startswith("Unknown require"),
     "the required module does not exist at that path (check default.project.json and the name)"),
    ("DeprecatedApi", lambda k, m: k == "DeprecatedApi", "use the replacement the message names"),
]

RED, GREEN, YELLOW, DIM, RESET = "\033[31m", "\033[32m", "\033[33m", "\033[2m", "\033[0m"


def ensure_defs(force: bool) -> Path | None:
    DEFS.parent.mkdir(parents=True, exist_ok=True)
    if not STRICT_BASE.exists():
        STRICT_BASE.write_text('{"languageMode": "strict"}\n', encoding="utf-8")
    stale = not DEFS.exists() or (time.time() - DEFS.stat().st_mtime) > DEFS_MAX_AGE_DAYS * 86400
    if force or stale:
        try:
            tmp = DEFS.with_suffix(".tmp")
            # The host answers 403 to urllib's default User-Agent, so name this tool instead.
            req = urllib.request.Request(DEFS_URL, headers={"User-Agent": "roblox-code-check-types"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                tmp.write_bytes(resp.read())
            if tmp.stat().st_size < 100_000:
                raise ValueError("definitions file looks truncated")
            tmp.replace(DEFS)
        except Exception as e:  # offline is fine if an older copy exists
            if not DEFS.exists():
                print(f"  {RED}FAIL{RESET}  could not download Roblox definitions: {e}")
                return None
            print(f"        {DIM}definitions refresh failed ({e}); using the cached copy{RESET}")
    return DEFS


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--verbose", action="store_true", help="also list advisory type errors")
    ap.add_argument("--refresh-defs", action="store_true")
    a = ap.parse_args()

    root = Path(a.dir).expanduser().resolve()
    if not (root / "default.project.json").exists():
        raise SystemExit(f"no default.project.json in {root}")
    if not shutil.which("luau-lsp"):
        print(f"  {RED}FAIL{RESET}  luau-lsp not on PATH")
        print("        aftman add --global JohnnyMorganz/luau-lsp@1.70.1  (or add it to the project's aftman.toml)")
        return 1
    defs = ensure_defs(a.refresh_defs)
    if defs is None:
        return 1

    # Sourcemap paths are relative to the cwd, so analyze MUST run from the root
    # with the sourcemap there (run from elsewhere, every require is "Unknown").
    sm = subprocess.run(["rojo", "sourcemap", "default.project.json", "-o", "sourcemap.json"],
                        cwd=root, capture_output=True, text=True)
    if sm.returncode != 0:
        print(f"  {RED}FAIL{RESET}  rojo sourcemap failed:\n{sm.stderr[-800:]}")
        return 1

    # src only: lune/ and tests/ run under Lune, whose `@lune/fs` style requires
    # and globals are not Roblox ones (every Lune require read as "Unknown").
    # Gate 2 (lune run test) already proves those files by running them.
    targets = ["src"] if (root / "src").is_dir() else []
    if not targets:
        print(f"  {DIM}skip  luau-lsp - no src/{RESET}")
        return 0
    cmd = ["luau-lsp", "analyze", "--platform=roblox", "--sourcemap=sourcemap.json",
           f"--definitions:@roblox={defs}", f"--base-luaurc={STRICT_BASE}",
           "--ignore=**/Packages/**", "--ignore=**/ServerPackages/**", "--ignore=**/DevPackages/**",
           "--ignore=**/_Index/**", *targets]
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=600)
    out = (p.stdout or "") + (p.stderr or "")

    hard: list[tuple[str, str, str, str]] = []
    advisory: list[str] = []
    for raw in out.splitlines():
        m = LINE.match(raw.strip())
        if not m:
            continue
        kind, msg = m["kind"], m["msg"]
        if kind in ("LocalUnused", "FunctionUnused", "ImportUnused", "LocalShadow", "SameLineStatement"):
            continue  # style lints: selene's job
        f = m["file"]
        try:
            f = str(Path(f).resolve().relative_to(root))
        except Exception:
            pass
        where = f"{f}:{m['pos'].split(',')[0]}"
        for name, test, fix in HARD:
            if test(kind, msg):
                hard.append((name, where, msg, fix))
                break
        else:
            advisory.append(f"{where}  {kind}: {msg}")

    if hard:
        print(f"  {RED}FAIL{RESET}  luau-lsp        (types: {len(hard)} certain bug(s))")
        for name, where, msg, fix in hard[:40]:
            print(f"        {where.replace(chr(92), '/')}  {msg}")
            print(f"          {DIM}fix: {fix}{RESET}")
        if len(hard) > 40:
            print(f"        {DIM}... {len(hard) - 40} more{RESET}")
    else:
        print(f"  {GREEN}PASS{RESET}  luau-lsp        (types: no syntax / unknown global / bad require / deprecated API)")

    if advisory:
        shapes = Counter(re.sub(r"'[^']*'", "'X'", s.split("  ", 1)[1])[:70] for s in advisory)
        print(f"        {YELLOW}{len(advisory)} advisory type error(s){RESET} {DIM}(not a failure; --verbose lists them){RESET}")
        if a.verbose:
            for s in advisory[:80]:
                print(f"        {DIM}{s}{RESET}")
        else:
            for shape, n in shapes.most_common(3):
                print(f"        {DIM}{n:4d}  {shape}{RESET}")
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
