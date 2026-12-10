"""Record a Studio window with ffmpeg gdigrab while a playtest runs.

    python <roblox-cutscene>/scripts/record.py --title "<Place name> - Roblox Studio" --seconds 62 --out work/rec/take1.mp4

Restores and fronts the window first: gdigrab fails on a minimised window, and Studio throttles an
unfocused playtest to a few percent speed, which looks exactly like a broken cutscene clock.
"""
import argparse
import ctypes
import os
import subprocess
import time

user32 = ctypes.windll.user32


def find_window(title):
    hwnd = user32.FindWindowW(None, title)
    if not hwnd:
        raise SystemExit(f"window not found: {title!r}")
    return hwnd


def front(hwnd):
    SW_RESTORE, SW_MAXIMIZE = 9, 3
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.ShowWindow(hwnd, SW_MAXIMIZE)
    # Windows refuses SetForegroundWindow from a background process. A synthetic ALT tap makes
    # this process the last input source, which lifts the lock; attaching input covers the rest.
    VK_MENU, KEYUP = 0x12, 0x2
    user32.keybd_event(VK_MENU, 0, 0, 0)
    user32.keybd_event(VK_MENU, 0, KEYUP, 0)
    fg = user32.GetForegroundWindow()
    cur = user32.GetWindowThreadProcessId(fg, None)
    tgt = user32.GetWindowThreadProcessId(hwnd, None)
    user32.AttachThreadInput(cur, tgt, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(cur, tgt, False)
    time.sleep(0.4)
    return user32.GetForegroundWindow() == hwnd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    hwnd = find_window(a.title)
    print("foreground:", front(hwnd), flush=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", str(a.fps),
           "-i", f"title={a.title}", "-t", str(a.seconds),
           "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", a.out]
    subprocess.run(cmd, check=True)
    print("wrote", a.out, "foreground at end:", user32.GetForegroundWindow() == hwnd)


if __name__ == "__main__":
    main()
