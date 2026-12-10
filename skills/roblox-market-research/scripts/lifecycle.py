"""Deep read + life-cycle stage for one niche, from a market_scan JSON.

    python lifecycle.py market_bridge.json --about "physics|beam|engineer|traffic|collapse" \
        --out lifecycle_bridge.md

Why (2026-11-09): "Sub Descent" was pitched at 70.5 GOOD after reading the top 14 of 148 scan rows. The full read
found three near-exact copies at 0-25 players and a previous wave (Dive Down peaked 43.4K in Oct 2025, now ~31).
The rules since then: (1) read EVERY row before presenting an idea, (2) only present EMERGING niches
(infancy / early growth on the S-curve), never ones that already peaked.

What it does:
- keeps the rows whose NAME or DESCRIPTION matches --about (the idea's own words, not just the title filter),
  so a direct competitor with an odd name is not missed; prints every one of them, not a top-N;
- counts entrants by creation window (30 / 60 / 90 / 180 / 365 / older days) and how many reached 100 / 1,000;
- flags FORMER WAVES: games older than 120 days with 5M+ visits that now hold under 200 players. Those are a
  niche that already had its moment, the clearest sign of decline;
- names a stage. The stage is a heuristic from these counts. Confirm the leader's 7-day trend on RoTrends
  (rotrends.com/game/<universe>) before quoting it, because this script can't see history.

Stages (S-curve / bell-shaped demand):
  INFANCY   leader under 45 days old, 8 or fewer entrants in 60 days, no former wave
  GROWTH    leader under 90 days old, entrants rising, at least one copy at 100+, no big former wave
  MATURITY  25+ entrants in 60 days, or the leader is over 180 days old and still on top
  DECLINE   a former wave exists and recent entrants mostly fail (<20% reach 100 players), or 5+ former waves
            (the niche has already had its moment several times; Sub Descent's deep-sea scan had 19)
Only INFANCY and early GROWTH may be presented as opportunities.
"""
import argparse
import json
import re
import sys

WINDOWS = [30, 60, 90, 180, 365, 10**6]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scan", help="market_scan JSON")
    ap.add_argument("--about", default="", help="regex on name + description: the idea's own words")
    ap.add_argument("--exclude", action="append", default=[], type=int, help="universe id to drop after reading")
    ap.add_argument("--out")
    a = ap.parse_args()
    data = json.load(open(a.scan, encoding="utf-8"))
    pat = re.compile(a.about, re.I) if a.about else None
    rows = [r for r in data["games"] if r["universe"] not in a.exclude
            and (not pat or pat.search(r["name"] + " " + r["about"]))]
    if not rows:
        print("NO ROWS MATCH --about: widen it or re-scan with more queries", file=sys.stderr)
        sys.exit(1)
    rows.sort(key=lambda r: r["playing"], reverse=True)
    leader = rows[0]
    former = [r for r in rows if r["age_days"] > 120 and r["visits"] >= 5_000_000 and r["playing"] < 200]
    win = []
    lo = 0
    for hi in WINDOWS:
        g = [r for r in rows if lo < r["age_days"] <= hi]
        win.append((lo, hi, len(g), sum(r["playing"] >= 100 for r in g), sum(r["playing"] >= 1000 for r in g)))
        lo = hi
    new60 = [r for r in rows if r["age_days"] <= 60]
    hit100 = sum(r["playing"] >= 100 for r in new60) / max(1, len(new60))
    big_former = [r for r in former if r["visits"] >= 20_000_000]
    if (former and hit100 < 0.2) or len(former) >= 5:
        stage = "DECLINE"
    elif len(new60) >= 25 or (leader["age_days"] > 180):
        stage = "MATURITY"
    elif leader["age_days"] <= 45 and len(new60) <= 8 and not former:
        stage = "INFANCY"
    elif leader["age_days"] <= 90 and not big_former:
        stage = "GROWTH"
    else:
        stage = "MATURITY"

    L = [f"# Life cycle: {a.scan}", "",
         f"Pulled {data['stats']['pulled_utc']}. {len(data['games'])} rows read, {len(rows)} match the idea "
         f"(`{a.about or 'all'}`).", "",
         f"## Stage: **{stage}** (heuristic; confirm the leader's 7-day trend on RoTrends)", "",
         f"- Leader: {leader['name']} ({leader['playing']:,} playing, {leader['age_days']} days old, "
         f"universe {leader['universe']})",
         f"- New in 60 days: {len(new60)}, of which {hit100:.0%} reached 100 playing",
         f"- Former waves (120+ days old, 5M+ visits, now <200 playing): {len(former)}"]
    L += [f"  - {r['name']}: {r['visits']:,} visits, {r['playing']} playing now, created {r['created']}"
          for r in former[:10]]
    L += ["", "| created | entrants | at 100+ | at 1,000+ |", "|---|---:|---:|---:|"]
    for lo, hi, n, h1, h2 in win:
        label = f"{lo}-{hi} days ago" if hi < 10**6 else f"over {lo} days ago"
        L.append(f"| {label} | {n} | {h1} | {h2} |")
    L += ["", "## Every matching game (read each description before calling it a competitor)", "",
          "| playing | game | visits | like % | created | universe | says |", "|---:|---|---:|---:|---|---:|---|"]
    for r in rows:
        L.append(f"| {r['playing']:,} | {r['name']} | {r['visits']:,} | {r['like']} | {r['created']} | "
                 f"{r['universe']} | {r['about'][:110].replace('|', '/')} |")
    text = "\n".join(L)
    print(text)
    if a.out:
        open(a.out, "w", encoding="utf-8", newline="\n").write(text + "\n")


if __name__ == "__main__":
    main()
