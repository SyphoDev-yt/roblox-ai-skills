"""Live Roblox market scan for a game idea: comparables, copy base rate, saturation.

    python market_scan.py --query "illegal chess" --query "chess" --query "illegal" \
        --match "chess|illegal" --leader 10155360168 --out research/market_scan

    python market_scan.py --place 4840439208 --query "tower defense" --match "tower|td"

What it does:
- searches Roblox's own omni-search for every --query (--pages pages each);
- adds any --place (root place id) or --universe ids you name;
- keeps games whose NAME matches --match (a case-insensitive regex), because
  omni-search mixes in unrelated popular games;
- pulls live players, visits, favourites, votes, created/updated dates from
  games.roblox.com.

On top of the table it computes the numbers a feasibility call needs:
- concentration: the leader's share of all live players in the matched set;
- spread: median live players, and how many games hold 100+ and 1,000+;
- the cohort base rate: of the games created since --leader's launch (or in
  the last --cohort-days), how many reached 1,000 live players or 1M visits.
  This is the "did the copies work" number. It counts survivors only, because
  search cannot see games that died with no players.

Writes <out>.md (for people) and <out>.json (for game-feasibility's score.py)
when --out is given. Stdlib only. Set PYTHONUTF8=1 on Windows: names carry emoji.

Why a second script next to create-roblox-game/scripts/market_stats.py
(2026-10-31): that one prints a table for section 1 of a build. This one adds
the cohort and concentration maths that the 2026-10-31 Illegal Chess read had to
do by hand, and its JSON feeds game-feasibility.
"""
import argparse
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timezone


def get(url, tries=5):
    # Roblox rate-limits hard (HTTP 429); the first test run lost most of a scan to it, so back off and retry
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for n in range(tries):
        try:
            return json.load(urllib.request.urlopen(req, timeout=25))
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == tries - 1:
                raise
            time.sleep(4 * 2 ** n)


def search(query, pages):
    session = uuid.uuid4()
    out, token = {}, ""
    for _ in range(pages):
        url = ("https://apis.roblox.com/search-api/omni-search?searchQuery="
               f"{urllib.parse.quote(query)}&sessionId={session}&pageType=all")
        if token:
            url += f"&pageToken={urllib.parse.quote(token)}"
        d = get(url)
        for group in d.get("searchResults", []):
            for c in group.get("contents", []):
                if c.get("contentType") == "Game" and c.get("universeId"):
                    out[c["universeId"]] = c.get("rootPlaceId")
        token = d.get("nextPageToken") or ""
        if not token:
            break
    return out


def universe_of(place_id):
    return get(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe")["universeId"]


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def day(s):
    return datetime.fromisoformat(s[:10]).date()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--query", action="append", default=[], help="omni-search term (repeatable)")
    ap.add_argument("--place", action="append", default=[], type=int, help="root place id (repeatable)")
    ap.add_argument("--universe", action="append", default=[], type=int, help="universe id (repeatable)")
    ap.add_argument("--match", default="", help="keep only names matching this regex")
    ap.add_argument("--exclude", action="append", default=[], type=int,
                    help="universe id to drop after reading its description (a name match that isn't really "
                    "in this group); repeatable, and the numbers are recomputed without it")
    ap.add_argument("--leader", type=int, help="universe id of the hit this idea riffs on: the cohort is "
                    "every matched game created after it")
    ap.add_argument("--cohort-days", type=int, default=120, help="cohort window when there is no --leader")
    ap.add_argument("--pages", type=int, default=2, help="search pages per query")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--out", help="write <out>.md and <out>.json")
    a = ap.parse_args()
    if not (a.query or a.place or a.universe):
        ap.error("give at least one --query, --place or --universe")

    universes = {u: None for u in a.universe}
    if a.leader:
        universes.setdefault(a.leader, None)
    failed = []
    for q in a.query:
        try:
            universes.update(search(q, a.pages))
        except Exception as e:  # noqa: BLE001 - report and carry on with the rest
            failed.append(f"search {q!r}: {e}")
        time.sleep(1)
    for p in a.place:
        try:
            universes[universe_of(p)] = p
        except Exception as e:  # noqa: BLE001
            failed.append(f"place {p}: {e}")
    for f in failed:
        print(f"FAILED {f}", file=sys.stderr)
    for u in a.exclude:
        universes.pop(u, None)

    games, votes = {}, {}
    for part in chunks(list(universes), 50):
        s = ",".join(map(str, part))
        games.update({d["id"]: d for d in get(f"https://games.roblox.com/v1/games?universeIds={s}")["data"]})
        votes.update({d["id"]: d for d in get(f"https://games.roblox.com/v1/games/votes?universeIds={s}")["data"]})

    today = date.today()
    pat = re.compile(a.match, re.I) if a.match else None
    rows = []
    for u, d in games.items():
        if pat and not pat.search(d["name"]) and u != a.leader:
            continue
        v = votes.get(u, {})
        up, dn = v.get("upVotes", 0), v.get("downVotes", 0)
        age = max(1, (today - day(d["created"])).days)
        rows.append({
            "universe": u, "place": universes.get(u) or d.get("rootPlaceId"), "name": d["name"].strip(),
            "playing": d.get("playing", 0), "visits": d.get("visits", 0), "fav": d.get("favoritedCount", 0),
            "like": round(100 * up / max(1, up + dn), 1), "votes": up + dn,
            "created": d["created"][:10], "updated": d["updated"][:10], "age_days": age,
            "visits_per_day": round(d.get("visits", 0) / age), "server": d.get("maxPlayers"),
            "genre": " / ".join(x for x in (d.get("genre_l1"), d.get("genre_l2")) if x),
            "about": (d.get("description") or "").replace("\n", " ")[:220],
        })
    rows.sort(key=lambda r: r["playing"], reverse=True)
    if not rows:
        print("NO GAMES MATCHED - widen --query or --match", file=sys.stderr)
        sys.exit(1)

    total = sum(r["playing"] for r in rows) or 1
    leader = next((r for r in rows if r["universe"] == a.leader), None)
    if leader:
        start = day(leader["created"])
        cohort = [r for r in rows if r["universe"] != a.leader and day(r["created"]) > start]
        cohort_label = f"created after the leader ({leader['name']}, {leader['created']})"
    else:
        cohort = [r for r in rows if r["age_days"] <= a.cohort_days]
        cohort_label = f"created in the last {a.cohort_days} days"
    stats = {
        "pulled_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "queries": a.query, "match": a.match or None, "excluded": a.exclude, "failed": failed,
        "matched": len(rows),
        "total_playing": sum(r["playing"] for r in rows),
        "top_share_pct": round(100 * rows[0]["playing"] / total, 1), "top_name": rows[0]["name"],
        "median_playing": statistics.median(r["playing"] for r in rows),
        "n_100plus": sum(r["playing"] >= 100 for r in rows),
        "n_1000plus": sum(r["playing"] >= 1000 for r in rows),
        "cohort_label": cohort_label, "cohort_n": len(cohort),
        "cohort_1000plus": sum(r["playing"] >= 1000 for r in cohort),
        "cohort_100plus": sum(r["playing"] >= 100 for r in cohort),
        "cohort_1m_visits": sum(r["visits"] >= 1_000_000 for r in cohort),
        "cohort_best": max(cohort, key=lambda r: r["playing"])["name"] if cohort else None,
        "cohort_best_playing": max((r["playing"] for r in cohort), default=0),
        "leader": leader["name"] if leader else None,
        "leader_playing": leader["playing"] if leader else None,
    }

    lines = [
        f"# Market scan, pulled {stats['pulled_utc']}",
        "",
        f"Queries: {', '.join(a.query) or '-'}. Name filter: `{a.match or 'none'}`. "
        "Live players are a snapshot and swing with time of day (US afternoon and weekends peak).",
        "",
    ]
    if failed:
        lines += [f"**WARNING: {len(failed)} lookup(s) failed, so this scan is incomplete. Re-run it before "
                  "quoting these numbers.**", ""] + [f"- {f}" for f in failed] + [""]
    if a.exclude:
        lines += [f"Excluded by hand after reading descriptions: {', '.join(map(str, a.exclude))}.", ""]
    lines += [
        "## Numbers",
        f"- {stats['matched']} matched games, {stats['total_playing']:,} playing between them.",
        f"- Biggest: **{stats['top_name']}** holds **{stats['top_share_pct']}%** of those players.",
        f"- Median game: **{stats['median_playing']:,}** playing. {stats['n_1000plus']} games hold 1,000+, "
        f"{stats['n_100plus']} hold 100+.",
        f"- Cohort ({cohort_label}): **{stats['cohort_n']}** games. "
        f"**{stats['cohort_1000plus']}** hold 1,000+ playing, {stats['cohort_100plus']} hold 100+, "
        f"{stats['cohort_1m_visits']} passed 1M visits. Best: {stats['cohort_best'] or '-'} "
        f"({stats['cohort_best_playing']:,} playing). Survivors only: search can't see dead games.",
        "",
        "## Games",
        "| playing | game | visits | visits/day | like % | votes | created | updated | server | universe |",
        "|---:|---|---:|---:|---:|---:|---|---|---:|---:|",
    ]
    for r in rows[: a.top]:
        mark = " (leader)" if leader and r is leader else ""
        lines.append(f"| {r['playing']:,} | {r['name']}{mark} | {r['visits']:,} | {r['visits_per_day']:,} | "
                     f"{r['like']} | {r['votes']:,} | {r['created']} | {r['updated']} | {r['server']} | "
                     f"{r['universe']} |")
    lines += ["", "## What each one says it is", ""]
    lines += [f"- **{r['name']}** ({r['genre'] or 'no genre'}): {r['about'] or '(no description)'}"
              for r in rows[: min(a.top, 15)]]
    text = "\n".join(lines)
    print(text)
    if a.out:
        with open(a.out + ".md", "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        with open(a.out + ".json", "w", encoding="utf-8", newline="\n") as f:
            json.dump({"stats": stats, "games": rows}, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
