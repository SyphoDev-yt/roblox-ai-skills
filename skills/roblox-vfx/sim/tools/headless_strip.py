#!/usr/bin/env python3
"""Render sim strips HEADLESS: no browser pane, nothing on screen.

WHY (2026-12-04): the sim's check loop ("open the workbench in the built-in browser, call
app.strip") needs a visible browser, and some sessions cannot drive one (for example a
build that must stay inside Claude Code and Studio). This runs
the same workbench in headless Chromium (Python Playwright) from the command line and writes
the same numbered strip + metrics, so an effect is judged before Studio with no window at all.

    python headless_strip.py <effect.json> [more.json ...] --times 0.05,0.1,0.2,0.4,0.8 \
        --out <dir> [--cols 6 --w 320 --h 180] [--view '{"ground":"dark"}']
Writes <out>/<effect>_strip.png and <effect>_metrics.json; exit 1 if a page error or an
all-black strip (luma < 2 on every frame: the effect never drew) is seen.
"""
from __future__ import annotations

import argparse
import base64
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

SIM = Path(__file__).resolve().parent.parent


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def newest_shell():
    """The pip playwright may want a browser build that is not installed while an older one is
    (measured 2026-12-04): fall back to the newest installed headless shell / chromium."""
    root = Path.home() / "AppData/Local/ms-playwright"
    for pat in ("chromium_headless_shell-*/*/chrome-headless-shell.exe", "chromium-*/*/chrome.exe"):
        hits = sorted(root.glob(pat), key=lambda p: int(p.parts[-3].split("-")[-1]), reverse=True)
        if hits:
            return str(hits[0])
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("effects", nargs="+")
    ap.add_argument("--times", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--w", type=int, default=320)
    ap.add_argument("--h", type=int, default=180)
    ap.add_argument("--view", default=None, help="JSON for app.setView after load")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright

    times = [float(x) for x in a.times.split(",")]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    port = free_port()
    srv = subprocess.Popen([sys.executable, str(SIM / "serve.py"), str(port)], cwd=str(SIM),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bad = 0
    try:
        # 2026-12-08: a fixed 0.8 s sleep lost whole texture layers ("connection refused") when the CPU was
        # saturated by parallel Blender builds and serve.py started late. Wait until the port really accepts.
        import socket
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                if srv.poll() is not None:
                    raise RuntimeError("serve.py exited before it started listening")
                time.sleep(0.25)
        else:
            raise RuntimeError(f"serve.py did not listen on {port} within 30 s")
        with sync_playwright() as pw:
            exe = None
            try:
                exe = None if Path(pw.chromium.executable_path).exists() else newest_shell()
            except Exception:
                exe = newest_shell()
            b = pw.chromium.launch(headless=True, executable_path=exe, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                                         "--ignore-gpu-blocklist"])
            pg = b.new_page(viewport={"width": 1280, "height": 720})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"http://127.0.0.1:{port}/index.html")
            for _ in range(120):  # wait_for_function's rAF polling stalls headless (measured): poll by hand
                if pg.evaluate("!!(window.app && window.app.load && window.app.R)"):
                    break
                time.sleep(0.5)
            for f in a.effects:
                d = json.loads(Path(f).read_text(encoding="utf-8"))
                res = pg.evaluate(
                    """async ([d, times, o, view]) => {
                        app.load(d); if (view) app.setView(view); await app.ready();
                        app.strip(times, o); await app.ready();          // first pass warms meshes/textures
                        return await app.strip(times, o);
                    }""",
                    [d, times, {"cols": a.cols, "w": a.w, "h": a.h}, json.loads(a.view) if a.view else None],
                )
                name = Path(f).stem
                png = base64.b64decode(res["png"].split(",", 1)[1])
                (out / f"{name}_strip.png").write_bytes(png)
                (out / f"{name}_metrics.json").write_text(json.dumps(res["metrics"], indent=1))
                lum = [round(m.get("luma", 0), 1) for m in res["metrics"]]
                dark = all(x < 2 for x in lum)
                bad += dark
                print(f"{name}: luma {lum}{'  ALL BLACK' if dark else ''}")
            if errs:
                print("PAGE ERRORS:", *errs[:5], sep="\n  ")
                bad += 1
            b.close()
    finally:
        srv.terminate()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
