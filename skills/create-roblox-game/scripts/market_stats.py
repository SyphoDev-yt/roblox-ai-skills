"""Live market numbers for a Roblox genre: who is playing what, right now.

    python market_stats.py --query "creature catch" --query "monster tamer" \
        --match "creature|monster|tame|catch|capture" --top 25 --out research/market_live.md
    python market_stats.py --place <placeId> --place <placeId>

Searches Roblox's own omni-search for each --query, adds any --place ids given
directly, keeps games whose NAME matches --match (case-insensitive regex; omit to
keep everything), then pulls visits, favourites, like ratio, created/updated
dates and server size from games.roblox.com, sorted by live players.

Why this exists (2026-10-07): section 1 of every create-roblox-game run needs a
market read with REAL numbers, and the incremental-game run (2026-09-16) wrote a
one-off stats.py with twelve hardcoded place ids into its own project folder,
where it would have died with the project. This is that tool, parameterised.
Omni-search mixes in unrelated popular games (a "creature catch battle" query
returns The Strongest Battlegrounds), which is what --match is for.

Set PYTHONUTF8=1 on Windows: game names carry emoji.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
import uuid
from datetime import date


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=25))


def search(query):
    url = ("https://apis.roblox.com/search-api/omni-search?searchQuery="
           f"{urllib.parse.quote(query)}&sessionId={uuid.uuid4()}&pageType=all")
    out = {}
    for group in get(url).get("searchResults", []):
        for c in group.get("contents", []):
            if c.get("contentType") == "Game" and c.get("universeId"):
                out[c["universeId"]] = c.get("rootPlaceId")
    return out


def universe_of(place_id):
    return get(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe")["universeId"]


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--query", action="append", default=[], help="omni-search term (repeatable)")
    ap.add_argument("--place", action="append", default=[], type=int, help="root place id (repeatable)")
    ap.add_argument("--match", default="", help="keep only names matching this regex")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--out", help="also write the table as markdown to this file")
    a = ap.parse_args()
    if not a.query and not a.place:
        ap.error("give at least one --query or --place")

    universes = {}
    for q in a.query:
        try:
            universes.update(search(q))
        except Exception as e:  # noqa: BLE001 - report and carry on with the rest
            print(f"search failed for {q!r}: {e}", file=sys.stderr)
    for p in a.place:
        try:
            universes[universe_of(p)] = p
        except Exception as e:  # noqa: BLE001
            print(f"place {p} failed: {e}", file=sys.stderr)

    ids = list(universes)
    games, votes = {}, {}
    for part in chunks(ids, 50):
        s = ",".join(map(str, part))
        games.update({d["id"]: d for d in get(f"https://games.roblox.com/v1/games?universeIds={s}")["data"]})
        votes.update({d["id"]: d for d in get(f"https://games.roblox.com/v1/games/votes?universeIds={s}")["data"]})

    pat = re.compile(a.match, re.I) if a.match else None
    rows = []
    for u, d in games.items():
        if pat and not pat.search(d["name"]):
            continue
        v = votes.get(u, {})
        up, dn = v.get("upVotes", 0), v.get("downVotes", 0)
        rows.append({
            "playing": d.get("playing", 0), "name": d["name"].strip(), "place": universes.get(u) or d.get("rootPlaceId"),
            "visits": d.get("visits", 0), "fav": d.get("favoritedCount", 0),
            "like": round(100 * up / max(1, up + dn), 1), "created": d["created"][:10],
            "updated": d["updated"][:10], "max": d.get("maxPlayers"),
        })
    rows.sort(key=lambda r: r["playing"], reverse=True)
    rows = rows[: a.top]

    head = "| playing | game | visits | favourites | like % | created | updated | server | place id |"
    lines = [f"Pulled live {date.today().isoformat()} from games.roblox.com "
             f"(queries: {', '.join(a.query) or '-'}; filter: {a.match or 'none'})", "",
             head, "|---:|---|---:|---:|---:|---|---|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['playing']:,} | {r['name']} | {r['visits']:,} | {r['fav']:,} | {r['like']} | "
                     f"{r['created']} | {r['updated']} | {r['max']} | {r['place']} |")
    text = "\n".join(lines)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    if not rows:
        print("NO GAMES MATCHED - widen --query or --match", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
