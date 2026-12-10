"""Turn a game-feasibility scoring file into the scorecard: weighted total, caps, verdict.

    python score.py audit.json            # prints the scorecard markdown
    python score.py audit.json --out scorecard.md

The scoring is done by judgement, in audit.json; this script only does the arithmetic and refuses the
known ways a score gets inflated, so two audits of the same idea land in the same place:
- every dimension in references/rubric.md must be scored (a missing one is an error, not a free pass);
- a score of 6 or more needs at least one evidence item (enthusiasm is not evidence);
- caps are applied after the weighted sum, and the lowest triggered cap wins;
- the "after changes" total is printed separately and labelled a forecast. Each change names the dimensions
  it moves and the score it moves each to, and can lower one too (bots add a hard system, so scope drops).
  Where several changes move one dimension, the biggest raise and the biggest drop both count. A change can
  lift a cap with "lifts_caps", but only a cap that is actually set.

A COMBINATION (breakout) idea plugs a proven fantasy from one niche into a proven loop from another, where no
game has combined them yet (Snipe For Animals = the Throw Food For Animals loop + the sniper fantasy, 122K
playing at 18 days). There is no cohort of the exact idea, and absence of a cohort is not evidence against it.
Declare it with "kind": "combination" and a "combination" block, and the script holds it to its own evidence:
- the loop and the fantasy each need live evidence, the fit needs a reason, "untried" needs the scan that
  looked for the pair, and "family" needs the re-skin vs mutation rates (mutations.py);
- a NATIVE fit (the fantasy IS the loop's core verb or payoff: sniping = distance in a distance loop) refuses
  the copy_without_twist cap, because a native combination is not a copy;
- a DECORATIVE fit (only the reward or theme changes: Throw Food For Clowns) is printed as a re-skin, not a
  breakout, and gets no protection;
- the scorecard prints the breakout base rate from "family", so a combination is never pitched as a sure thing.

  "kind": "combination",
  "combination": {
    "loop": {"name": "throw X for Y: distance = rarity, collect, pen earns", "evidence": ["Throw Food For Animals 119,269"]},
    "fantasy": {"name": "sniping", "evidence": ["Sniper Arena 6,608; Grapple Sniper Arena 4,343"]},
    "fit": "native", "fit_why": "the loop pays for distance; a sniper is the distance fantasy",
    "untried": {"evidence": ["scan 'snipe animals', 'sniper animals', ...: no game combines them"]},
    "family": {"evidence": ["mutations 10/74 at 1,000, 5/74 at 10,000; re-skins 5/27, 0/27 (mutations.py)"]}
  },

audit.json:
{
  "idea": "Illegal Chess",
  "scores": {"demand": {"score": 6, "evidence": ["CHESS! 1,240 playing (API 2026-10-31)"], "why": "..."}, ...},
  "caps": ["needs_two_humans"],
  "changes": [{"change": "Bot opponent fills every seat instantly", "moves": {"cold_start": 6, "scope": 5},
               "lifts_caps": ["needs_two_humans"], "cost": "M"}]
}
"""
import argparse
import json
import sys

# weight per dimension, sum 100. Order = report order. Kept in step with references/rubric.md.
WEIGHTS = {
    "demand": 10,
    "room": 12,
    "first_minutes": 15,
    "return_hook": 12,
    "cold_start": 10,
    "depth": 10,
    "scope": 8,
    "discovery": 8,
    "money": 7,
    "risk": 8,
}
LABELS = {
    "demand": "Demand: a proven audience for the activity",
    "room": "Room: competitors and the copy base rate",
    "first_minutes": "First 2 minutes: fun and a win, no prior knowledge",
    "return_hook": "Day-2 hook, shown in session 1",
    "cold_start": "Cold start: playable with 1-5 people online",
    "depth": "Depth: minute 10 to 30, and replay",
    "scope": "Scope vs build budget",
    "discovery": "Discovery: thumbnail, title, one clear verb",
    "money": "Monetisation fit",
    "risk": "Risk: Roblox rules, age rating, IP, tech traps",
}
# hard fails: the total cannot go above this, whatever the dimensions add up to
CAPS = {
    "needs_two_humans": (45, "Can't be played at all without 2+ real people online, and no bots or solo mode"),
    "no_early_win": (55, "A new player can't succeed at anything in the first 60 seconds"),
    "needs_prior_skill": (55, "The core needs knowledge most players don't have, with no way around it"),
    "no_return_hook": (60, "Nothing brings a player back tomorrow"),
    "copy_without_twist": (50, "A copy of a hit whose copies have failed, with nothing the copies lacked"),
    "rules_risk": (30, "The core breaks Roblox rules or needs an 18+ / Restricted rating"),
}
FITS = {
    "native": "the fantasy IS the loop's core verb or payoff. A real mutation: the kind that produced every 10K+ game "
              "in the for-animals family",
    "decorative": "only the reward or theme changes. That is a RE-SKIN, not a breakout: score room by the re-skin rate",
    "clash": "the fantasy fights the loop (a slow fantasy in a fast loop, a skill fantasy in an idle loop). Expect "
             "neither audience to like it",
}
VERDICTS = [(85, "STRONG"), (70, "GOOD"), (55, "VIABLE, WITH RISKS"), (40, "WEAK"), (0, "BAD")]
MEANING = {
    "STRONG": "Build it. Rare: every high score here is backed by live numbers or measured lessons.",
    "GOOD": "Worth building. Fix the low dimensions in the plan before any content.",
    "VIABLE, WITH RISKS": "Only build it with the changes below. As it stands it most likely underperforms.",
    "WEAK": "Don't build it as it stands. The changes below would have to land first.",
    "BAD": "Don't build it. It fails on the basics, not the details.",
}


def verdict(total):
    return next(v for floor, v in VERDICTS if total >= floor)


def total_of(scores, caps):
    raw = sum(WEIGHTS[d] * scores[d] / 10 for d in WEIGHTS)
    limit = min((CAPS[c][0] for c in caps), default=100)
    return round(raw, 1), round(min(raw, limit), 1), limit


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("audit")
    ap.add_argument("--out")
    a = ap.parse_args()
    with open(a.audit, encoding="utf-8") as f:
        audit = json.load(f)

    errors = []
    s = audit.get("scores", {})
    for d in WEIGHTS:
        if d not in s:
            errors.append(f"dimension '{d}' is not scored")
            continue
        v = s[d].get("score")
        if not isinstance(v, (int, float)) or not 0 <= v <= 10:
            errors.append(f"{d}: score must be 0-10, got {v!r}")
        elif v >= 6 and not s[d].get("evidence"):
            errors.append(f"{d}: a score of {v} needs at least one evidence item")
    for d in s:
        if d not in WEIGHTS:
            errors.append(f"unknown dimension '{d}' (known: {', '.join(WEIGHTS)})")
    caps = audit.get("caps", [])
    for c in caps:
        if c not in CAPS:
            errors.append(f"unknown cap '{c}' (known: {', '.join(CAPS)})")
    up, down, lifted = {}, {}, set()
    for ch in audit.get("changes", []):
        name = ch.get("change", "?")
        for d, v in ch.get("moves", {}).items():
            if d not in WEIGHTS:
                errors.append(f"change '{name}' moves unknown dimension '{d}'")
            elif not isinstance(v, (int, float)) or not 0 <= v <= 10:
                errors.append(f"change '{name}': {d} must move to 0-10, got {v!r}")
            elif d in s:
                cur_d = s[d]["score"]
                if v > cur_d:
                    up[d] = max(up.get(d, cur_d), v)
                elif v < cur_d:
                    down[d] = min(down.get(d, cur_d), v)
        for c in ch.get("lifts_caps", []):
            if c not in caps:
                errors.append(f"change '{name}' lifts cap '{c}', which isn't set")
            lifted.add(c)
    kind = audit.get("kind", "idea")
    combo = audit.get("combination") or {}
    if kind not in ("idea", "combination"):
        errors.append(f"kind must be 'idea' or 'combination', got {kind!r}")
    if kind == "combination":
        for part in ("loop", "fantasy", "untried", "family"):
            if not (combo.get(part) or {}).get("evidence"):
                errors.append(f"combination: '{part}' needs evidence (a combination is judged by its parents, "
                              "the scan that found no game combining them, and the family's mutation rates)")
        if combo.get("fit") not in FITS:
            errors.append(f"combination: fit must be one of {', '.join(FITS)}, got {combo.get('fit')!r}")
        elif not combo.get("fit_why"):
            errors.append("combination: say in fit_why why the fantasy fits (or doesn't fit) the loop's verb")
        if combo.get("fit") == "native" and "copy_without_twist" in caps:
            errors.append("combination: a native, untried combination is not a copy; remove the copy_without_twist "
                          "cap (score the room dimension instead)")
    elif combo:
        errors.append("a 'combination' block needs \"kind\": \"combination\"")
    if errors:
        print("REFUSED:\n- " + "\n- ".join(errors), file=sys.stderr)
        sys.exit(1)

    cur = {d: s[d]["score"] for d in WEIGHTS}
    after = {d: max(0, min(10, up.get(d, cur[d]) + down.get(d, cur[d]) - cur[d])) for d in WEIGHTS}
    raw, total, limit = total_of(cur, caps)
    caps_after = [c for c in caps if c not in lifted]
    raw2, total2, limit2 = total_of(after, caps_after)
    v = verdict(total)

    out = [f"# Feasibility: {audit.get('idea', '?')}", "",
           f"**{total:g}/100: {v}.** {MEANING[v]}", ""]
    if kind == "combination":
        fit = combo["fit"]
        out += ["## Breakout check (a combination nobody has made yet)", "",
                f"- **Loop:** {combo['loop'].get('name', '?')}. " + "; ".join(combo["loop"]["evidence"]),
                f"- **Fantasy:** {combo['fantasy'].get('name', '?')}. " + "; ".join(combo["fantasy"]["evidence"]),
                f"- **Fit: {fit.upper()}**: {combo['fit_why']}. ({FITS[fit]}.)",
                "- **Untried:** " + "; ".join(combo["untried"]["evidence"]),
                "- **Base rate:** " + "; ".join(combo["family"]["evidence"])
                + ". Most mutations still fail; a native fit raises the odds, it doesn't make them good.", ""]
        if fit != "native":
            out += [f"**Not a breakout as designed** (fit is {fit}). Find a fantasy that is the loop's verb, or "
                    "score it as a re-skin.", ""]
    if caps:
        if limit < raw:
            out.append(f"**Capped at {limit}**: the dimensions alone add up to {raw:g}. Fatal flaws found:")
        else:
            out.append(f"The dimensions add up to {raw:g}, already under every cap. Fatal flaws found as well:")
        out += [f"- **{CAPS[c][1]}** (cap {CAPS[c][0]})" for c in caps]
        out.append("")
    out += ["| Dimension | Weight | Score | Points | After changes |", "|---|---:|---:|---:|---:|"]
    for d in WEIGHTS:
        pts = WEIGHTS[d] * cur[d] / 10
        moved = f"**{after[d]:g}**" if after[d] != cur[d] else f"{after[d]:g}"
        out.append(f"| {LABELS[d]} | {WEIGHTS[d]} | {cur[d]:g} | {pts:g} | {moved} |")
    out += ["", f"**After the changes (forecast, not measured): {total2:g}/100, {verdict(total2)}.**"]
    if caps_after:
        held = f", which holds it down from {raw2:g}" if limit2 < raw2 else ""
        out.append("Caps still applying: " + "; ".join(CAPS[c][1] for c in caps_after) + f" (cap {limit2}{held}).")
    if audit.get("changes"):
        out += ["", "| Change | Moves | Cost |", "|---|---|---|"]
        for ch in audit["changes"]:
            mv = ", ".join(f"{d} {cur[d]:g}->{n:g}" for d, n in ch.get("moves", {}).items())
            if ch.get("lifts_caps"):
                mv += (", " if mv else "") + "lifts " + ", ".join(ch["lifts_caps"])
            out.append(f"| {ch['change']} | {mv} | {ch.get('cost', '?')} |")
    text = "\n".join(out)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
