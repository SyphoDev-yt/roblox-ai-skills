"""Live Roblox trend scan: what is breaking out RIGHT NOW, which genres are letting new games in, what moved.

    PYTHONUTF8=1 python trend_scan.py --out <run folder>/trends
    PYTHONUTF8=1 python trend_scan.py --out <run folder>/trends --rotrends 15

Why (2026-11-17): the 2026-11-09 "rising niches" and "wide niche scan" read Roblox's charts by hand in a scratch
folder that was then deleted, so every new run started from nothing and nothing could be compared week to week.
This script makes the chart read repeatable and keeps a snapshot per run, so the second run onwards can say
what rose and what fell since the last one.

What it does:
- pulls every chart on Roblox's Charts page (explore-api get-sorts, all pages): Top Trending, Up-and-Coming,
  Top Playing Now, Top Earning, Top Revisited, and the 16 "Trending in <genre>" charts;
- looks every game up on games.roblox.com (created, updated, visits, description, genre);
- marks BREAKOUTS: games under --young days old (default 120) holding --min-playing+ (default 1,000), or on
  Up-and-Coming. These are the raw material for emerging niches;
- GENRE OPENNESS per "Trending in" chart: the share of that chart's live players held by games under 90 days
  old. A genre where young games hold a big share is letting newcomers in; one where 3-year-old games hold
  everything is not;
- MOVERS: compares with the newest earlier snapshot at least --min-gap hours old (default 20) in --history:
  players then vs now, new to the charts, dropped off. Players swing with time of day, so both pull times are
  printed and a move under 30% is noise;
- optional --rotrends N: for the top N breakouts, reads RoTrends' game page for all-time peak players.
  playing / peak near 1.0 = at or near its peak (rising or holding); under 0.4 = already past it.
  Tracker data, unverified: say so when quoting it.

Writes <out>.md, <out>.json (rows in market_scan's format, so lifecycle.py can read it) and a snapshot into
--history. Stdlib only. Set PYTHONUTF8=1 on Windows: names carry emoji.
"""
import argparse
import glob
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HISTORY = os.path.join(os.path.dirname(HERE), "data", "snapshots")
UA = {"User-Agent": "Mozilla/5.0"}


def get(url, tries=5, raw=False):
    req = urllib.request.Request(url, headers=UA)
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read()
            return body.decode("utf-8", "ignore") if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == tries - 1:
                raise
            time.sleep(4 * 2 ** n)
        except urllib.error.URLError:
            if n == tries - 1:
                raise
            time.sleep(3)


def pull_charts(device, country):
    session = uuid.uuid4()
    sorts, token = {}, ""
    for _ in range(12):
        url = (f"https://apis.roblox.com/explore-api/v1/get-sorts?sessionId={session}"
               f"&device={device}&country={country}")
        if token:
            url += f"&sortsPageToken={urllib.parse.quote(token)}"
        d = get(url)
        for s in d.get("sorts", []):
            if s.get("games"):
                sorts[s["sortId"]] = {"name": s.get("sortDisplayName") or s["sortId"], "games": s["games"]}
        token = d.get("nextSortsPageToken") or ""
        if not token:
            break
        time.sleep(0.5)
    return sorts


def day(s):
    return datetime.fromisoformat(s[:10]).date()


def rotrends_peak(universe):
    t = get(f"https://www.rotrends.com/game/{universe}", raw=True)
    out = {}
    for key in ("alltime_peak_ccu", "rap_7d", "est_avg_session_duration_naive"):
        m = re.search(r'\\"' + key + r'\\":(-?[0-9.]+)', t)
        if m:
            out[key] = float(m.group(1))
    return out


def latest_snapshot(history, min_gap_h, now):
    best = None
    for p in sorted(glob.glob(os.path.join(history, "*.json"))):
        try:
            d = json.load(open(p, encoding="utf-8"))
            t = datetime.fromisoformat(d["pulled_iso"])
        except Exception:  # noqa: BLE001 - a broken snapshot is skipped, not fatal
            continue
        if (now - t).total_seconds() / 3600 >= min_gap_h:
            best = (t, d, p)
    return best


def fmt(n):
    return f"{n:,}" if isinstance(n, int) else str(n)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="write <out>.md and <out>.json")
    ap.add_argument("--device", default="all", help="charts device filter: all, high_end_phone, computer...")
    ap.add_argument("--country", default="all")
    ap.add_argument("--young", type=int, default=120, help="breakout = created within this many days")
    ap.add_argument("--min-playing", type=int, default=1000, help="breakout = at least this many playing")
    ap.add_argument("--rotrends", type=int, default=0, help="read RoTrends peak for the top N breakouts")
    ap.add_argument("--history", default=DEFAULT_HISTORY, help="snapshot folder (kept between runs)")
    ap.add_argument("--min-gap", type=float, default=20, help="compare with a snapshot at least this many hours old")
    ap.add_argument("--no-save", action="store_true", help="don't write a snapshot (test runs)")
    a = ap.parse_args()

    now = datetime.now(timezone.utc)
    sorts = pull_charts(a.device, a.country)
    if not sorts and a.device == "all":
        sorts = pull_charts("computer", a.country)
    if not sorts:
        print("NO CHARTS RETURNED - the explore-api changed or is down. Stop and check it by hand.", file=sys.stderr)
        sys.exit(1)

    charts_of = {}
    for sid, s in sorts.items():
        for rank, g in enumerate(s["games"], 1):
            if g.get("isSponsored"):
                continue
            charts_of.setdefault(g["universeId"], []).append((sid, rank))

    games, failed = {}, []
    ids = list(charts_of)
    for i in range(0, len(ids), 50):
        part = ",".join(map(str, ids[i:i + 50]))
        try:
            games.update({d["id"]: d for d in get(f"https://games.roblox.com/v1/games?universeIds={part}")["data"]})
        except Exception as e:  # noqa: BLE001
            failed.append(f"games {part[:40]}...: {e}")
        time.sleep(0.4)
    votes = {}
    for sid, s in sorts.items():
        for g in s["games"]:
            votes[g["universeId"]] = (g.get("totalUpVotes", 0), g.get("totalDownVotes", 0), g.get("contentMaturity"))

    today = date.today()
    rows = []
    for u, d in games.items():
        up, dn, mat = votes.get(u, (0, 0, None))
        age = max(1, (today - day(d["created"])).days)
        ch = sorted(charts_of.get(u, []), key=lambda x: x[1])
        rows.append({
            "universe": u, "place": d.get("rootPlaceId"), "name": d["name"].strip().replace("|", "/"),
            "playing": d.get("playing") or 0, "visits": d.get("visits") or 0, "fav": d.get("favoritedCount", 0),
            "like": round(100 * up / max(1, up + dn), 1), "votes": up + dn,
            "created": d["created"][:10], "updated": d["updated"][:10], "age_days": age,
            "visits_per_day": round((d.get("visits") or 0) / age), "server": d.get("maxPlayers"),
            "genre": " / ".join(x for x in (d.get("genre_l1"), d.get("genre_l2")) if x),
            "maturity": mat,
            "charts": [f"{sid}#{r}" for sid, r in ch],
            "about": (d.get("description") or "").replace("\n", " ")[:220],
        })
    rows.sort(key=lambda r: r["playing"], reverse=True)
    by_u = {r["universe"]: r for r in rows}

    breakouts = [r for r in rows if (r["age_days"] <= a.young and r["playing"] >= a.min_playing)
                 or any(c.startswith("up-and-coming#") for c in r["charts"])]
    breakouts.sort(key=lambda r: (r["age_days"] > a.young, -r["playing"]))

    peaks_failed = []
    for r in breakouts[: a.rotrends]:
        try:
            p = rotrends_peak(r["universe"])
            if p.get("alltime_peak_ccu"):
                r["peak"] = int(p["alltime_peak_ccu"])
                r["now_vs_peak"] = round(r["playing"] / max(1, r["peak"]), 2)
            if p.get("est_avg_session_duration_naive"):
                r["session_min_est"] = round(p["est_avg_session_duration_naive"] / 60, 1)
        except Exception as e:  # noqa: BLE001
            peaks_failed.append(f"{r['name']}: {e}")
        time.sleep(1)

    # genre openness: share of each "Trending in" chart's players held by games under 90 days old
    openness = []
    for sid, s in sorts.items():
        if not sid.startswith("trending-in-"):
            continue
        rs = [by_u[g["universeId"]] for g in s["games"] if g["universeId"] in by_u]
        if not rs:
            continue
        tot = sum(r["playing"] for r in rs) or 1
        young = [r for r in rs if r["age_days"] <= 90]
        openness.append({
            "chart": s["name"], "games": len(rs), "young_games": len(young),
            "young_share_pct": round(100 * sum(r["playing"] for r in young) / tot, 1),
            "median_age_days": int(statistics.median(r["age_days"] for r in rs)),
            "top_young": sorted(young, key=lambda r: -r["playing"])[:3],
        })
    openness.sort(key=lambda o: -o["young_share_pct"])

    prev = latest_snapshot(a.history, a.min_gap, now)
    movers, new_on, dropped = [], [], []
    if prev:
        pt, pd, _ = prev
        pmap = {g["universe"]: g for g in pd["games"]}
        for r in rows:
            p = pmap.get(r["universe"])
            if p is None:
                if r["playing"] >= a.min_playing:
                    new_on.append(r)
            elif p["playing"] >= 50:
                r["playing_before"] = p["playing"]
                r["change_pct"] = round(100 * (r["playing"] - p["playing"]) / p["playing"], 1)
                movers.append(r)
        dropped = [p for u, p in pmap.items() if u not in by_u and p["playing"] >= 1000]
        movers.sort(key=lambda r: -r["change_pct"])

    pulled = now.strftime("%Y-%m-%d %H:%M UTC")
    stats = {"pulled_utc": pulled, "charts": {sid: s["name"] for sid, s in sorts.items()},
             "device": a.device, "country": a.country, "games": len(rows), "breakouts": len(breakouts),
             "failed": failed + peaks_failed,
             "compared_with": prev[0].strftime("%Y-%m-%d %H:%M UTC") if prev else None}

    L = [f"# Roblox trend scan, pulled {pulled}", "",
         f"{len(sorts)} charts, {len(rows)} games (device {a.device}, country {a.country}). "
         "Live players swing with time of day: US afternoon and weekends peak, UK morning is the trough.", ""]
    if stats["failed"]:
        L += [f"**WARNING: {len(stats['failed'])} lookup(s) failed. Re-run before quoting numbers.**", ""]
        L += [f"- {f}" for f in stats["failed"]] + [""]

    L += [f"## Breakouts: under {a.young} days old with {a.min_playing}+ playing, or on Up-and-Coming "
          f"({len(breakouts)})", "",
          "Read every description. Group them by FORMAT (the core verb/loop), not by theme or name.", "",
          "| playing | game | age d | visits/day | like % | peak (RoTrends) | now/peak | vs last run | charts | universe |",
          "|---:|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    for r in breakouts:
        ch = ", ".join(c.replace("trending-in-", "") for c in r["charts"][:3])
        delta = f"{r['change_pct']:+}%" if "change_pct" in r else ("new" if prev and r in new_on else "-")
        L.append(f"| {r['playing']:,} | {r['name']} | {r['age_days']} | {r['visits_per_day']:,} | {r['like']} | "
                 f"{fmt(r.get('peak', '-'))} | {r.get('now_vs_peak', '-')} | {delta} | {ch} | {r['universe']} |")
    L += ["", "### What each breakout says it is", ""]
    L += [f"- **{r['name']}** ({r['genre'] or 'no genre'}, {r['maturity'] or '?'}, {r['age_days']} d): "
          f"{r['about'] or '(no description)'}" for r in breakouts]

    L += ["", "## Genre openness (share of each Trending-in chart's players held by games under 90 days old)", "",
          "| genre chart | games | young | young share | median age d | biggest young games |",
          "|---|---:|---:|---:|---:|---|"]
    for o in openness:
        ty = "; ".join(f"{r['name']} {r['playing']:,}" for r in o["top_young"]) or "-"
        L.append(f"| {o['chart']} | {o['games']} | {o['young_games']} | {o['young_share_pct']}% | "
                 f"{o['median_age_days']} | {ty} |")

    if prev:
        L += ["", f"## Movers since {stats['compared_with']} (moves under 30% are time-of-day noise)", "",
              "| change | game | then | now | age d |", "|---:|---|---:|---:|---:|"]
        for r in [m for m in movers if abs(m["change_pct"]) >= 30][:25]:
            L.append(f"| {r['change_pct']:+}% | {r['name']} | {r['playing_before']:,} | {r['playing']:,} | "
                     f"{r['age_days']} |")
        L += ["", f"New to the charts with {a.min_playing}+ playing: " +
              (", ".join(f"{r['name']} ({r['playing']:,}, {r['age_days']} d)" for r in new_on[:25]) or "none"),
              "", "Dropped off the charts (had 1,000+): " +
              (", ".join(f"{p['name']} (was {p['playing']:,})" for p in dropped[:25]) or "none")]
    else:
        L += ["", "## Movers", "", "No earlier snapshot to compare with yet. The next run will have one."]

    L += ["", "## Top Playing Now (context: the giants a new game is NOT competing with directly)", ""]
    tp = sorts.get("top-playing-now", {}).get("games", [])[:15]
    L += [f"- {by_u[g['universeId']]['name']} {by_u[g['universeId']]['playing']:,} "
          f"({by_u[g['universeId']]['age_days']} d)" for g in tp if g["universeId"] in by_u]

    text = "\n".join(L)
    print(text)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with open(a.out + ".md", "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    payload = {"stats": stats, "games": rows, "breakouts": [r["universe"] for r in breakouts],
               "openness": [{k: v for k, v in o.items() if k != "top_young"} for o in openness]}
    with open(a.out + ".json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=1, ensure_ascii=False)
    if not a.no_save:
        os.makedirs(a.history, exist_ok=True)
        snap = {"pulled_iso": now.isoformat(), "pulled_utc": pulled,
                "games": [{k: r[k] for k in ("universe", "name", "playing", "visits", "age_days", "charts")}
                          for r in rows]}
        with open(os.path.join(a.history, now.strftime("%Y-%m-%d_%H%M") + ".json"), "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
