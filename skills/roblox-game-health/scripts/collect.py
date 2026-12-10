"""Collect a Roblox experience's health numbers into a dated JSON snapshot.

    python collect.py --universe <your universe id> --out <game>/work/stats/snapshots [--days 7] [--badge Founder=<badge id>]
    (--universe defaults to the ROBLOX_UNIVERSE_ID environment variable)

Sources:
  - public APIs (no key): playing now, visits, likes/dislikes, favourites, badge award counts
  - Open Cloud Analytics Query API (beta): needs a key with universe-analytics / universe.analytics:read on the
    experience, in env var ROBLOX_ANALYTICS_KEY (or the Windows user registry). A personal USER key works for a
    group-owned game (measured 2026-10-21). The key is never printed or written to the snapshot.
  - Open Cloud Ads Manager API (test): the same key with ad.campaign:read + ad.billing:read (added 2026-11-05)
    gives each campaign on the experience: status, delivery status (+ reasons), objective, payment type, budget,
    schedule, creative count, and the billing account's time zone (the day a DAILY budget resets in). Read only.
Not available from any API (ask the user for a screenshot): Ads Manager spend, plays and cost per play
(2026-11-05: no campaign or billing spend endpoint, and no advertiser spend metric in the Analytics API: its
AdsPublisherReporting* metrics are ad EARNINGS), and the Kids & Select "highly engaged players" count
(Creator Hub > Reach more players).

The snapshot keeps every daily point, so rate.py can show both the level and the trend.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

METRICS = [
    # retention + stickiness
    "ForwardD1Retention", "ForwardD7Retention", "ForwardD30Retention", "DauMauStickiness",
    # engagement
    "DailyActiveUsers", "MonthlyActiveUsers", "Visits", "AverageSessionLengthMinutes",
    "AveragePlayTimeMinutesPerDAU", "TotalPlayTimeHours",
    # monetisation
    "DailyRevenue", "PayingUsers", "PayingUsersCVR", "AverageRevenuePerUser", "AverageRevenuePerPayingUser",
    # acquisition / discovery
    "UniqueUsersWithImpressions", "UniqueUsersWithClicks", "UniqueUsersWithPlaySessions",
    "QualifiedUniqueUsersWithPlaySessions", "ImpressionCVR", "ClickCVR", "EndToEndCVR", "QualifiedEndToEndCVR",
    "RFYPlayThroughRate", "RFYDuration0To60", "RFYDuration61To180", "RFYD1Playtime",
    "ThumbnailImpressions", "ThumbnailQualifiedPTR", "ThumbnailQualifiedPlays",
]
# (metric, breakdown dimension): new-user counts weight the retention cohorts; source splits ads vs Home
BREAKDOWNS = [
    ("DailyActiveUsers", "IsNewUser"),
    ("ForwardD1Retention", "AcquisitionSource"),
    ("ForwardD7Retention", "AcquisitionSource"),
    ("DailyActiveUsers", "AcquisitionSource"),
]


def key():
    k = os.environ.get("ROBLOX_ANALYTICS_KEY")
    if not k and os.name == "nt":
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "[Environment]::GetEnvironmentVariable('ROBLOX_ANALYTICS_KEY','User')"],
                           capture_output=True, text=True)
        k = r.stdout.strip() or None
    return k


def http(method, url, body=None, api_key=None):
    h = {"User-Agent": "roblox-game-health", "Content-Type": "application/json"}
    if api_key:
        h["x-api-key"] = api_key
    req = urllib.request.Request(url, method=method, headers=h, data=json.dumps(body).encode() if body else None)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": {"message": str(e)}}


def series(r):
    """{series_key: [[date, value, status], ...]} from response.values[].dataPoints[]; key "_all" when no breakdown.
    status is kept so rate.py can drop NotStatisticallySignificant points."""
    out = {}
    for s in ((r or {}).get("response") or {}).get("values") or []:
        bd = s.get("breakdowns") or []
        name = ",".join(f"{b.get('dimension')}={b.get('value')}" for b in bd) or "_all"
        pts = []
        for p in s.get("dataPoints") or []:
            if isinstance(p.get("value"), (int, float)):
                pts.append([str(p.get("time"))[:10], p["value"], p.get("status")])
        out[name] = sorted(pts)
    return out


def query(api_key, universe, metric, start, end, breakdown=None):
    base = "https://apis.roblox.com/analytics-query-api/v1"
    body = {"metric": metric, "granularity": "OneDay", "startTime": start, "endTime": end}
    if breakdown:
        body["breakdown"] = [breakdown]
    for attempt in range(6):                 # the beta API rate-limits (429): back off and retry
        time.sleep(0.8)
        status, r = http("POST", f"{base}/universes/{universe}/metrics", body, api_key)
        if status != 429:
            break
        time.sleep(5 * (attempt + 1))
    for _ in range(20):                    # long queries return 202 + an operation path to poll
        if status != 202 and not (isinstance(r, dict) and r.get("done") is False):
            break
        op = r.get("path") or r.get("operation") or r.get("name")
        if not op:
            break
        time.sleep(1.5)
        status, r = http("GET", f"{base}/{op.lstrip('/')}", None, api_key)
    return status, r


def public(universe, badges):
    _, g = http("GET", f"https://games.roblox.com/v1/games?universeIds={universe}")
    d = (g.get("data") or [{}])[0]
    _, v = http("GET", f"https://games.roblox.com/v1/games/votes?universeIds={universe}")
    v = (v.get("data") or [{}])[0]
    _, f = http("GET", f"https://games.roblox.com/v1/games/{universe}/favorites/count")
    out = {"name": d.get("name"), "playing": d.get("playing"), "visits": d.get("visits"),
           "up": v.get("upVotes"), "down": v.get("downVotes"), "favourites": f.get("favoritesCount"), "badges": {}}
    for name, bid in badges.items():
        _, b = http("GET", f"https://badges.roblox.com/v1/badges/{bid}")
        out["badges"][name] = (b.get("statistics") or {}).get("awardedCount")
    return out


def ads(api_key, universe):
    """The experience's ad campaigns (Ads Manager API, read only). None plus a reason when the key can't read them."""
    base = "https://apis.roblox.com/ads-management/v1"
    st, r = http("GET", f"{base}/campaigns", None, api_key)
    if st in (401, 403):
        return None, f"HTTP {st}: key lacks ad.campaign:read"
    if st != 200:
        return None, f"HTTP {st}"
    _, b = http("GET", f"{base}/billing-accounts", None, api_key)
    zones = {x.get("id"): x.get("timeZone") for x in (b or {}).get("billingAccounts") or []}
    out = []
    for c in r.get("campaigns") or []:
        if str(c.get("targetUniverseId")) != str(universe):
            continue
        bud = c.get("budget") or {}
        out.append({"id": c.get("id"), "name": c.get("name"), "objective": c.get("objective"),
                    "payment": c.get("paymentType"), "status": c.get("status"),
                    "delivery": c.get("deliveryStatus"), "delivery_reasons": c.get("deliveryStatusReasons") or [],
                    "budget_type": bud.get("type"), "budget_usd": int(bud.get("amountMicros") or 0) / 1e6,
                    "start": (c.get("schedule") or {}).get("startTime"),
                    "duration_days": (c.get("schedule") or {}).get("durationInDays"),
                    "creatives": len(c.get("creativeAssetIds") or []), "targeting": c.get("targeting") or {},
                    "updated": c.get("updateTime"), "billing_tz": zones.get(c.get("billingAccountId"))})
    return out, None


def main():
    a = argparse.ArgumentParser()
    env_u = os.environ.get("ROBLOX_UNIVERSE_ID")
    a.add_argument("--universe", type=int, required=not env_u, default=int(env_u) if env_u else None,
                   help="your experience's universe id (default: ROBLOX_UNIVERSE_ID)")
    a.add_argument("--out", required=True, help="folder for snapshots/<YYYY-MM-DD_HHMM>.json")
    a.add_argument("--days", type=int, default=14)
    a.add_argument("--badge", action="append", default=[], help="Name=badgeId (repeatable)")
    args = a.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    snap = {"taken_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "universe": args.universe,
            "public": public(args.universe, dict(b.split("=", 1) for b in args.badge)), "metrics": {}, "breakdowns": {}, "errors": {}}
    k = key()
    if not k:
        snap["errors"]["_key"] = "ROBLOX_ANALYTICS_KEY not set: public numbers only"
    else:
        end = now.replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=1)
        start = end - dt.timedelta(days=args.days)
        s, e = start.strftime("%Y-%m-%dT%H:%M:%SZ"), end.strftime("%Y-%m-%dT%H:%M:%SZ")
        for m in METRICS:
            st, r = query(k, args.universe, m, s, e)
            if st in (401, 403):
                snap["errors"]["_key"] = f"HTTP {st}: key lacks universe.analytics:read on this experience"
                break
            if st >= 400 or st == 0:
                snap["errors"][m] = ((r or {}).get("error") or {}).get("message", f"HTTP {st}")
                continue
            snap["metrics"][m] = series(r)
        if "_key" not in snap["errors"]:
            for m, dim in BREAKDOWNS:
                st, r = query(k, args.universe, m, s, e, dim)
                if st >= 400 or st == 0:
                    snap["errors"][f"{m}|{dim}"] = ((r or {}).get("error") or {}).get("message", f"HTTP {st}")
                    continue
                snap["breakdowns"][f"{m}|{dim}"] = series(r)
        snap["ads"], err = ads(k, args.universe)
        if err:
            snap["errors"]["_ads"] = err
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, now.strftime("%Y-%m-%d_%H%M") + ".json")
    json.dump(snap, open(path, "w"), indent=1)
    got = sum(1 for v in snap["metrics"].values() if any(v.values()))
    print(f"WROTE {path}  ({got}/{len(METRICS)} metrics with data; errors: {len(snap['errors'])})")


if __name__ == "__main__":
    main()
