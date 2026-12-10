"""Match a game idea against the success profile: every good trait and none of the bad ones = 100%.

    python success_profile.py profile.json
    python success_profile.py profile.json --market market_ragdoll.json --theme-market market_disaster.json \
        --out success.md

references/success_profile.md defines the 17 traits, their weights (summing to 100), and what counts as the
good (`yes`) and failure (`bad`) version of each. The percentage is the weight of the `yes` traits minus the
weight of the `bad` ones, floored at 0. It says how close the idea is to the profile of games that worked,
not yet a chance of success (see calibration.md).

The rules that stop it being inflated, as in score.py:
- every trait must be answered: yes, no or bad;
- a `yes` needs at least one evidence item;
- the five market traits can be filled from market_scan JSON instead of by hand. A hand answer in
  profile.json wins over the automatic one, so a filter mistake can be corrected, but the report shows both.

profile.json:
{
  "idea": "Disaster Ragdoll Sandbox",
  "traits": {"solo": {"answer": "yes", "evidence": ["leaders run 1-player servers"]}, ...}
}
"""
import argparse
import json
import sys
from datetime import datetime

# trait: (weight, group, label). Order = report order. Kept in step with references/success_profile.md.
TRAITS = {
    "fantasy_proven": (10, "Market", "The activity's new games get players"),
    "theme_proven": (6, "Market", "The theme's own new games get players"),
    "no_dominant_leader": (6, "Market", "No single game owns the niche"),
    "copies_work": (6, "Market", "Copies of the leader reach 1,000"),
    "wave_live": (4, "Market", "The niche's newest hit is recent"),
    "specific_hook": (6, "Market", "A specific, recognisable hook"),
    "action_in_10s": (8, "First 2 minutes", "Core action within 10 s"),
    "win_in_60s": (8, "First 2 minutes", "Guaranteed win inside 60 s"),
    "nothing_to_learn": (5, "First 2 minutes", "Nothing to learn first"),
    "day2_hook_in_2min": (9, "Coming back", "Day-2 hook shown in the first 2 minutes"),
    "solo": (8, "Coming back", "Fully fun alone"),
    "title_says_it": (4, "Getting clicked", "The title says what you do"),
    "one_image": (4, "Getting clicked", "One picture shows the fun"),
    "not_a_clone": (4, "Getting clicked", "Not a clone"),
    "build_in_2_weeks": (5, "Build, money, rules", "Ships in 2 weeks with the pipeline"),
    "first_purchase": (4, "Build, money, rules", "A first purchase in session 1"),
    "rules_clear": (3, "Build, money, rules", "No rating or rule problem"),
}
ANSWERS = ("yes", "no", "bad")
MARK = {"yes": "✅ yes", "no": "➖ no", "bad": "❌ bad"}


def rate(hit, n):
    return hit / n if n else 0.0


def auto_market(path, theme_path):
    """The market traits from market_scan JSON: {trait: (answer, evidence line)}."""
    out = {}
    if path:
        d = json.load(open(path, encoding="utf-8"))
        s, games = d["stats"], d["games"]
        r = rate(s["cohort_1000plus"], s["cohort_n"])
        line = (f"{s['cohort_1000plus']} of {s['cohort_n']} new games ({s['cohort_label']}) hold 1,000+ "
                f"({r:.0%}), pulled {s['pulled_utc']}")
        out["fantasy_proven"] = ("yes" if r >= 0.25 else "bad" if r < 0.10 else "no", line)
        if not theme_path:
            out["theme_proven"] = ("yes" if r >= 0.25 else "bad" if r < 0.15 else "no", "same cohort: " + line)
        share = s["top_share_pct"]
        out["no_dominant_leader"] = ("yes" if share < 50 else "bad" if share > 80 else "no",
                                     f"{s['top_name']} holds {share}% of the niche's players")
        # copies = cohort games at 1,000+ that aren't the niche's biggest game
        top = games[0]["universe"]
        cohort = [g for g in games if g["universe"] != top and (
            day(g["created"]) > day(next(x for x in games if x["name"] == s["leader"])["created"])
            if s.get("leader") else g["age_days"] <= cohort_days(s))]
        hits = [g for g in cohort if g["playing"] >= 1000]
        out["copies_work"] = ("yes" if len(hits) >= 2 else "bad" if len(cohort) >= 3 and not hits else "no",
                              f"{len(hits)} of {len(cohort)} games besides the leader hold 1,000+"
                              + (f" (best {max(hits, key=lambda g: g['playing'])['name']})" if hits else ""))
        new_hits = [g for g in games if g["playing"] >= 1000]
        newest = min(new_hits, key=lambda g: g["age_days"]) if new_hits else None
        if newest:
            age = newest["age_days"]
            out["wave_live"] = ("yes" if age <= 60 else "bad" if age > 365 else "no",
                                f"newest game at 1,000+: {newest['name']}, {age} days old")
        else:
            out["wave_live"] = ("bad", "no game in the scan holds 1,000+")
    if theme_path:
        s = json.load(open(theme_path, encoding="utf-8"))["stats"]
        r = rate(s["cohort_1000plus"], s["cohort_n"])
        out["theme_proven"] = ("yes" if r >= 0.25 else "bad" if r < 0.15 else "no",
                               f"theme: {s['cohort_1000plus']} of {s['cohort_n']} new games hold 1,000+ ({r:.0%}), "
                               f"pulled {s['pulled_utc']}")
    return out


def day(s):
    return datetime.fromisoformat(s[:10]).date()


def cohort_days(stats):
    # "created in the last N days" -> N
    try:
        return int(stats["cohort_label"].split("last ")[1].split(" ")[0])
    except (IndexError, ValueError):
        return 120


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("profile")
    ap.add_argument("--market", help="market_scan JSON for the idea's activity / format")
    ap.add_argument("--theme-market", help="market_scan JSON for the theme on its own, when it differs")
    ap.add_argument("--out")
    a = ap.parse_args()
    prof = json.load(open(a.profile, encoding="utf-8"))
    given = prof.get("traits", {})
    auto = auto_market(a.market, a.theme_market)

    errors, rows = [], []
    for t in given:
        if t not in TRAITS:
            errors.append(f"unknown trait '{t}' (known: {', '.join(TRAITS)})")
    for t, (w, group, label) in TRAITS.items():
        g = given.get(t)
        auto_ans, auto_ev = auto.get(t, (None, None))
        if g:
            ans, ev = g.get("answer"), list(g.get("evidence", []))
            if auto_ans and auto_ans != ans:
                ev.append(f"(automatic answer was '{auto_ans}': {auto_ev}; overridden by hand)")
        elif auto_ans:
            ans, ev = auto_ans, [auto_ev]
        else:
            errors.append(f"trait '{t}' is not answered")
            continue
        if ans not in ANSWERS:
            errors.append(f"{t}: answer must be yes, no or bad, got {ans!r}")
            continue
        if ans == "yes" and not ev:
            errors.append(f"{t}: a 'yes' needs at least one evidence item")
        rows.append((t, w, group, label, ans, ev, g.get("why", "") if g else "automatic, from the market scan"))
    if errors:
        print("REFUSED:\n- " + "\n- ".join(errors), file=sys.stderr)
        sys.exit(1)

    good = sum(r[1] for r in rows if r[4] == "yes")
    bad = sum(r[1] for r in rows if r[4] == "bad")
    pct = max(0, good - bad)
    out = [f"# Success profile: {prof.get('idea', '?')}", "",
           f"**Matches {pct}% of the success profile** ({good} points of good traits, minus {bad} for bad ones). "
           "100% = every good trait and nothing bad. This is a match to what today's hits share, not yet a "
           "chance of success.", ""]
    missing = [r for r in rows if r[4] != "yes"]
    if missing:
        out += ["**What it's missing, biggest first:**"]
        for t, w, group, label, ans, ev, why in sorted(missing, key=lambda r: (r[4] != "bad", -r[1])):
            # fixing a bad trait removes its penalty AND adds its weight
            cost = w * (2 if ans == "bad" else 1)
            out.append(f"- {MARK[ans]} **{label}** (+{cost} if fixed)"
                       + (f": {why}" if why else ""))
        out.append("")
    out += ["| Group | Trait | Weight | Answer | Evidence |", "|---|---|---:|---|---|"]
    for t, w, group, label, ans, ev, why in rows:
        out.append(f"| {group} | {label} | {w} | {MARK[ans]} | {'; '.join(ev) or '-'} |")
    text = "\n".join(out)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
