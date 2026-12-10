#!/usr/bin/env python3
"""Pace a FRESH player through the game headlessly and find the walls.

    pace_sim.py --dir <game>                 every strategy, report + gate
    pace_sim.py --dir <game> --runs 400      more trials
    pace_sim.py --dir <game> --strategy casual
    pace_sim.py --dir <game> --with-purchases   the economy guard (stage 4)
    pace_sim.py --dir <game> --inflation        7 days: does income outrun every sink?

Tizzy's progression wall sat at minute 5-10 and he found it live, after a week
of 6-8% D1. This finds it before a player ever does. It is not a balance tool
on its own: it tells you WHEN each milestone lands for a fresh player, next to
the minute design/liveops.json says it should, and where the gaps are.

How it works:
  1. every Luau config module named in liveops.json pacing.config is read
     THROUGH LUNE (config_dump.luau), so the model sees the numbers the game
     ships - never a JSON copy that can drift (one game's battle sim read a
     6-zone game.json for weeks after the game grew to 60 zones);
  2. the game's own model (pacing.model, a Python file) plays one fresh player:
         STRATEGIES = {"optimal": {...}, "casual": {...}}
         def run(cfg, rng, strategy, horizon_s) -> list[(seconds, "Funnel.Key")]
     onboarding milestones use the funnel name "Onboarding";
  3. median / p10 / p90 per milestone over N runs, per strategy;
  4. the GATE, on pacing.gate_strategy:
       LATE    a milestone's median is later than target x late_factor
       WALL    a gap between consecutive milestones over wall_gap_min, or over
               early_gap_min inside the first early_window_min minutes
       MISSING a targeted milestone reached in under half the runs
Writes liveops/pace_report.md and liveops/pace_report.json. Exit 1 on a failed gate.

--with-purchases (stage 4, the "fried economy" lesson as a gate): re-runs the
model with each product in design/liveops.json shop bought at the first chance
(the model's run() takes owned=frozenset of product keys), and with every
cheapest bundle of 3 products. It FAILS when one product moves any milestone
earlier by more than shop.guard.max_shift_pct (a bundle: max_bundle_shift_pct),
ignoring shifts under min_shift_min minutes (noise on tiny early steps), and
when a product the model does not model (its PRODUCTS dict) has no
"guard": "exempt: <reason>" - an unmodelled product is unproven, not safe.
A product that SELLS speed (an XP pass) may carry its own reviewed limit,
"guard": {"max_shift_pct": N, "why": "<who agreed, when>"}; the guard never
sets one itself.
Writes liveops/purchase_report.md and .json. It reports; prices and products
stay the developer's call.

The model is only as good as its agreement with a real fresh-profile playtest:
the stage exit compares one human run's funnel timestamps to these medians
(+-30%). When they disagree, the MODEL is wrong - fix it before trusting it.
"""
from __future__ import annotations

import argparse
import importlib.util
import inspect
import itertools
import json
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liveops  # noqa: E402
import shop  # noqa: E402


def load_model(game: Path, rel: str):
    path = game / rel
    spec = importlib.util.spec_from_file_location("pace_model", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(mod)
    for need in ("STRATEGIES", "run"):
        if not hasattr(mod, need):
            sys.exit(f"{rel} must define {need} (see references/pacing.md)")
    return mod


def targets(game: Path, c: dict) -> dict[str, float]:
    """milestone id -> target minute, from the contract."""
    t: dict[str, float] = {}
    for s in c["onboarding"]["steps"]:
        if isinstance(s.get("target_s"), (int, float)):
            t[f"Onboarding.{s['key']}"] = s["target_s"] / 60
    cache: dict = {}
    for f in c["funnels"]:
        for s in liveops.funnel_steps(game, f, cache):
            if isinstance(s.get("target_min"), (int, float)):
                t[f"{f['name']}.{s['key']}"] = float(s["target_min"])
    return t


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def simulate(model, cfg, strategy: str, runs: int, seed: int, horizon_s: float, owned=frozenset()):
    rng = random.Random(seed)
    hits: dict[str, list[float]] = {}
    order: dict[str, list[int]] = {}
    kw = {"owned": frozenset(owned)} if owned else {}
    for _ in range(runs):
        seen = set()
        for i, (sec, mid) in enumerate(model.run(cfg, rng, strategy, horizon_s, **kw)):
            if mid in seen or sec > horizon_s:
                continue
            seen.add(mid)
            hits.setdefault(mid, []).append(sec / 60)
            order.setdefault(mid, []).append(i)
    rows = []
    for mid, mins in hits.items():
        rows.append({"id": mid, "reached": len(mins) / runs, "median": statistics.median(mins),
                     "p10": pct(mins, 0.1), "p90": pct(mins, 0.9),
                     "rank": statistics.median(order[mid])})
    rows.sort(key=lambda r: (r["median"], r["rank"]))
    return rows


def judge(rows, tg: dict[str, float], pc: dict) -> list[str]:
    problems = []
    by = {r["id"]: r for r in rows}
    for mid, t in tg.items():
        r = by.get(mid)
        if r is None or r["reached"] < 0.5:
            reached = 0 if r is None else r["reached"]
            if t <= pc["horizon_min"]:
                problems.append(f"MISSING {mid}: target {t:.1f} min, reached in {reached:.0%} of runs")
            continue
        if r["median"] > max(t * pc["late_factor"], t + 0.5):
            problems.append(f"LATE    {mid}: median {r['median']:.1f} min vs target {t:.1f} "
                            f"(x{r['median'] / t if t else float('inf'):.1f})")
    prev = None
    for r in rows:
        if r["reached"] < 0.5:
            continue
        if prev is not None:
            gap = r["median"] - prev["median"]
            limit = pc["early_gap_min"] if r["median"] <= pc["early_window_min"] else pc["wall_gap_min"]
            if gap > limit:
                problems.append(f"WALL    {gap:.1f} min with nothing new between {prev['id']} "
                                f"({prev['median']:.1f}) and {r['id']} ({r['median']:.1f}); limit {limit} min")
        prev = r
    return problems


def shifts(base, buy, horizon_min: float) -> list[dict]:
    """How much earlier each milestone lands with the purchase (median minutes).
    A milestone the base player misses inside the horizon counts as reached at
    the horizon, so a purchase that unlocks it shows as a shift too."""
    b = {r["id"]: r for r in base}
    out = []
    for r in buy:
        if r["reached"] < 0.5:
            continue
        br = b.get(r["id"])
        before = br["median"] if br and br["reached"] >= 0.5 else horizon_min
        gain = before - r["median"]
        out.append({"id": r["id"], "before": before, "after": r["median"], "gain_min": gain,
                    "gain_pct": 100 * gain / before if before > 0 else 0.0,
                    "unlocked": not (br and br["reached"] >= 0.5)})
    return sorted(out, key=lambda x: -x["gain_pct"])


def cheapest_bundles(prices: dict[str, int], size: int = 3, cap: int = 6) -> list[tuple[str, ...]]:
    """Every bundle of `size` distinct products at the lowest total price (ties kept)."""
    combos = list(itertools.combinations(sorted(prices), size))
    if not combos:
        return []
    low = min(sum(prices[k] for k in cb) for cb in combos)
    return [cb for cb in combos if sum(prices[k] for k in cb) == low][:cap]


def guard(game: Path, c: dict, model, cfg, runs: int, seed: int, horizon_s: float) -> int:
    sh = c.get("shop")
    if not isinstance(sh, dict):
        sys.exit("--with-purchases needs a shop section in design/liveops.json (stage 4)")
    if "owned" not in inspect.signature(model.run).parameters:
        sys.exit(f"{c['pacing']['model']}: run() must take owned=frozenset() (references/pacing.md)")
    errs, _ = shop.validate(game, c, liveops.dump_luau_config)
    if errs:
        liveops.report("shop contract", errs)
        return 1
    g = sh["guard"]
    min_gain = g.get("min_shift_min", 1)
    prices = shop.prices(game, c, liveops.dump_luau_config)
    decl = {p["key"]: p for p in sh["products"]}
    modelled = getattr(model, "PRODUCTS", {})
    problems: list[str] = []
    notes: list[str] = []
    for k, p in decl.items():
        if isinstance(p.get("guard"), dict):
            notes.append(f"{k}: reviewed limit {p['guard']['max_shift_pct']}% ({p['guard']['why']})")
        if k not in modelled:
            ex = str(p.get("guard", ""))
            if ex.startswith("exempt:"):
                notes.append(f"{k}: not modelled, exempt ({ex[7:].strip()})")
            else:
                problems.append(f"UNMODELLED {k}: the pace model's PRODUCTS does not cover it, so the "
                                "guard cannot vouch for it (model it, or 'guard': 'exempt: <reason>')")
    keys = [k for k in decl if k in modelled]
    bundles = cheapest_bundles({k: prices[k] for k in keys})
    hz = horizon_s / 60
    t0 = time.time()
    md = [f"# Economy guard: {c['game']}", "",
          f"Each product bought at the first chance, {runs} fresh players per strategy, horizon "
          f"{c['pacing']['horizon_min']} min. Fails when one product moves a milestone earlier by more "
          f"than {g['max_shift_pct']}% (a cheapest bundle of 3: {g['max_bundle_shift_pct']}%), ignoring "
          f"shifts under {min_gain} min. Prices read from {sh['config']}.", "",
          "| product | price | what the model does with it |", "|---|---|---|"]
    for k in decl:
        md.append(f"| {k} | {prices.get(k, '?')} R$ | {modelled.get(k, '**not modelled**')} |")
    md.append("")
    out = {"runs": runs, "seed": seed, "strategies": {}}
    for st in g.get("strategies") or [c["pacing"]["gate_strategy"]]:
        base = simulate(model, cfg, st, runs, seed, horizon_s)
        print(f"\n== {st}: the milestone each purchase moves most (median minute before -> after)")
        md += [f"## {st}", "", "| bought | price | milestone moved most | before | after | earlier by | limit | |",
               "|---|---|---|---|---|---|---|---|"]
        out["strategies"][st] = {}
        for owned in [(k,) for k in keys] + bundles:
            rows = simulate(model, cfg, st, runs, seed, horizon_s, owned=frozenset(owned))
            sf = [x for x in shifts(base, rows, hz) if x["gain_min"] >= min_gain]
            limit = g["max_shift_pct"] if len(owned) == 1 else g["max_bundle_shift_pct"]
            pg = decl[owned[0]].get("guard") if len(owned) == 1 else None
            if isinstance(pg, dict):  # a per-product limit the developer reviewed (it says why)
                limit = pg["max_shift_pct"]
            name = " + ".join(owned)
            price = sum(prices[k] for k in owned)
            bad = [x for x in sf if x["gain_pct"] > limit]
            w = sf[0] if sf else None
            flag = "FAIL" if bad else ""
            out["strategies"][st][name] = {"price": price, "shifts": sf[:12], "fail": bool(bad)}
            if w:
                print(f"   {name:<34} {price:>5} R$  {w['id']:<28} {w['before']:6.1f} -> {w['after']:6.1f}"
                      f"  ({w['gain_pct']:4.0f}% earlier, limit {limit}%)  {flag}")
                md.append(f"| {name} | {price} R$ | {w['id']}{' (unlocked)' if w['unlocked'] else ''} | "
                          f"{w['before']:.1f} | {w['after']:.1f} | {w['gain_pct']:.0f}% | {limit}% | {flag} |")
            else:
                print(f"   {name:<34} {price:>5} R$  no milestone more than {min_gain} min earlier")
                md.append(f"| {name} | {price} R$ | none | | | 0% | {limit}% | |")
            for x in bad:
                problems.append(f"SHIFT   [{st}] {name} ({price} R$): {x['id']} {x['before']:.1f} -> "
                                f"{x['after']:.1f} min, {x['gain_pct']:.0f}% earlier (limit {limit}%)")
        md.append("")
    for n in notes:
        print(f"   - {n}")
    for pr in problems:
        print(f"   ! {pr}")
    md += (["**Problems:**", ""] + [f"- {x}" for x in problems] if problems else ["No problems."]) + [""]
    md += [f"_Generated {time.strftime('%Y-%m-%d %H:%M')} in {time.time() - t0:.1f} s. A shift is the "
           "median minute without the purchase minus the median with it. The guard reports; a price, "
           "a pass or a product changes only on the developer's say-so._"]
    rep = game / "liveops"
    rep.mkdir(exist_ok=True)
    liveops.write_lf(rep / "purchase_report.md", "\n".join(md) + "\n")
    out["problems"] = problems
    liveops.write_lf(rep / "purchase_report.json", json.dumps(out, indent=1) + "\n")
    print(f"\nwrote liveops/purchase_report.md  ({time.time() - t0:.1f} s)")
    print("economy guard:", "GREEN" if not problems else "RED")
    return 0 if not problems else 1


def inflation_verdict(days: list[dict], from_day: int = 3) -> list[str]:
    """days: [{"day", "earned", "spent", "balance", "next_sink"}] (cumulative balance at
    the day's end, next_sink = cost of the cheapest thing still worth buying, None when
    nothing is left). Income that never runs out = from `from_day` on, the balance grows
    by more than the next sink costs in one day, or there is no sink left at all."""
    out = []
    for prev, d in zip(days, days[1:]):
        if d["day"] < from_day:
            continue
        growth = d["balance"] - prev["balance"]
        if d["next_sink"] is None and d["earned"] > 0:
            out.append(f"NO SINK  day {d['day']}: earned {d['earned']:.4g}, nothing left to buy")
        elif d["next_sink"] is not None and growth > d["next_sink"]:
            out.append(f"INFLATION day {d['day']}: balance grew {growth:.4g} in a day, more than the "
                       f"next sink ({d['next_sink']:.4g}); the player has nothing worth buying")
    return out


def inflation(game: Path, c: dict, model, cfg, seed: int) -> int:
    """Seven simulated days of play: does income outrun every sink?"""
    if not hasattr(model, "ledger"):
        print(f"{c['pacing']['model']} has no ledger(): the inflation check cannot run "
              "(references/pacing.md, Inflation). Unproven is not safe.")
        print("inflation check: RED")
        return 1
    pc = c["pacing"]
    per_day = pc.get("play_min_per_day", 30) * 60
    ndays = pc.get("inflation_days", 7)
    st = pc["gate_strategy"]
    rng = random.Random(seed)
    led = model.ledger(cfg, rng, st, ndays * per_day)
    days = []
    for n in range(1, ndays + 1):
        upto = [r for r in led if r[0] <= n * per_day]
        if not upto:
            continue
        t, earned, spent, next_sink = upto[-1]
        pe = days[-1]["earned_total"] if days else 0.0
        ps = days[-1]["spent_total"] if days else 0.0
        days.append({"day": n, "earned": earned - pe, "spent": spent - ps, "balance": earned - spent,
                     "next_sink": next_sink, "earned_total": earned, "spent_total": spent})
    problems = inflation_verdict(days)
    md = [f"# Inflation check: {c['game']}", "",
          f"Strategy {st}, {pc.get('play_min_per_day', 30)} min of play per day, {ndays} days. FAIL when, "
          "from day 3, the balance grows faster in a day than the next sink costs, or nothing is left to buy.", "",
          "| day | earned | spent | balance | next sink |", "|---|---|---|---|---|"]
    for d in days:
        ns = "none" if d["next_sink"] is None else f"{d['next_sink']:.4g}"
        md.append(f"| {d['day']} | {d['earned']:.4g} | {d['spent']:.4g} | {d['balance']:.4g} | {ns} |")
        print(f"   day {d['day']}: earned {d['earned']:.4g}  spent {d['spent']:.4g}  balance "
              f"{d['balance']:.4g}  next sink {ns}")
    md += [""] + (["**Problems:**", ""] + [f"- {x}" for x in problems] if problems else ["No problems."]) + [""]
    for x in problems:
        print(f"   ! {x}")
    rep = game / "liveops"
    rep.mkdir(exist_ok=True)
    liveops.write_lf(rep / "inflation_report.md", "\n".join(md) + "\n")
    print("inflation check:", "GREEN" if not problems else "RED")
    return 0 if not problems else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--runs", type=int)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--strategy")
    ap.add_argument("--with-purchases", action="store_true", help="run the economy guard (stage 4)")
    ap.add_argument("--inflation", action="store_true", help="7-day income vs sinks check (stage 4)")
    a = ap.parse_args()
    game = Path(a.dir).expanduser().resolve()
    c = liveops.load(game)
    pc = c["pacing"]
    runs = a.runs or pc["runs"]
    t0 = time.time()

    cfg = {}
    for rel in pc["config"]:
        cfg[Path(rel).stem] = liveops.dump_luau_config(game, rel)
    model = load_model(game, pc["model"])
    if a.inflation:
        return inflation(game, c, model, cfg, a.seed)
    if a.with_purchases:
        return guard(game, c, model, cfg, runs, a.seed, pc["horizon_min"] * 60)
    tg = targets(game, c)
    strategies = [a.strategy] if a.strategy else pc["strategies"]
    horizon_s = pc["horizon_min"] * 60

    out = {"runs": runs, "seed": a.seed, "config": pc["config"], "strategies": {}}
    md = [f"# Pace report: {c['game']}", "",
          f"{runs} simulated fresh players per strategy, horizon {pc['horizon_min']} min, "
          f"config read live from {', '.join(pc['config'])}. Model: `{pc['model']}`.", ""]
    gate_ok = True
    for st in strategies:
        if st not in model.STRATEGIES:
            sys.exit(f"strategy {st} is not in the model's STRATEGIES")
        rows = simulate(model, cfg, st, runs, a.seed, horizon_s)
        problems = judge(rows, tg, pc)
        gated = st == pc["gate_strategy"]
        if gated and problems:
            gate_ok = False
        out["strategies"][st] = {"rows": rows, "problems": problems}
        print(f"\n== {st}{'  (GATE)' if gated else ''}: {model.STRATEGIES[st].get('about', '')}")
        md += [f"## {st}{' (gate)' if gated else ''}", "", model.STRATEGIES[st].get("about", ""), "",
               "| milestone | median min | p10 | p90 | reached | target | |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            t = tg.get(r["id"])
            flag = ""
            if t is not None and r["median"] > max(t * pc["late_factor"], t + 0.5):
                flag = "LATE"
            tt = f"{t:.1f}" if t is not None else ""
            print(f"   {r['id']:<34} {r['median']:6.1f} min  (p10 {r['p10']:5.1f}, p90 {r['p90']:6.1f})"
                  f"  {r['reached']:4.0%}  {('target ' + tt) if tt else '':<13} {flag}")
            md.append(f"| {r['id']} | {r['median']:.1f} | {r['p10']:.1f} | {r['p90']:.1f} | "
                      f"{r['reached']:.0%} | {tt} | {flag} |")
        md.append("")
        for p in problems:
            print(f"   ! {p}")
        md += (["**Problems:**", ""] + [f"- {p}" for p in problems] if problems else ["No problems."]) + [""]

    md.append(f"_Generated {time.strftime('%Y-%m-%d %H:%M')} in {time.time() - t0:.1f} s. "
              "Agreement with a real fresh-profile run is the exit check: if a human's funnel "
              "timestamps land outside +-30% of these medians, fix the model first._")
    rep = game / "liveops"
    rep.mkdir(exist_ok=True)
    liveops.write_lf(rep / "pace_report.md", "\n".join(md) + "\n")
    liveops.write_lf(rep / "pace_report.json", json.dumps(out, indent=1) + "\n")
    print(f"\nwrote liveops/pace_report.md  ({time.time() - t0:.1f} s)")
    print("pace gate:", "GREEN" if gate_ok else "RED")
    return 0 if gate_ok else 1


if __name__ == "__main__":
    sys.exit(main())
