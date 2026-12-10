#!/usr/bin/env python3
"""Report what is actually available before a build starts.

Every row is a live check, never a remembered fact. A note once claimed for six
days that no Open Cloud key existed; the key was there. A build that starts on a
stale belief loses the time at the stage that needed it, which is the worst
possible place to find out.

REQUIRED rows block the build. OPTIONAL rows only close off one stage, and the
report says which.

    preflight.py              # human-readable table
    preflight.py --json       # machine-readable, for the ledger
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

SKILLS = Path.home() / ".claude" / "skills"

# name, required, what it unblocks
STAGE_SKILLS = [
    ("roblox-code", True, "code stage: scaffold + the check.py gates"),
    ("roblox-map", True, "map stage: blockout, prover and contract check"),
    ("roblox-sfx", True, "sfx stage: Creator Store audio by id"),
    ("roblox-ui", True, "ui stage: HUD, menus, icons"),
    ("roblox-market-research", False, "section 1: deep scan and life-cycle stage"),
    ("game-feasibility", False, "section 1: feasibility scorecard"),
    ("roblox-3d-model", False, "mesh stage: route by shape class, paint, upload, install"),
    ("roblox-animation", False, "animation stage, plus uploading clips before publish"),
    ("roblox-vfx", False, "vfx stage: own meshes, textures and Studio kits (needs node, lune, blender)"),
    ("roblox-build-orchestrator", False, "the ledger, stall rule and fan-out decision"),
    ("roblox-cutscene", False, "optional cutscene stage"),
    ("roblox-liveops", False, "going public: funnels, pace sim, mailbox, store guard"),
    ("roblox-game-health", False, "after launch: live analytics and saves"),
    ("roblox-texture-gen", False, "reskin meshes and parts through the official Studio MCP"),
]


def check_cmd(name: str, args: list[str]) -> tuple[bool, str]:
    if not shutil.which(name):
        return False, "not on PATH"
    try:
        p = subprocess.run([name] + args, capture_output=True, text=True, timeout=60)
    except Exception as exc:  # noqa: BLE001 - any failure is the same answer here
        return False, str(exc)[:60]
    out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    line = out[0] if out else ""
    # Aftman shims exit non-zero outside a project that lists the tool. That is
    # not a missing tool, it is a tool that needs a project, so say so exactly.
    if "Aftman error" in line or "no aftman.toml" in line:
        return True, "installed (aftman-managed: run inside a project)"
    if p.returncode != 0:
        return False, line[:60] or f"exit {p.returncode}"
    return True, line[:60]


def check_api_key() -> tuple[bool, str]:
    key = os.environ.get("ROBLOX_API_KEY")
    if not key:
        return False, "ROBLOX_API_KEY unset"
    # A GET for an operation id that cannot exist. Creates nothing, changes
    # nothing. 401 means the key is bad; 404 means it authenticated fine.
    url = "https://apis.roblox.com/assets/v1/operations/00000000-0000-0000-0000-000000000000"
    req = urllib.request.Request(url, headers={"x-api-key": key})
    try:
        urllib.request.urlopen(req, timeout=25)
        return True, "authenticates"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return True, "authenticates (404 on a nonexistent operation, as expected)"
        if exc.code in (401, 403):
            return False, f"key rejected ({exc.code})"
        return False, f"unexpected HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return False, f"unreachable: {type(exc).__name__}"


def check_toolbox() -> tuple[bool, str]:
    url = "https://apis.roblox.com/toolbox-service/v1/marketplace/3?limit=1&keyword=click"
    try:
        with urllib.request.urlopen(url, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return bool(data.get("data")), "reachable, no auth needed"
    except Exception as exc:  # noqa: BLE001
        return False, f"unreachable: {type(exc).__name__}"


def check_blender() -> tuple[bool, str]:
    if shutil.which("blender"):
        return True, "on PATH"
    for base in (Path("C:/Program Files/Blender Foundation"), Path.home() / "blender"):
        if base.is_dir():
            for child in sorted(base.iterdir(), reverse=True):
                exe = child / "blender.exe"
                if exe.exists():
                    return True, f"{child.name} (not on PATH)"
    return False, "not found"


def check_place_saved() -> tuple[bool, str]:
    """Studio open with an unrecoverable place is a run that cannot survive a crash.

    One definition only: `place_state.state()`. This function used to carry its
    own copy of the window-title logic, and the copy went wrong in two ways at
    once - it read `MainWindowTitle` (which returned a bare "RobloxStudio"
    helper window over a correctly saved place) and it rejected a PUBLISHED
    place, which is strictly safer than a local file. Both fixed there.
    """
    import place_state  # noqa: PLC0415

    ok, detail, _ = place_state.state(place_state.resolve_place_id(None))
    return ok, detail


def check_kaggle() -> tuple[bool, str]:
    """KAGGLE IS OFF (2026-10-19): Kaggle's terms ban this use and it got an account banned.

    Preflight no longer calls Kaggle at all. The row stays so a stale LOCAL.md that
    still lists Kaggle gets told why it is not used.
    """
    return False, "OFF: Kaggle's terms ban this use (see roblox-3d-model SKILL.md). Not used"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    rows: list[tuple[str, str, bool, bool, str]] = []  # group, name, ok, required, detail

    for name, required, unblocks in STAGE_SKILLS:
        ok = (SKILLS / name / "SKILL.md").exists()
        rows.append(("skills", name, ok, required, unblocks if ok else f"MISSING - blocks {unblocks}"))

    ok, detail = check_cmd("python", ["--version"])
    rows.append(("tools", "python", ok, True, detail))
    ok, detail = check_cmd("rojo", ["--version"])
    rows.append(("tools", "rojo", ok, True, detail))
    for tool in ("wally", "selene", "stylua", "lune", "luau-lsp"):  # luau-lsp: roblox-code type gate
        ok, detail = check_cmd(tool, ["--version"])
        rows.append(("tools", tool, ok, True, detail))
    ok, detail = check_cmd("git", ["--version"])
    rows.append(("tools", "git", ok, False, detail))
    ok, detail = check_cmd("node", ["--version"])
    rows.append(("tools", "node", ok, False, detail + " - vfx stage (sim/studio_kit.js, phys_audit.js)"))
    ok, detail = check_blender()
    rows.append(("tools", "blender", ok, False, detail + " - mesh, animation and render stages"))

    ok, detail = check_toolbox()
    rows.append(("services", "creator store audio", ok, True, detail))
    ok, detail = check_api_key()
    rows.append(("services", "open cloud key", ok, False, detail + " - upload and publish"))
    ok, detail = check_kaggle()
    rows.append(("services", "kaggle gpu", ok, False, detail + " - mesh generation"))

    ok, detail = check_place_saved()
    rows.append(("studio", "place saved to disk", ok, True, detail))

    if a.json:
        print(json.dumps(
            [{"group": g, "name": n, "ok": o, "required": r, "detail": d} for g, n, o, r, d in rows],
            indent=1,
        ))
    else:
        group = ""
        for g, n, o, r, d in rows:
            if g != group:
                print(f"\n{g}")
                group = g
            mark = "ok  " if o else ("FAIL" if r else "--  ")
            print(f"  {mark} {n:<26} {d}")

    blocking = [n for _, n, o, r, _ in rows if r and not o]
    optional = [n for _, n, o, r, _ in rows if not r and not o]

    print()
    if blocking:
        print(f"BLOCKED: {', '.join(blocking)}")
        print("These are required. Fix them before starting a build.")
    else:
        print("every required check passed.")
    if optional:
        print(f"degraded: {', '.join(optional)} - those stages cannot run, the rest can.")

    # Things no script can check. Say them out loud rather than implying the
    # table is the whole truth.
    print("\nnot checkable from here, confirm by hand:")
    print("  - Studio's BUILT-IN MCP server enabled, and the third-party one OFF")
    print("    (Assistant > ... > Manage MCP Servers > Enable Studio as MCP server;")
    print("     a green indicator means a client connected. See references/mcp.md)")
    print("  - that toggle is still ON: an open bug turns it off after a Studio update")
    print("  - EXACTLY ONE MCP server connected, never two")
    print("  - a universe and place minted by hand, if this run intends to publish")
    print("    (the Universes API cannot create one, and an unsaved place is placeId 0)")
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
