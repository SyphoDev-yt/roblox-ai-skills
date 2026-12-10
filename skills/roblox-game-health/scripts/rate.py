"""Rate a Roblox experience's health from a collect.py snapshot against references/benchmarks.json.

    python rate.py <snapshots folder or snapshot.json> [--days 7] [--hep 12] [--ad-spend 32 --ad-plays 2100]
                   [--report <folder>]

Rules (from the benchmark research):
  - retention is POOLED over daily cohorts, weighted by new users that day; never an average of daily percentages
  - points flagged NotStatisticallySignificant are dropped
  - every rate gets a 95% Wilson interval; a metric is RATED only when n >= its minimum AND the interval sits in
    one band, otherwise it is "between X and Y" or "too early (n/min)"
  - today's (incomplete) day is excluded
Manual inputs (no API exists): --hep = highly engaged players toward Kids & Select (Creator Hub > Reach more
players; pass it each run so the slope can be tracked), --ad-spend / --ad-plays from Ads Manager.
Writes <report>/health_<date>.md (default: a reports/ folder next to the snapshots) and prints it.
"""
import argparse
import datetime as dt
import glob
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = json.load(open(os.path.join(os.path.dirname(HERE), "references", "benchmarks.json"), encoding="utf-8"))
NAMES = ["POOR", "OK", "GOOD", "GREAT"]


def wilson(k, n, z=1.96):
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def band(key, v):
    b = BENCH["metrics"][key]["bands"]
    if BENCH["metrics"][key].get("lower_better"):
        return 0 if v > b[0] else 1 if v > b[1] else 2 if v > b[2] else 3
    return 0 if v < b[0] else 1 if v < b[1] else 2 if v < b[2] else 3


def fmt(key, v):
    u = BENCH["metrics"][key]["unit"]
    if v is None:
        return "-"
    return f"{v * 100:.1f}%" if u == "pct" else f"{v:.1f} min" if u == "min" else f"{v:.2f} R$" if u == "robux" else f"${v:.4f}"


def pts(snap, metric, key="_all", days=None):
    """[(date, value)] for complete days in the window, NotStatisticallySignificant dropped."""
    ser = ((snap["metrics"].get(metric) or {}).get(key)) or []
    out = [(d, v) for d, v, st in ser if st != "NotStatisticallySignificant"]
    today = snap["taken_utc"][:10]
    out = [(d, v) for d, v in out if d < today]
    if days:
        cut = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
        out = [(d, v) for d, v in out if d >= cut]
    return out


def bd(snap, name, key, days):
    ser = ((snap.get("breakdowns") or {}).get(name) or {}).get(key) or []
    today = snap["taken_utc"][:10]
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    return {d: v for d, v, st in ser if st != "NotStatisticallySignificant" and cut <= d < today}


def judge(key, value, n, lo=None, hi=None):
    m = BENCH["metrics"][key]
    r = {"key": key, "label": m["label"], "value": value, "n": n, "min_n": m["min_n"], "n_of": m["n_of"],
         "lo": lo, "hi": hi, "strength": m["strength"]}
    if value is None or n == 0:
        r["verdict"], r["band"] = "no data yet", None
        return r
    r["band"] = band(key, value)
    if lo is not None:
        bl, bh = sorted((band(key, lo), band(key, hi)))
        if n >= m["min_n"] and bl == bh:
            r["verdict"] = NAMES[bl]
        elif n >= m["min_n"]:
            r["verdict"] = f"between {NAMES[bl]} and {NAMES[bh]}"
        else:
            r["verdict"] = f"too early ({n}/{m['min_n']} {m['n_of']}); leaning {NAMES[r['band']]}"
    else:
        r["verdict"] = NAMES[r["band"]] if n >= m["min_n"] else f"too early ({n}/{m['min_n']} {m['n_of']}); leaning {NAMES[r['band']]}"
    r["rated"] = n >= m["min_n"] and r["verdict"] in NAMES
    return r


def retention(snap, metric, key_name, days):
    """Pool cohorts: returners = sum(rate_d * new_d), n = sum(new_d)."""
    new = bd(snap, "DailyActiveUsers|IsNewUser", "IsNewUser=New", days + 31)
    rates = dict(pts(snap, metric, days=days + 31))
    k = n = 0.0
    for d, rate in rates.items():
        if d in new and new[d] > 0:
            k += rate * new[d]
            n += new[d]
    n = int(round(n))
    if n == 0:
        return judge(key_name, None, 0)
    lo, hi = wilson(k, n)
    return judge(key_name, k / n, n, lo, hi)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("snapshot")
    a.add_argument("--days", type=int, default=7)
    a.add_argument("--hep", type=int, default=None, help="highly engaged players now (Creator Hub > Reach more players)")
    a.add_argument("--ad-spend", type=float, default=None)
    a.add_argument("--ad-plays", type=int, default=None)
    a.add_argument("--report", default=None)
    args = a.parse_args()
    files = sorted(glob.glob(os.path.join(args.snapshot, "*.json"))) if os.path.isdir(args.snapshot) else [args.snapshot]
    snap = json.load(open(files[-1]))
    prev = json.load(open(files[-2])) if len(files) > 1 else None
    W = args.days
    dau = dict(pts(snap, "DailyActiveUsers", days=W))
    dau_days = int(sum(dau.values()))
    res = {}
    res["D1"] = retention(snap, "ForwardD1Retention", "D1", W)
    res["D7"] = retention(snap, "ForwardD7Retention", "D7", W)
    res["D30"] = retention(snap, "ForwardD30Retention", "D30", W)
    for key, metric in (("session", "AverageSessionLengthMinutes"), ("playtime", "AveragePlayTimeMinutesPerDAU")):
        p = dict(pts(snap, metric, days=W))
        num = sum(v * dau.get(d, 0) for d, v in p.items())
        den = sum(dau.get(d, 0) for d in p)
        res[key] = judge(key, num / den if den else None, int(den))
    payers = sum(v for _, v in pts(snap, "PayingUsers", days=W))
    revenue = sum(v for _, v in pts(snap, "DailyRevenue", days=W))
    if dau_days:
        lo, hi = wilson(payers, dau_days)
        res["cvr"] = judge("cvr", payers / dau_days, dau_days, lo, hi)
        res["arpdau"] = judge("arpdau", revenue / dau_days, int(payers))
    else:
        res["cvr"], res["arpdau"] = judge("cvr", None, 0), judge("arpdau", None, 0)
    ptr = pts(snap, "RFYPlayThroughRate", days=W)
    res["ptr"] = judge("ptr", sum(v for _, v in ptr) / len(ptr) if ptr else None, len(ptr))
    if args.ad_spend is not None and args.ad_plays:
        res["cpp"] = judge("cpp", args.ad_spend / args.ad_plays, args.ad_plays)

    # overall grade over RATED metrics (weighted); provisional grade over leanings
    rated = [r for r in res.values() if r.get("rated") and BENCH["metrics"][r["key"]]["weight"]]
    lean = [r for r in res.values() if r.get("band") is not None and BENCH["metrics"][r["key"]]["weight"]]

    def grade(rs):
        w = sum(BENCH["metrics"][r["key"]]["weight"] for r in rs)
        s = sum(BENCH["metrics"][r["key"]]["weight"] * r["band"] for r in rs) / w
        return "A" if s >= 2.5 else "B" if s >= 1.75 else "C" if s >= 1.0 else "D" if s >= 0.5 else "F", s
    if rated and len(rated) >= 3:
        overall = "%s (score %.1f/3, from %d rated metrics)" % (*grade(rated), len(rated))
    elif lean:
        g, s = grade(lean)
        overall = f"TOO EARLY TO GRADE. Provisional lean: {g} (score {s:.1f}/3) from {len(lean)} small-sample metrics"
    else:
        overall = "TOO EARLY TO GRADE: no analytics data in the window yet"

    # diagnosis: ACTIONS only from rated metrics; small-sample leanings become WATCH items, never instructions
    bounce = pts(snap, "RFYDuration0To60", days=W)

    def conditions(B):
        low = lambda k: B.get(k) is not None and B[k] == 0
        ok = lambda k: B.get(k) is not None and B[k] >= 1
        return {"bounce_high": False,  # no benchmark exists: compared against the game's own baseline in the report text
             "session_low&D1_low": low("session") and low("D1"), "session_low": low("session") and not low("D1"),
             "session_ok&D1_low": ok("session") and low("D1"), "D1_ok&D7_low": ok("D1") and low("D7"),
             "D7_ok&D30_low": ok("D7") and low("D30"), "ptr_low": low("ptr"), "cvr_low": low("cvr"),
             "cvr_ok&arpdau_low": ok("cvr") and low("arpdau"), "ads_d1_below_organic": False, "hep_flat": False}
    conds = conditions({k: r.get("band") for k, r in res.items() if r.get("rated")})
    lean_conds = conditions({k: r.get("band") for k, r in res.items()})
    # ads vs organic D1 (needs both sources present)
    src = (snap.get("breakdowns") or {}).get("ForwardD1Retention|AcquisitionSource") or {}
    # only with enough ad players to mean anything: on 2026-10-23 this fired off ONE day's 0% from a handful of
    # ad players and called the creatives wrong ("actions come only from rated metrics")
    ad_dau = (snap.get("breakdowns") or {}).get("DailyActiveUsers|AcquisitionSource") or {}
    # count the ad players only on the days that HAVE an ad D1 value: on 2026-10-24 a 38-player ad day
    # with no D1 yet (it lands a day later) pushed the count past 30 while the D1s came from 0- and
    # 6-player days, and the rule fired again
    d1_days = {day for day, _, _ in src.get("AcquisitionSource=SponsoredAds", [])}
    ad_users = sum(n for day, n, _ in ad_dau.get("AcquisitionSource=SponsoredAds", []) if day in d1_days)
    if "AcquisitionSource=SponsoredAds" in src and len(src) > 1 and ad_users >= 30:
        def avg(k):
            v = [x for _, x, st in src[k] if st != "NotStatisticallySignificant"]
            return sum(v) / len(v) if v else None
        ad = avg("AcquisitionSource=SponsoredAds")
        org = [avg(k) for k in src if k != "AcquisitionSource=SponsoredAds" and avg(k) is not None]
        if ad is not None and org and ad < 0.6 * (sum(org) / len(org)):
            conds["ads_d1_below_organic"] = True
    hep_line = ""
    if args.hep is not None:
        ks = BENCH["kids_select"]
        hep_line = f"Kids & Select: {args.hep}/{ks['target']} highly engaged players"
        if prev and prev.get("manual", {}).get("hep") is not None:
            h0, t0 = prev["manual"]["hep"], dt.datetime.fromisoformat(prev["taken_utc"].replace("Z", "+00:00"))
            t1 = dt.datetime.fromisoformat(snap["taken_utc"].replace("Z", "+00:00"))
            days = max((t1 - t0).total_seconds() / 86400, 0.01)
            rate = (args.hep - h0) / days
            hep_line += f" | +{args.hep - h0} in {days:.1f} days ({rate:.1f}/day)"
            if rate > 0:
                hep_line += f" | at this rate ~{(ks['target'] - args.hep) / rate:.0f} more days (window {ks['window_days']})"
            if days >= 3 and args.hep - h0 <= 1:
                conds["hep_flat"] = True
        snap.setdefault("manual", {})["hep"] = args.hep
        json.dump(snap, open(files[-1], "w"), indent=1)       # remember it for next run's slope
    actions = [d for d in BENCH["diagnosis"] if conds.get(d["when"])]
    watch = [d for d in BENCH["diagnosis"] if lean_conds.get(d["when"]) and d not in actions]

    pub = snap["public"]
    L = [f"# {pub.get('name') or 'Experience'} health check, {snap['taken_utc'][:16].replace('T', ' ')} UTC",
         "", f"**Overall: {overall}**", "",
         f"Window: last {W} complete days | DAU-days {dau_days} | playing now {pub.get('playing')} | visits {pub.get('visits')}"
         f" | likes {pub.get('up')}/{(pub.get('up') or 0) + (pub.get('down') or 0)} | favourites {pub.get('favourites')}"
         + "".join(f" | {k} badge {v}" for k, v in (pub.get("badges") or {}).items()), ""]
    if hep_line:
        L += [hep_line, ""]
    for c in snap.get("ads") or []:
        why = f" ({', '.join(c['delivery_reasons'])})" if c.get("delivery_reasons") else ""
        L += [f"Ad campaign \"{c['name']}\": {c['objective']}, {c['status']} / {c['delivery']}{why}, "
              f"{c['budget_type'].lower() if c.get('budget_type') else '?'} budget ${c['budget_usd']:.2f}"
              f" (resets in {c.get('billing_tz') or '?'}), {c['creatives']} creatives, paid by {c['payment']}, "
              f"since {str(c.get('start'))[:16].replace('T', ' ')}. Spend and plays: Ads Manager screenshot only.", ""]
    L += ["| Metric | Value | 95% range | Rating | Bands (OK/GOOD/GREAT from) | Trust |", "|---|---|---|---|---|---|"]
    order = BENCH["priority"] + [k for k in res if k not in BENCH["priority"]]
    for k in order:
        if k not in res:
            continue
        r = res[k]
        b = BENCH["metrics"][k]["bands"]
        rng = f"{fmt(k, r['lo'])} to {fmt(k, r['hi'])}" if r.get("lo") is not None and r["value"] is not None else "-"
        L.append(f"| {r['label']} | {fmt(k, r['value'])} | {rng} | {r['verdict']} | {' / '.join(fmt(k, x) for x in b)} | {r['strength'].split(' (')[0]} |")
    if bounce:
        L += ["", f"First-play bounce (0-60 s), daily: {', '.join(f'{d[5:]}: {v:.0%}' if v <= 1 else f'{d[5:]}: {v:g}' for d, v in bounce)} (no benchmark exists; watch the trend)"]
    if prev:
        L += ["", f"Previous snapshot: {prev['taken_utc'][:16]} (compare the table above with that report)"]
    L += ["", "## What to do next (highest priority first)"]
    if actions:
        for i, d in enumerate(actions, 1):
            L.append(f"{i}. **{d['cause']}.** {d['fix']} _[{d['strength']}]_")
    else:
        L.append("No metric is ratable AND weak yet, so there is nothing to act on from the data alone. The first ratable numbers are D1 at 150 new users, then session/playtime at 100 DAU-days.")
    if watch:
        L += ["", "## Watch (small-sample leanings, not verdicts: do NOT act on these yet)"]
        for d in watch:
            L.append(f"- {d['cause']} -> would mean: {d['fix']}")
    small = [r["label"] for r in res.values() if "too early" in r["verdict"] or r["verdict"] == "no data yet"]
    if small:
        L += ["", "Not ratable yet (sample too small or no data): " + ", ".join(small) + ". Leanings above are hints, not verdicts."]
    L += ["", "Missing from every API (supply by screenshot or flags): Ads Manager spend + plays (--ad-spend/--ad-plays; "
          "the Ads API gives campaign status and budget only), "
          "Kids & Select highly engaged count (--hep). Once DAU reaches 100, Roblox's own Benchmarks band in Creator Hub replaces these bands."]
    text = "\n".join(L)
    out = args.report or os.path.join(os.path.dirname(os.path.abspath(files[-1])), "..", "reports")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"health_{snap['taken_utc'][:10]}.md")
    open(path, "w", encoding="utf-8").write(text)
    print(text)
    print(f"\nWROTE {os.path.normpath(path)}")


if __name__ == "__main__":
    main()
