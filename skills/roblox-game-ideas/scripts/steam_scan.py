"""Steam breakout scan + Roblox port check: which indie hits on Steam right now have (or lack) a Roblox version.

Why (2026-12-01): Steam/social hits get copied onto Roblox within days. Straight copies die (Dressmaker: 16 Roblox
ports in 2 weeks, best 445; snowball games 2% of 58 reach 100 despite a 4.4M-view SNOWBALLZ reel), while loops
ADAPTED to a Roblox format work (Half Sword -> Half Punch 29.5k, Bodycam -> RO-CAM 7.6k). So the useful question
is not "what is viral" but "which fresh Steam loop is unported, or only badly ported, right now".

What it does:
- pulls Steam's popular-new and top-sellers lists, the most-played chart (with last week's rank) and SteamSpy's
  top 100 over two weeks;
- keeps INDIE BREAKOUTS: released in the last --days (default 120), price <= --max-price (default $25), not an
  MMO; plus any most-played game that jumped --jump (default 8) places since last week;
- for each one, searches Roblox (omni-search on the Steam name, plus --extra-terms you add) and reads every result's
  name and description; a Roblox game counts as a PORT when its name shares a distinctive word with the Steam name,
  or its description names the Steam game;
- labels each: UNPORTED, COPIES (ports exist, none at 1,000), or PORTED-HIT (a port holds 1,000+);
- saves a snapshot so the next run lists Steam games that are NEW since then.

The port match is a name heuristic: read the ports listed before trusting a label, and deep-scan the loop
(market_scan + lifecycle) before pitching anything. Steam data is unauthenticated public store JSON.

    PYTHONUTF8=1 python steam_scan.py --out <run>/steam
"""
import argparse
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HISTORY = os.path.join(os.path.dirname(HERE), "data", "steam_snapshots")
UA = {"User-Agent": "Mozilla/5.0 (generic research client)"}
STOP = {"the", "and", "for", "with", "game", "games", "simulator", "edition", "online", "remastered", "of", "a",
        "an", "to", "in", "on", "my", "your", "you", "sim", "tycoon", "new", "early", "access", "demo", "vr",
        "aren", "isn", "don", "can", "will", "this", "that", "from", "into", "real", "world", "story", "life"}


def get(url, tries=5):
    req = urllib.request.Request(url, headers=UA)
    for n in range(tries):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or n == tries - 1:
                raise
            time.sleep(4 * 2 ** n)
        except urllib.error.URLError:
            if n == tries - 1:
                raise
            time.sleep(3)


def steam_lists():
    apps = {}
    for flt in ("popularnew", "topsellers"):
        d = get(f"https://store.steampowered.com/search/results/?filter={flt}&json=1&count=100&cc=us&l=english")
        for i in d.get("items", []):
            m = re.search(r"/apps/(\d+)/", i.get("logo", ""))
            if m:
                apps.setdefault(int(m.group(1)), set()).add(flt)
    ranks = get("https://api.steampowered.com/ISteamChartsService/GetMostPlayedGames/v1/")["response"]["ranks"]
    mp = {r["appid"]: r for r in ranks}
    for a in mp:
        apps.setdefault(a, set()).add("mostplayed")
    try:
        spy = get("https://steamspy.com/api.php?request=top100in2weeks")
    except Exception:  # noqa: BLE001 - SteamSpy is a bonus source; the scan works without it
        spy = {}
    for k in spy:
        apps.setdefault(int(k), set()).add("steamspy")
    return apps, mp, spy


def details(appid):
    d = get(f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=us&l=english").get(str(appid), {})
    if not d.get("success"):
        return None
    x = d["data"]
    rd = x.get("release_date", {}).get("date", "")
    rel = None
    for f in ("%b %d, %Y", "%d %b, %Y", "%b %Y"):
        try:
            rel = datetime.strptime(rd, f).replace(tzinfo=timezone.utc)
            break
        except ValueError:
            pass
    po = x.get("price_overview") or {}
    return {"appid": appid, "name": x.get("name", ""), "type": x.get("type"), "release": rd,
            "released": rel.isoformat() if rel else None, "price": po.get("final", 0) / 100,
            "free": x.get("is_free", False), "recs": x.get("recommendations", {}).get("total", 0),
            "publisher": ", ".join(x.get("publishers", [])), "genres": [g["description"] for g in x.get("genres", [])],
            "desc": x.get("short_description", "")}


def roblox_search(query):
    url = ("https://apis.roblox.com/search-api/omni-search?searchQuery="
           f"{urllib.parse.quote(query)}&sessionId={uuid.uuid4()}&pageType=all")
    out = set()
    for group in get(url).get("searchResults", []):
        for c in group.get("contents", []):
            if c.get("contentType") == "Game" and c.get("universeId"):
                out.add(c["universeId"])
    return out


def roblox_games(ids):
    ids, out = list(ids), {}
    for i in range(0, len(ids), 50):
        s = ",".join(map(str, ids[i:i + 50]))
        for d in get(f"https://games.roblox.com/v1/games?universeIds={s}")["data"]:
            out[d["id"]] = d
        time.sleep(0.5)
    return out


def words(name):
    return {w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) >= 4 and w not in STOP}


def port_check(game, extra_terms, now):
    ids = set()
    for q in [game["name"]] + extra_terms:
        try:
            ids |= roblox_search(q)
        except Exception as e:  # noqa: BLE001 - one failed search shouldn't kill the run
            print(f"WARNING: Roblox search failed for {q!r}: {e}", file=sys.stderr)
        time.sleep(1)
    key = words(game["name"])
    full = re.sub(r"[^a-z0-9 ]", "", game["name"].lower()).strip()
    released = datetime.fromisoformat(game["released"]) if game.get("released") else None
    ports = []
    for g in roblox_games(ids).values() if ids else []:
        text = re.sub(r"[^a-z0-9 ]", "", (g.get("name", "") + " " + (g.get("description") or "")).lower())
        created = datetime.fromisoformat(g["created"].replace("Z", "+00:00"))
        shared = key & words(g.get("name", ""))
        hit_desc = len(full) >= 5 and full in text
        # One shared word is enough only for a one-word title, and only for Roblox games made after the Steam
        # release (Dead Rails is not a Red Dead Redemption port). Longer titles need two shared words.
        if len(key) >= 2:
            hit_name = len(shared) >= 2
        else:
            hit_name = bool(shared) and (released is None or (created - released).days >= -7)
        if hit_name or hit_desc:
            ports.append({"universe": g["id"], "name": g["name"], "playing": g.get("playing", 0),
                          "visits": g.get("visits", 0), "age_days": (now - created).days,
                          "why": "names it" if hit_desc else "shares: " + ", ".join(sorted(key & words(g["name"])))})
    ports.sort(key=lambda p: -p["playing"])
    best = ports[0]["playing"] if ports else 0
    label = "UNPORTED" if not ports else ("PORTED-HIT" if best >= 1000 else "COPIES")
    return label, ports


def latest_snapshot(history):
    files = sorted(glob.glob(os.path.join(history, "*.json")))
    if not files:
        return None, None
    try:
        return os.path.basename(files[-1])[:-5], json.load(open(files[-1], encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="write <out>.md and <out>.json")
    ap.add_argument("--days", type=int, default=120, help="released within this many days")
    ap.add_argument("--max-price", type=float, default=25.0, help="USD; above this counts as AAA")
    ap.add_argument("--jump", type=int, default=8, help="most-played risers: places climbed since last week")
    ap.add_argument("--add", action="append", default=[],
                    help="a Steam game to include by name whatever the filters, e.g. one seen on social media "
                         "(repeatable; resolved with Steam's store search)")
    ap.add_argument("--extra", action="append", default=[],
                    help="APP_NAME=term1|term2 extra Roblox search terms for one game (repeatable)")
    ap.add_argument("--history", default=DEFAULT_HISTORY)
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--no-ports", action="store_true", help="skip the Roblox port check (Steam list only)")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    extra = {}
    for e in a.extra:
        k, _, v = e.partition("=")
        extra[k.strip().lower()] = [t for t in v.split("|") if t.strip()]

    apps, mp, spy = steam_lists()
    print(f"Steam: {len(apps)} apps across popular-new, top sellers, most played, SteamSpy", file=sys.stderr)
    added = set()
    for name in a.add:
        try:
            items = get("https://store.steampowered.com/api/storesearch/?term="
                        f"{urllib.parse.quote(name)}&cc=us&l=english").get("items", [])
        except Exception as e:  # noqa: BLE001
            print(f"WARNING: Steam search failed for {name!r}: {e}", file=sys.stderr)
            continue
        exact = [i for i in items if i["name"].lower() == name.lower()] or items[:1]
        if exact:
            apps.setdefault(exact[0]["id"], set()).add("added")
            added.add(exact[0]["id"])
        else:
            print(f"WARNING: {name!r} not found on Steam", file=sys.stderr)
    keep = []
    for appid, srcs in apps.items():
        r = mp.get(appid)
        riser = bool(r and r.get("last_week_rank") and r["last_week_rank"] - r["rank"] >= a.jump)
        try:
            d = details(appid)
        except Exception as e:  # noqa: BLE001
            print(f"WARNING: no details for {appid}: {e}", file=sys.stderr)
            continue
        time.sleep(0.4)
        if not d or d["type"] != "game":
            continue
        age = (now - datetime.fromisoformat(d["released"])).days if d["released"] else None
        recent = age is not None and age <= a.days
        cheap = d["price"] <= a.max_price
        mmo = "Massively Multiplayer" in d["genres"]
        riser = riser and age is not None and age <= 365  # an old AAA game climbing the chart is not a fresh loop
        if (recent and cheap and not mmo) or riser or appid in added:
            d["sources"] = sorted(srcs)
            d["age_days"] = (now - datetime.fromisoformat(d["released"])).days if d["released"] else None
            d["mostplayed"] = {"rank": r["rank"], "last_week": r.get("last_week_rank"), "peak": r.get("peak_in_game")} if r else None
            s = spy.get(str(appid))
            d["steamspy_ccu"] = int(s["ccu"]) if s else None
            d["riser"] = riser
            keep.append(d)
    keep.sort(key=lambda d: (-(d["steamspy_ccu"] or 0), -d["recs"]))

    if not a.no_ports:
        for d in keep:
            d["port"], d["ports"] = port_check(d, extra.get(d["name"].lower(), []), now)
            print(f"  {d['name']}: {d['port']} ({len(d['ports'])})", file=sys.stderr)

    prev_name, prev = latest_snapshot(a.history)
    prev_ids = {g["appid"] for g in prev.get("games", [])} if prev else set()
    for d in keep:
        d["new_since_last"] = bool(prev) and d["appid"] not in prev_ids

    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    out = {"pulled": stamp, "games": keep}
    json.dump(out, open(a.out + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not a.no_save:
        os.makedirs(a.history, exist_ok=True)
        json.dump(out, open(os.path.join(a.history, now.strftime("%Y-%m-%d_%H%M") + ".json"), "w",
                            encoding="utf-8"), ensure_ascii=False)

    L = [f"# Steam breakouts + Roblox port check, pulled {stamp}", "",
         f"Indie breakouts: released in the last {a.days} days, <= ${a.max_price:.0f}, not MMO; plus most-played "
         f"risers (+{a.jump} places). {len(keep)} games.",
         "Labels: UNPORTED = no Roblox game found by name; COPIES = ports exist, none at 1,000; "
         "PORTED-HIT = a port holds 1,000+. A name heuristic: read the ports before trusting it.",
         "Straight copies of Steam hits die on Roblox; adapted loops work (house_rules.md). An UNPORTED loop is "
         "a lead to deep-scan, not an idea.", ""]
    if prev:
        new = [d["name"] for d in keep if d["new_since_last"]]
        L += [f"**New since {prev_name}:** " + (", ".join(new) if new else "none"), ""]
    else:
        L += ["No earlier Steam snapshot; the next run will list what's new.", ""]
    L += ["| Steam game | released | age d | price | reviews | SteamSpy ccu | most played | Roblox | best port |",
          "|---|---|---:|---:|---:|---:|---|---|---|"]
    for d in keep:
        mpr = d["mostplayed"]
        mps = f"#{mpr['rank']} (lw {mpr['last_week']})" if mpr else ""
        bp = d.get("ports") or []
        best = f"{bp[0]['name'][:40]} {bp[0]['playing']:,}" if bp else ""
        L.append(f"| {d['name']} | {d['release']} | {d['age_days'] if d['age_days'] is not None else ''} | "
                 f"{'Free' if d['free'] else '$%.2f' % d['price']} | {d['recs']:,} | {d['steamspy_ccu'] or ''} | "
                 f"{mps} | {d.get('port', '-')} | {best} |")
    L += ["", "## What each one is, and its Roblox ports", ""]
    for d in keep:
        L.append(f"- **{d['name']}** ({', '.join(d['genres'][:3])}; {d['publisher']}): {d['desc'][:260]}")
        for p in (d.get("ports") or [])[:6]:
            L.append(f"  - Roblox: {p['name']} — {p['playing']:,} playing, {p['age_days']} d, "
                     f"{p['visits']:,} visits ({p['why']}; universe {p['universe']})")
        if len(d.get("ports") or []) > 6:
            L.append(f"  - ... {len(d['ports']) - 6} more in the JSON")
    L += ["", "## Next (by hand)", "",
          "1. Social check (optional; with the vidIQ MCP if you have it, 5 credits a call, or by hand on YouTube/TikTok): "
          "YouTube trending 'new indie game' (recentVph, last 3 weeks), outliers 'viral Steam indie game with "
          "friends' (this month), Shorts trending 'roblox new game', TikTok/Reels outliers for indie gameplay "
          "clips. Note games with 10x+ breakout scores.",
          "2. For every UNPORTED or COPIES game worth it, and every social breakout: market_scan its LOOP (not its "
          "name) on Roblox with 6+ queries, then lifecycle with a tight --about.",
          "3. Pitch only a loop moved into a Roblox format that is working today, never a straight copy."]
    open(a.out + ".md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"wrote {a.out}.md / .json ({len(keep)} games)", file=sys.stderr)


if __name__ == "__main__":
    main()
