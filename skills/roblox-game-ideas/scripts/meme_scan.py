"""Meme scan: memes that are blowing up in the last 1-3 days, and whether Roblox already has games of them.

    python meme_scan.py --out <run>/memes [--max-age 3] [--add "<meme seen elsewhere>" ...] [--geo US --geo GB]

The brief: memes popular RIGHT NOW, 1-3 days of relevance at most, because a meme that
has been around for a week already has a pile of Roblox games. So the scan is built around freshness:

- Sources (all read live, no keys): Know Your Meme's "popular right now" entries, its newest entries and its
  newest editorials ("What's up with the ___ memes?" explainers are usually written within days of a meme
  peaking), plus Google's daily trending searches (US + GB by default), which catch spikes before KYM writes
  them up but are mostly news, so they are listed separately for a human to judge. Reddit refuses automated
  reads (403), so it isn't used. TikTok/Shorts come in through --add (from the social step in SKILL.md).
  The Reddit pulse below reads an archive, not reddit.com, and only if a reddit-fetch style skill is installed.
- Age = now minus the EARLIEST of: the page's own publish date, and the first time this scan ever saw the meme
  (data/meme_history.json). A meme is FRESH at <= --max-age days, WARM up to 7, STALE after that. KYM writes
  an entry after a meme is already going, so a KYM date is a floor on the age, never the real start.
- For each meme it searches Roblox by the meme's own words and reads every result's name and description:
  UNTAKEN (no game uses it), TAKEN-NEW (games of it made in the last 7 days: the race has started), TAKEN
  (older games already own it). A game made BEFORE the meme existed that shares its words is ignored.

It writes <out>.md and <out>.json and updates the history file. The matching is a word heuristic: read the
listed games before calling a meme taken or untaken.
"""
import argparse
import subprocess
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HISTORY = os.path.join(os.path.dirname(HERE), "data", "meme_history.json")
BROWSER = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/131.0 Safari/537.36"}
KYM = "https://knowyourmeme.com"
STOP = {"the", "and", "for", "with", "meme", "memes", "trend", "viral", "explained", "what", "whats", "about",
        "this", "that", "from", "your", "you", "are", "all", "why", "here", "heres", "people", "online", "video",
        "tiktok", "twitter", "game", "games", "roblox", "they", "their", "have", "been", "into", "just", "over"}
FAILS = []


def fetch(url, tries=4, as_json=False):
    req = urllib.request.Request(url, headers=BROWSER)
    for n in range(tries):
        try:
            body = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            return json.loads(body) if as_json else body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or n == tries - 1:
                raise
            time.sleep(4 * 2 ** n)
        except urllib.error.URLError:
            if n == tries - 1:
                raise
            time.sleep(3)


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 3 and w not in STOP}


def kym_page(url):
    """Title, publish/modify dates and views from a KYM entry or editorial."""
    h = fetch(url)
    pub = re.search(r'"datePublished":"([^"]+)"', h)
    mod = re.search(r'"dateModified":"([^"]+)"', h)
    title = re.search(r'"headline":"((?:[^"\\]|\\.)+)"', h) or re.search(r"<title>\s*([^<|]+)", h)
    views = re.search(r"([\d,]+)\s*Views", h)
    desc = re.search(r'<meta content="([^"]{20,400})" name="description"', h) or \
        re.search(r'name="description" content="([^"]{20,400})"', h)
    return {
        "title": unescape(title.group(1).strip()) if title else url.rsplit("/", 1)[-1],
        "published": pub.group(1) if pub else None,
        "modified": mod.group(1) if mod else None,
        "views": int(views.group(1).replace(",", "")) if views else None,
        "about": html.unescape(desc.group(1)) if desc else "",
    }


def unescape(s):
    try:
        s = json.loads('"' + s + '"')
    except ValueError:
        pass
    return html.unescape(s)


# An editorial is about a meme only when it says so; KYM also runs listicles and viral-story pieces.
MEME_EDITORIAL = re.compile(r"(?i)meme|trend|whats-up-with|heres-what|why-is-everyone|why-are|explained|slang")
NOT_A_MEME = re.compile(r"(?i)^\d+-|meme-of-the-month|weekly-meme|best-memes|memes-of-the-week")


def meme_name(title):
    """'What's Up With The 'Jason Holding Two Apples' Memes? ...' -> Jason Holding Two Apples."""
    q = re.search(r"(?:^|\s)['‘“\"]([^'’”\"]{3,60})['’”\"](?=[\s?.,!:]|$)", title)
    name = q.group(1) if q else title
    return re.split(r"\s*[/|(:]\s*", name)[0].strip()


def kym_candidates(limit_newest):
    found = {}
    home = fetch(KYM + "/")
    i = home.find("Popular right now")
    popular = re.findall(r'href="(/memes/[a-z0-9-]+)"', home[i:i + 20000]) if i >= 0 else []
    for p in dict.fromkeys(popular):
        found.setdefault(KYM + p, set()).add("KYM popular now")
    newest = fetch(KYM + "/memes?sort=newest")
    for p in list(dict.fromkeys(re.findall(r'href="(/memes/[a-z0-9-]+)"', newest)))[:limit_newest]:
        found.setdefault(KYM + p, set()).add("KYM newest entry")
    eds = fetch(KYM + "/editorials")
    for u in dict.fromkeys(re.findall(r'href="(https://knowyourmeme.com/editorials/[a-z0-9-]{25,})"', eds + home)):
        slug = u.rsplit("/", 1)[-1]
        if MEME_EDITORIAL.search(slug) and not NOT_A_MEME.search(slug):
            found.setdefault(u, set()).add("KYM editorial")
    return found


def google_trends(geos):
    out = []
    for g in geos:
        try:
            root = ET.fromstring(fetch(f"https://trends.google.com/trending/rss?geo={g}"))
        except Exception as e:  # noqa: BLE001 - a bonus source
            FAILS.append(f"Google Trends {g}: {e}")
            continue
        ns = {"ht": "https://trends.google.com/trending/rss"}
        for it in root.iter("item"):
            news = [n.findtext("ht:news_item_title", "", ns) for n in it.findall("ht:news_item", ns)]
            out.append({"term": it.findtext("title", ""), "geo": g,
                        "traffic": it.findtext("ht:approx_traffic", "", ns),
                        "published": parsedate_to_datetime(it.findtext("pubDate")).isoformat(),
                        "news": [html.unescape(n) for n in news[:2]]})
    return out


# Optional: a separate reddit-fetch skill (Arctic Shift archive) if you have one. Override with REDDIT_FETCH_SCRIPT.
REDDIT_SCRIPT = os.environ.get("REDDIT_FETCH_SCRIPT") or os.path.join(
    os.path.expanduser("~"), ".claude", "skills", "reddit-fetch", "scripts", "reddit.py")
REDDIT_MISSING = []
REDDIT_SUBS = ["memes", "dankmemes", "OutOfTheLoop"]


def reddit_pulse(subs, days, limit):
    """Most-discussed recent posts per sub, read through the reddit-fetch skill (Arctic Shift archive)."""
    out = []
    if not os.path.exists(REDDIT_SCRIPT):
        REDDIT_MISSING.append(1)  # optional source: noted in the report, not a failed lookup
        return out
    for sub in subs:
        try:
            r = subprocess.run([sys.executable, REDDIT_SCRIPT, "posts", sub, "--sort", "comments",
                                "--days", str(days), "--limit", str(limit), "--json"],
                               capture_output=True, text=True, encoding="utf-8", timeout=240)
            posts = json.loads(r.stdout or "[]") if r.returncode == 0 else None
            if posts is None:
                raise RuntimeError((r.stderr or "no output").strip()[-200:])
        except Exception as e:  # noqa: BLE001 - a bonus source
            FAILS.append(f"Reddit r/{sub}: {e}")
            continue
        for x in posts:
            if (x.get("_meta") or {}).get("was_deleted_later") or x.get("removed_by_category"):
                continue
            out.append({"sub": sub, "title": x.get("title", ""), "comments": x.get("num_comments", 0),
                        "score": x.get("score", 0), "over_18": x.get("over_18", False),
                        "created": datetime.fromtimestamp(x.get("created_utc", 0), timezone.utc).isoformat(),
                        "url": "https://www.reddit.com" + x.get("permalink", "")})
    return out


def roblox_search(query):
    url = ("https://apis.roblox.com/search-api/omni-search?searchQuery="
           f"{urllib.parse.quote(query)}&sessionId={uuid.uuid4()}&pageType=all")
    ids = []
    for group in fetch(url, as_json=True).get("searchResults", []):
        for c in group.get("contents", []):
            if c.get("contentType") == "Game" and c.get("universeId"):
                ids.append(c["universeId"])
    return ids


def roblox_check(name, extra, born, now):
    """Games that use the meme, made after it existed."""
    ids = []
    for q in [name] + extra:
        try:
            ids += roblox_search(q)
        except Exception as e:  # noqa: BLE001
            FAILS.append(f"Roblox search {q!r}: {e}")
        time.sleep(1)
    ids = list(dict.fromkeys(ids))
    key = words(name)
    games = []
    for i in range(0, len(ids), 50):
        try:
            data = fetch("https://games.roblox.com/v1/games?universeIds=" + ",".join(map(str, ids[i:i + 50])),
                         as_json=True)["data"]
        except Exception as e:  # noqa: BLE001
            FAILS.append(f"Roblox games lookup: {e}")
            continue
        for g in data:
            created = datetime.fromisoformat(g["created"].replace("Z", "+00:00"))
            if born and created < born - timedelta(days=14):
                continue  # older than the meme: shares words by accident
            text = g.get("name", "") + " " + (g.get("description") or "")
            shared = key & words(text)
            need = 1 if len(key) <= 1 else 2
            if len(shared) >= need:
                games.append({"universe": g["id"], "name": g["name"], "playing": g.get("playing", 0),
                              "visits": g.get("visits", 0), "age_days": (now - created).days,
                              "shares": sorted(shared)})
        time.sleep(0.5)
    games.sort(key=lambda x: (-x["playing"], x["age_days"]))
    if not games:
        label = "UNTAKEN"
    elif any(g["age_days"] <= 7 for g in games) and not any(g["playing"] >= 1000 for g in games):
        label = "TAKEN-NEW"
    else:
        label = "TAKEN"
    return label, games


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-age", type=float, default=3, help="days a meme counts as FRESH (default 3)")
    ap.add_argument("--add", action="append", default=[], help="a meme seen elsewhere (TikTok, Shorts, X)")
    ap.add_argument("--extra", action="append", default=[],
                    help="'<meme>=<roblox query>|<query>' more Roblox searches for one meme")
    ap.add_argument("--geo", action="append", default=None, help="Google Trends regions (default US, GB)")
    ap.add_argument("--newest", type=int, default=25, help="KYM newest entries to read")
    ap.add_argument("--history", default=DEFAULT_HISTORY)
    ap.add_argument("--reddit-days", type=float, default=2, help="Reddit pulse window in days (default 2)")
    ap.add_argument("--reddit-limit", type=int, default=10, help="posts per subreddit (default 10)")
    ap.add_argument("--no-reddit", action="store_true")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    extra = {}
    for e in a.extra:
        k, _, v = e.partition("=")
        extra[k.strip().lower()] = [x.strip() for x in v.split("|") if x.strip()]
    hist = json.load(open(a.history, encoding="utf-8")) if os.path.exists(a.history) else {}

    memes = []
    try:
        cands = kym_candidates(a.newest)
    except Exception as e:  # noqa: BLE001
        FAILS.append(f"Know Your Meme index: {e}")
        cands = {}
    for url, srcs in cands.items():
        try:
            p = kym_page(url)
        except Exception as e:  # noqa: BLE001
            FAILS.append(f"KYM page {url}: {e}")
            continue
        time.sleep(0.7)
        name = meme_name(p["title"]) if "/editorials/" in url else re.split(r"\s*[/|(]\s*", p["title"])[0]
        memes.append({"name": name, "title": p["title"], "url": url, "sources": sorted(srcs),
                      "published": p["published"], "views": p["views"], "about": p["about"][:300]})
    for m in a.add:
        memes.append({"name": m, "title": m, "url": None, "sources": ["added by hand"], "published": None,
                      "views": None, "about": ""})

    # one row per meme name (an entry and its editorial are the same meme)
    merged = {}
    for m in memes:
        k = " ".join(sorted(words(m["name"]))) or m["name"].lower()
        if k in merged:
            o = merged[k]
            o["sources"] = sorted(set(o["sources"]) | set(m["sources"]))
            if m["published"] and (not o["published"] or m["published"] < o["published"]):
                o["published"] = m["published"]
            o["views"] = max(o["views"] or 0, m["views"] or 0) or None
        else:
            merged[k] = m

    rows = []
    for k, m in merged.items():
        first = hist.get(k, {}).get("first_seen")
        dates = [datetime.fromisoformat(d) for d in (m["published"], first) if d]
        born = min(dates) if dates else now
        age = (now - born).total_seconds() / 86400
        m["age_days"] = round(age, 1)
        m["first_seen"] = first or now.isoformat()
        m["fresh"] = "FRESH" if age <= a.max_age else ("WARM" if age <= 7 else "STALE")
        hist.setdefault(k, {"first_seen": now.isoformat(), "name": m["name"]})
        if m["fresh"] != "STALE":
            m["roblox"], m["games"] = roblox_check(m["name"], extra.get(m["name"].lower(), []), born, now)
        else:
            m["roblox"], m["games"] = "not checked (stale)", []
        rows.append(m)
    order = {"FRESH": 0, "WARM": 1, "STALE": 2}
    rows.sort(key=lambda r: (order[r["fresh"]], r["age_days"]))
    trends = google_trends(a.geo or ["US", "GB"])
    pulse = [] if a.no_reddit else reddit_pulse(REDDIT_SUBS, a.reddit_days, a.reddit_limit)

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump({"pulled": now.isoformat(), "max_age": a.max_age, "memes": rows, "search_spikes": trends, "reddit_pulse": pulse,
               "failures": FAILS}, open(a.out + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.makedirs(os.path.dirname(os.path.abspath(a.history)), exist_ok=True)  # a fresh install has no data/ yet
    json.dump(hist, open(a.history, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    L = [f"# Meme scan, pulled {now:%Y-%m-%d %H:%M} UTC", ""]
    if FAILS:
        L += ["**WARNING: some lookups failed. Re-run before trusting a TAKEN/UNTAKEN label:**", ""]
        L += [f"- {f}" for f in FAILS] + [""]
    fresh = [r for r in rows if r["fresh"] == "FRESH"]
    L += [f"{len(rows)} memes read, **{len(fresh)} FRESH** (<= {a.max_age:g} days), "
          f"{sum(r['fresh'] == 'WARM' for r in rows)} warm, {sum(r['fresh'] == 'STALE' for r in rows)} stale. "
          "Age is a floor: KYM writes a meme up after it is already going.", ""]
    L += ["| fresh | age d | meme | Roblox | best game (playing, age d) | KYM views | source |",
          "|---|---:|---|---|---|---:|---|"]
    for r in rows:
        if r["fresh"] == "STALE":
            continue
        b = r["games"][0] if r["games"] else None
        best = f"{b['name']} ({b['playing']:,}, {b['age_days']}d)" if b else ""
        link = f"[{r['name']}]({r['url']})" if r["url"] else r["name"]
        L.append(f"| {r['fresh']} | {r['age_days']} | {link} | {r['roblox']} ({len(r['games'])}) | {best} | "
                 f"{r['views'] or ''} | {', '.join(r['sources'])} |")
    L += ["", "## Fresh and warm memes: what they are, and the Roblox games that use them", ""]
    for r in rows:
        if r["fresh"] == "STALE":
            continue
        L.append(f"### {r['name']} ({r['fresh']}, {r['age_days']} d, {r['roblox']})")
        if r["about"]:
            L.append(r["about"])
        for g in r["games"][:8]:
            L.append(f"- {g['name']}: {g['playing']:,} playing, {g['visits']:,} visits, {g['age_days']} d old "
                     f"(shares: {', '.join(g['shares'])}, universe {g['universe']})")
        L.append("")
    L += ["## Stale (over 7 days: assume Roblox already has it)", ""]
    L += [f"- {r['name']} ({r['age_days']} d)" for r in rows if r["fresh"] == "STALE"] or ["- none"]
    L += ["", "## Google search spikes (mostly news: pick out the memes by hand, then re-run with --add)", ""]
    for t in trends:
        L.append(f"- [{t['geo']}] **{t['term']}** {t['traffic']} ({t['published'][:16]}): "
                 + " / ".join(t["news"]))
    L += ["", f"## Reddit pulse: most discussed in the last {a.reddit_days:g} days (via reddit-fetch / Arctic Shift)",
          "", "Titles are not meme names. Pick out the memes by hand, then re-run with --add. "
          "OutOfTheLoop 'what's going on with X' posts name things people have only just noticed.", ""]
    if REDDIT_MISSING:
        L.append("- skipped: no reddit-fetch script found (optional; set REDDIT_FETCH_SCRIPT or use --no-reddit)")
    for x in pulse:
        if x["over_18"]:
            continue
        L.append(f"- [r/{x['sub']}] [{x['title'][:110]}]({x['url']}) {x['comments']:,} comments "
                 f"({x['created'][:16]})")
    if not pulse:
        L.append("- none read")
    open(a.out + ".md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"{len(fresh)} fresh memes; wrote {a.out}.md")
    if FAILS:
        print(f"WARNING: {len(FAILS)} lookups failed (see report)", file=sys.stderr)


if __name__ == "__main__":
    main()
