#!/usr/bin/env python3
"""Rebuild a Rojo project into a local .rbxl and reopen it in its OWN Studio window, with no click needed.

    python reload_place.py --dir <game> [--place place/Game.rbxl] [--wait 60]

Why it exists (2026-10-31, a physics game, section 2): the user was on their phone, so nobody could press Connect
in the Rojo plugin (the plugin's offer is a desktop toast, and computer use needs a desktop approval), and six
other Studio windows were open with other projects in them. `rojo build` plus opening the file needs neither.

Disk stays the only source of truth. Only the window whose title holds THIS place's path is closed, so other
projects' windows are never touched. Prints the Studio PID; the MCP lists the window by the file's name.
Do not use it once a place is published and Rojo is connected: it is for local, unminted places.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def ps(script: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True).stdout


def windows() -> list:
    raw = ps("Get-Process RobloxStudioBeta -ErrorAction SilentlyContinue | "
             "Select-Object Id,MainWindowTitle,Path | ConvertTo-Json")
    if not raw.strip():
        return []
    data = json.loads(raw)
    return data if isinstance(data, list) else [data]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--place", default=None, help="default: place/<folder name>.rbxl")
    ap.add_argument("--wait", type=int, default=60, help="seconds to wait for the window title")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    place = (root / a.place) if a.place else root / "place" / f"{root.name}.rbxl"
    place.parent.mkdir(parents=True, exist_ok=True)

    found = windows()
    if not found:
        sys.exit("no Studio process to take the exe path from: open Studio once first")
    exe = found[0]["Path"]
    for w in found:
        if str(place).lower() in (w["MainWindowTitle"] or "").lower():
            ps(f"Stop-Process -Id {w['Id']} -Force")
            print(f"closed this place's window, PID {w['Id']}")
            time.sleep(2)

    built = subprocess.run(["rojo", "build", "default.project.json", "-o", str(place)], cwd=root,
                           capture_output=True, text=True)
    if built.returncode:
        sys.exit(f"rojo build failed:\n{built.stdout}{built.stderr}")
    subprocess.Popen([exe, str(place)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while time.time() - t0 < a.wait:
        for w in windows():
            if str(place).lower() in (w["MainWindowTitle"] or "").lower():
                print(f"open: PID {w['Id']} after {time.time() - t0:.0f} s")
                return
        time.sleep(2)
    sys.exit("the window never showed this place: check for a dialog in Studio")


if __name__ == "__main__":
    main()
