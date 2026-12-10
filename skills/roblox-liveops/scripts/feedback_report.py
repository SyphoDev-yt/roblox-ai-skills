#!/usr/bin/env python3
"""Gather player feedback into one report, sorted by theme and by WHERE it was written.

    feedback_report.py --dir <game> --pull                    new mailbox notes via Open Cloud
    feedback_report.py --dir <game> --csv export.csv          + the Creator Dashboard Feedback export
    feedback_report.py --dir <game> --ai ai_report.txt        + the pasted AI "See full report" text
    feedback_report.py --dir <game> --notes notes.json        offline: a JSON list of note records

Roblox ships two feedback sources already (Creator Dashboard > Audience >
Feedback: rating comments with a CSV export, and an AI report once there are
20+ comments). The mailbox adds notes that carry the onboarding step and the
minute they were written. This puts all three in one place.

--pull reads ONLY notes newer than the last run (liveops/feedback/cursor.json
holds the last key seen; keys sort by time), so nothing is counted twice. It
needs ROBLOX_API_KEY (an Open Cloud key with data-store read on the experience)
and place.universe_id in design/liveops.json. It reads the LIVE feedback store
(stores[feedback.store]); --store-suffix _test reads a test place's copy.

Themes are a deterministic keyword first pass so the counts are reproducible.
They are not the summary: the session that runs this reads every note in the
report and writes the summary and the ONE hypothesis (SKILL.md, the tune loop).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liveops  # noqa: E402

THEMES = [
    ("bug", ["bug", "broken", "glitch", "error", "doesn't work", "doesnt work", "not working", "crash", "fell through", "reset my"]),
    ("lag", ["lag", "laggy", "fps", "freez", "slow", "stutter", "ping"]),
    ("stuck or confused", ["stuck", "confus", "how do", "how to", "where do", "where is", "don't know", "dont know", "what do i", "can't find", "cant find", "lost"]),
    ("balance", ["too hard", "too easy", "hard", "grind", "expensive", "op ", "overpowered", "boss", "warden", "level", "xp", "damage", "weak"]),
    ("ui", ["button", "screen", "menu", "ui", "text", "can't see", "cant see", "mobile", "phone"]),
    ("request", ["add ", "please", "should", "wish", "want", "more ", "could you", "pls"]),
    ("praise", ["love", "fun", "great", "best", "awesome", "cool", "amazing", "good game"]),
]


def theme_of(text: str) -> list[str]:
    t = f" {text.lower()} "
    hits = [name for name, words in THEMES if any(w in t for w in words)]
    return hits or ["other"]


# ----------------------------------------------------------------------------- sources

def api(url: str, key: str) -> dict:
    req = urllib.request.Request(url, headers={"x-api-key": key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def pull(game: Path, c: dict, suffix: str, cursor: str | None) -> tuple[list[dict], str | None]:
    key = os.environ.get("ROBLOX_API_KEY")
    universe = c["place"].get("universe_id")
    if not key:
        sys.exit("--pull needs ROBLOX_API_KEY (Open Cloud key with data-store read on this experience)")
    if not isinstance(universe, int):
        sys.exit("--pull needs place.universe_id in design/liveops.json")
    store = c["stores"][c["feedback"]["store"]] + suffix
    base = f"https://apis.roblox.com/cloud/v2/universes/{universe}/data-stores/{urllib.parse.quote(store)}/entries"
    ids, token = [], None
    while True:
        q = {"maxPageSize": "256"}
        if token:
            q["pageToken"] = token
        page = api(f"{base}?{urllib.parse.urlencode(q)}", key)
        for e in page.get("dataStoreEntries", []):
            eid = e.get("id") or str(e.get("path", "")).rsplit("/", 1)[-1]
            if eid.startswith("fb-") and (cursor is None or eid > cursor):
                ids.append(eid)
        token = page.get("nextPageToken")
        if not token:
            break
    ids.sort()
    notes = []
    for eid in ids:
        e = api(f"{base}/{urllib.parse.quote(eid)}", key)
        v = e.get("value")
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except json.JSONDecodeError:
                v = {"text": v}
        if isinstance(v, dict) and v.get("text"):
            v["key"] = eid
            v["source"] = "mailbox"
            notes.append(v)
    return notes, (ids[-1] if ids else cursor)


def from_csv(path: Path) -> list[dict]:
    """The dashboard export's column names are not documented, so find them:
    the longest free-text column is the comment, a column named like date/time
    is the time. Anything else is kept as-is under `extra`."""
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig", newline="")))
    if not rows:
        return []
    cols = rows[0].keys()
    text_col = next((k for k in cols if any(w in k.lower() for w in ("comment", "feedback", "text", "review"))), None)
    if text_col is None:
        text_col = max(cols, key=lambda k: sum(len(r.get(k) or "") for r in rows))
    time_col = next((k for k in cols if any(w in k.lower() for w in ("date", "time"))), None)
    out = []
    for r in rows:
        t = (r.get(text_col) or "").strip()
        if t:
            out.append({"text": t, "source": "dashboard", "when": r.get(time_col, "") if time_col else "",
                        "extra": {k: v for k, v in r.items() if k not in (text_col, time_col)}})
    return out


# ----------------------------------------------------------------------------- report

def build(c: dict, notes: list[dict], ai_text: str | None) -> str:
    for n in notes:
        n["themes"] = theme_of(str(n.get("text", "")))
    by_theme: dict[str, list[dict]] = {}
    for n in notes:
        for th in n["themes"]:
            by_theme.setdefault(th, []).append(n)
    steps = [s["key"] for s in c["onboarding"]["steps"]]
    by_step: dict[str, int] = {}
    for n in notes:
        if n.get("source") == "mailbox":
            by_step[str(n.get("step", "none"))] = by_step.get(str(n.get("step", "none")), 0) + 1

    md = [f"# Feedback report: {c['game']}", "",
          f"{len(notes)} notes ({sum(1 for n in notes if n.get('source') == 'mailbox')} from the mailbox, "
          f"{sum(1 for n in notes if n.get('source') == 'dashboard')} from the dashboard export). "
          f"Generated {time.strftime('%Y-%m-%d %H:%M')}.", "",
          "## Summary (write this after reading every note below)", "",
          "- Themes that matter:", "- The step or minute they cluster at:", "- ONE hypothesis and the ONE Config edit to test it:", "",
          "## Theme counts (keyword first pass, reproducible, not the summary)", "",
          "| theme | notes |", "|---|---|"]
    for th, ns in sorted(by_theme.items(), key=lambda kv: -len(kv[1])):
        md.append(f"| {th} | {len(ns)} |")
    if by_step:
        md += ["", "## Mailbox notes by onboarding step reached", "",
               "A pile-up on one step is a stuck point. Compare it with the onboarding funnel's biggest drop.", "",
               "| last step reached | notes |", "|---|---|"]
        for s in steps + sorted(set(by_step) - set(steps)):
            if s in by_step:
                md.append(f"| {s} | {by_step[s]} |")
    if ai_text:
        md += ["", "## Roblox AI feedback report (pasted)", "", ai_text.strip()]
    md += ["", "## Every note, by theme", ""]
    for th, ns in sorted(by_theme.items(), key=lambda kv: -len(kv[1])):
        md += [f"### {th} ({len(ns)})", ""]
        for n in ns:
            where = ""
            if n.get("source") == "mailbox":
                where = f" _(step {n.get('step', '?')}, minute {n.get('minute', '?')}, v{n.get('placeVersion', '?')})_"
            elif n.get("when"):
                where = f" _({n['when']})_"
            md.append(f"- {str(n.get('text', '')).strip()}{where}")
        md.append("")
    return "\n".join(md) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--store-suffix", default="", help="read a test/studio copy, e.g. _test")
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--ai", type=Path)
    ap.add_argument("--notes", type=Path)
    ap.add_argument("--all", action="store_true", help="--pull: ignore the cursor and read every note")
    a = ap.parse_args()
    game = Path(a.dir).expanduser().resolve()
    c = liveops.load(game)
    outdir = game / "liveops" / "feedback"
    outdir.mkdir(parents=True, exist_ok=True)
    cursor_file = outdir / f"cursor{a.store_suffix}.json"

    notes: list[dict] = []
    new_cursor = None
    if a.pull:
        cursor = None if a.all or not cursor_file.exists() else json.loads(cursor_file.read_text())["last"]
        got, new_cursor = pull(game, c, a.store_suffix, cursor)
        print(f"mailbox: {len(got)} new note(s) since {cursor or 'the start'}")
        notes += got
    if a.notes:
        notes += [dict(n, source=n.get("source", "mailbox")) for n in json.loads(a.notes.read_text(encoding="utf-8"))]
    if a.csv:
        got = from_csv(a.csv)
        print(f"dashboard export: {len(got)} comment(s)")
        notes += got
    ai_text = a.ai.read_text(encoding="utf-8") if a.ai else None
    if not notes and not ai_text:
        print("nothing to report (no new notes, no CSV, no AI report)")
        return 0
    out = outdir / f"report_{time.strftime('%Y-%m-%d_%H%M')}.md"
    liveops.write_lf(out, build(c, notes, ai_text))
    liveops.write_lf(outdir / f"raw_{time.strftime('%Y-%m-%d_%H%M')}.json", json.dumps(notes, indent=1, ensure_ascii=False))
    if new_cursor:
        liveops.write_lf(cursor_file, json.dumps({"last": new_cursor}))
    print(f"wrote {out.relative_to(game)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
