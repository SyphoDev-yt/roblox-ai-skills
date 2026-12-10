"""Split a loop family into RE-SKINS and MUTATIONS, and say how each did.

    PYTHONUTF8=1 python mutations.py market_a.json [market_b.json ...] \
        --family "(?i)\\bfor\\b" --verbs "throw|snipe|shoot|fish|cast|drill|dive|net|kick|launch" \
        --reskin "(?i)throw (food|seeds?)" --since 2026-09-18 --out mutations_for_animals.md

Why this exists (2026-12-02). The idea runs of 17 Nov and 1 Dec called "throw X for Y" a DECLINE trap: 100+
new games in 60 days, a leader holding most players. Inside that same family, Snipe For Animals (created
14 Nov) reached 122,107 playing. Counting the family as one cohort hid the signal, because it mixes two
different kinds of entrant:

- RE-SKIN: the parent's own verb and object, with only the reward or theme swapped ("Throw Food For Clowns").
  27 of them since the parent: best 4,139, none at 10,000.
- MUTATION: a different proven fantasy plugged into the loop's verb ("Snipe", "Fish", "Shoot Arrows",
  "Throw a Friend"). 74 of them: 10 at 1,000+, 5 at 10,000+, including the 122K game.

A crowded family is a trap for re-skins and can still be open for mutations. This script measures both, so
the life-cycle stage is never applied to a mutation without checking. Survivorship applies: search only sees
games that still rank, so both rates are better than the truth.

Inputs: any market_scan.py JSONs (games are de-duplicated by universe). A game is in the family when its name
matches --family AND starts with one of --verbs (after tags like [UPD] or +1). It is a re-skin when its name
matches --reskin, otherwise a mutation. Read the printed names: a regex can misfile a game, and --exclude
drops it.
"""
import argparse
import json
import re
import sys

LEAD = r"^\W*(\[[^\]]*\]\s*|\([^)]*\)\s*)*(\+1\s*)?"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("scans", nargs="+", help="market_scan JSON files")
    ap.add_argument("--family", required=True, help="regex on the name that marks the family (e.g. '(?i)\\bfor\\b')")
    ap.add_argument("--verbs", required=True, help="alternation of the verbs a family name starts with")
    ap.add_argument("--reskin", required=True, help="regex for the parent's own verb+object (a re-skin)")
    ap.add_argument("--since", default="", help="only games created on or after this date (the parent's launch)")
    ap.add_argument("--exclude", action="append", default=[], type=int, help="universe id to drop")
    ap.add_argument("--show", type=int, default=15, help="rows to list per group")
    ap.add_argument("--out")
    a = ap.parse_args()

    games, pulled = {}, set()
    for path in a.scans:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("stats", {}).get("pulled_utc"):
            pulled.add(str(data["stats"]["pulled_utc"]))
        for g in data.get("games", []):
            games[g["universe"]] = g
    fam_re = re.compile(a.family)
    verb_re = re.compile(LEAD + r"(" + a.verbs + r")\b", re.I)
    reskin_re = re.compile(a.reskin)

    groups = {"re-skin": [], "mutation": []}
    for g in games.values():
        if g["universe"] in a.exclude or (a.since and g["created"] < a.since):
            continue
        if fam_re.search(g["name"]) and verb_re.search(g["name"]):
            groups["re-skin" if reskin_re.search(g["name"]) else "mutation"].append(g)

    def rate(v, n):
        return f"{n} ({100 * n / len(v):.0f}%)" if v else "0"

    out = ["# Re-skins vs mutations", "",
           f"{len(a.scans)} scans" + (f", pulled {', '.join(sorted(pulled))}" if pulled else ""),
           f"Family: `{a.family}` starting with `{a.verbs}`; re-skin: `{a.reskin}`"
           + (f"; created on or after {a.since}" if a.since else ""), "",
           "| Kind | Games | 100+ | 1,000+ | 10,000+ | Best |", "|---|---:|---:|---:|---:|---|"]
    for k, v in groups.items():
        v.sort(key=lambda g: -g["playing"])
        best = f"{v[0]['name']} ({v[0]['playing']:,})" if v else "-"
        out.append(f"| {k} | {len(v)} | {rate(v, sum(g['playing'] >= 100 for g in v))} | "
                   f"{rate(v, sum(g['playing'] >= 1000 for g in v))} | "
                   f"{rate(v, sum(g['playing'] >= 10000 for g in v))} | {best} |")
    out += ["", "Read both columns: 1,000+ is the safe-win rate, 10,000+ is the breakout rate. On 2026-12-02 re-skins "
            "of Throw Food For Animals reached 1,000 MORE often than mutations (19% vs 14%) but none reached 10,000; "
            "5 mutations did. A family is a trap only for the kind whose rates are poor.",
            "Exclude the parent with --exclude to see its copies alone.",
            "Survivorship: dead games don't rank, so the real rates are lower."]
    for k, v in groups.items():
        out += ["", f"## {k} ({len(v)})", "", "| playing | game | created | universe |", "|---:|---|---|---:|"]
        out += [f"| {g['playing']:,} | {g['name']} | {g['created']} | {g['universe']} |" for g in v[:a.show]]
    text = "\n".join(out)
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
