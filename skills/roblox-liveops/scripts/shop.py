"""roblox-liveops stage 4: the shop section of design/liveops.json.

Imported by liveops.py (validate / check) and pace_sim.py (--with-purchases).

What it enforces, headless:
  * every product the game sells (read from its Luau config THROUGH LUNE, so the
    price checked is the price shipped) is declared in the contract, and nothing
    is declared that the game does not sell: an unreviewed product cannot ship;
  * banned tiers: cash packs (a product granting a soft currency) are banned by
    default, as the video says ("no cash packs");
  * paid random items (Roblox policy, create.roblox.com/docs/production/
    monetization/paid-random-items): anything random bought directly or
    indirectly with Robux, INCLUDING with a currency that Robux buys, and the
    "probability modifier" kind (luck boosts, pity, enhanced resource drops)
    needs an odds table summing to exactly 100%, an ArePaidRandomItemsRestricted
    treatment, and the PolicyService call in the game's code;
  * every currency a product grants is a PAID currency, and the contract must
    say what each paid currency buys: deterministic, or a declared random product;
  * scarce (limited-stock) items: a real stock, never restocked, and the shop
    shows the true count (Roblox: no false scarcity);
  * no pressure wording in product names or descriptions.

A product whose policy question is not settled carries `"policy": "open: <the
question>"`. Its random-item wiring gaps become HOLDs: printed on every check,
and `liveops.py check --release` fails while any HOLD stands. The odds table is
never optional.
"""
from __future__ import annotations

import re
from pathlib import Path

TIERS = {"entry", "consumable", "pass", "scarce", "random"}
BAN_CATEGORIES = {"cash_pack", "scarce", "random"}
TREATMENTS = {"free_path", "fixed_order", "direct_purchase", "hide", "block", "remove_user"}
URGENT = re.compile(r"\b(now|hurry|last chance|before it'?s gone|limited time|only \d+ left|act fast|"
                    r"don'?t miss|almost gone|selling out)\b", re.I)
PATH_RE = re.compile(r"^(\w+)\.([\w.]+)$")
LIST_RE = re.compile(r"^(\w+)\.([\w.]+)\[\]\.(\w+)$")


def _walk(node, path: str):
    for seg in path.split("."):
        node = node[seg]
    return node


def config_products(game: Path, sh: dict, read) -> dict[str, dict]:
    """Every product the game's config sells: key -> {key, name, price, id, desc, list, raw}.
    `sh.config` is 'Module.Path' to a table of lists (sh.config_lists, default
    passes + products), each item carrying `key` and `price`."""
    m = PATH_RE.match(sh["config"])
    if not m:
        raise ValueError(f"shop.config '{sh['config']}' must look like Module.Path")
    module, path = m.groups()
    root = _walk(read(game, f"src/shared/Config/{module}.luau"), path)
    out: dict[str, dict] = {}
    for lst in sh.get("config_lists", ["passes", "products"]):
        for item in root.get(lst, []):
            out[str(item.get("key"))] = {"key": item.get("key"), "name": item.get("name", ""),
                                         "price": item.get("price"), "id": item.get("id", 0),
                                         "desc": item.get("desc", ""), "list": lst, "raw": item}
    return out


def odds_table(game: Path, rnd: dict, read) -> tuple[dict[str, float], list[str]]:
    """The random block's outcome -> percent, from a literal `odds` table, from
    config weights (`odds_from` Module.Path[].weight + `label_field`), or from one
    config probability (`chance_from` Module.Path + `labels` [hit, miss]). Config
    sources are read through lune, so the odds shown are the odds shipped."""
    errs: list[str] = []
    if "odds" in rnd:
        odds = rnd["odds"]
        if not isinstance(odds, dict) or not odds:
            return {}, ["odds must be a non-empty {outcome: percent} table"]
        if any(not isinstance(v, (int, float)) or v <= 0 for v in odds.values()):
            errs.append("every outcome needs a percentage > 0 (a 0% outcome is not an outcome)")
        total = sum(v for v in odds.values() if isinstance(v, (int, float)))
        if abs(total - 100) > 0.01:
            errs.append(f"odds sum to {total:g}%, not 100%")
        return {str(k): float(v) for k, v in odds.items()}, errs
    if "odds_from" in rnd:
        m = LIST_RE.match(rnd["odds_from"])
        if not m:
            return {}, [f"odds_from '{rnd['odds_from']}' must look like Module.Path[].weightField"]
        module, path, field = m.groups()
        items = _walk(read(game, f"src/shared/Config/{module}.luau"), path)
        label = rnd.get("label_field", "id")
        weights = {str(it.get(label)): it.get(field) for it in items}
        if not weights or any(not isinstance(w, (int, float)) or w <= 0 for w in weights.values()):
            return {}, [f"{rnd['odds_from']}: every outcome needs a weight > 0"]
        total = sum(weights.values())
        return {k: 100 * w / total for k, w in weights.items()}, errs
    if "chance_from" in rnd:
        # one config probability -> a two-outcome table, labelled [hit, miss]
        m = PATH_RE.match(rnd["chance_from"])
        labels = rnd.get("labels")
        if not m or not (isinstance(labels, list) and len(labels) == 2):
            return {}, ["chance_from needs 'Module.Path' and labels: [hit, miss]"]
        module, path = m.groups()
        p = _walk(read(game, f"src/shared/Config/{module}.luau"), path)
        if not isinstance(p, (int, float)) or not 0 < p < 1:
            return {}, [f"{rnd['chance_from']} must be a probability between 0 and 1"]
        return {labels[0]: 100 * p, labels[1]: 100 * (1 - p)}, errs
    return {}, ["no odds table: a paid random item must show every outcome's % before purchase "
                "(odds, odds_from config weights, or chance_from a config probability)"]


def validate(game: Path, c: dict, read) -> tuple[list[str], list[str]]:
    """(errors, holds) for c['shop']. `read(game, rel)` loads a Luau config through lune."""
    sh = c.get("shop")
    if not isinstance(sh, dict):
        return [], []
    errs: list[str] = []
    holds: list[str] = []
    for k in ("config", "soft_currencies", "banned", "products", "guard", "paid_currency_sinks"):
        if k not in sh:
            errs.append(f"shop.{k} is missing")
    if errs:
        return errs, holds
    try:
        sold = config_products(game, sh, read)
    except (ValueError, KeyError, TypeError) as e:
        return [f"shop.config: {e}"], holds

    for b in sh["banned"]:
        if b not in BAN_CATEGORIES:
            errs.append(f"shop.banned '{b}' is not one of {sorted(BAN_CATEGORIES)}")
    for cur in sh["soft_currencies"]:
        if cur not in c["currencies"]:
            errs.append(f"shop.soft_currencies '{cur}' is not in currencies")

    declared = {p.get("key"): p for p in sh["products"]}
    if len(declared) != len(sh["products"]):
        errs.append("shop.products has duplicate keys")
    for k in sorted(set(sold) - set(declared)):
        errs.append(f"{sh['config']} sells '{k}' but shop.products does not declare it: "
                    "every product is reviewed in the contract before it ships")
    for k in sorted(set(declared) - set(sold)):
        errs.append(f"shop.products declares '{k}' but {sh['config']} does not sell it")

    paid: set[str] = set()
    for key, p in declared.items():
        where = f"shop.products[{key}]"
        tier = p.get("tier")
        if tier not in TIERS:
            errs.append(f"{where}: tier '{tier}' is not one of {sorted(TIERS)}")
            continue
        if tier in sh["banned"]:
            errs.append(f"{where}: tier '{tier}' is banned in this game")
        cfg = sold.get(key)
        if cfg:
            if not isinstance(cfg["price"], int) or cfg["price"] <= 0:
                errs.append(f"{where}: price in {sh['config']} must be a whole Robux amount > 0")
            for f in ("name", "desc"):
                hit = URGENT.search(str(cfg.get(f) or ""))
                if hit:
                    errs.append(f"{where}: {f} uses pressure wording ('{hit.group(0)}'): "
                                "Roblox bans false urgency, and the audience is young")
        grants = p.get("grants")
        if grants is not None:
            if grants not in c["currencies"]:
                errs.append(f"{where}: grants '{grants}', which is not a declared currency")
            paid.add(grants)
            if grants in sh["soft_currencies"] and "cash_pack" in sh["banned"]:
                errs.append(f"{where}: sells {grants}, a soft currency: a cash pack, banned "
                            "(it skips the economy the pace sim measures)")
        pg = p.get("guard")
        if isinstance(pg, dict):
            if not isinstance(pg.get("max_shift_pct"), (int, float)) or not 0 < pg["max_shift_pct"] < 100 \
                    or not str(pg.get("why", "")).strip():
                errs.append(f"{where}: guard override needs max_shift_pct (0-100) and why (who agreed, when)")
        elif pg is not None and not str(pg).startswith("exempt:"):
            errs.append(f"{where}: guard must be 'exempt: <reason>' or {{max_shift_pct, why}}")
        policy = str(p.get("policy", ""))
        open_q = policy.startswith("open:")
        if policy and not (open_q or policy.startswith("settled:")):
            errs.append(f"{where}: policy must be 'open: <question>' or 'settled: <answer, source>'")
        if open_q:
            holds.append(f"{key}: {policy}")
        rnd = p.get("random")
        if tier == "random" and not isinstance(rnd, dict):
            errs.append(f"{where}: a random product needs a random block (odds, treatment, disclosure)")
        if isinstance(rnd, dict):
            odds, oerr = odds_table(game, rnd, read)
            errs += [f"{where}: {e}" for e in oerr]
            kind = rnd.get("kind")
            if kind not in ("outcome", "probability_modifier"):
                errs.append(f"{where}: random.kind must be 'outcome' (it IS random) or "
                            "'probability_modifier' (it boosts a random outcome)")
            if rnd.get("restricted_treatment") not in TREATMENTS:
                errs.append(f"{where}: random.restricted_treatment must be one of {sorted(TREATMENTS)} "
                            "(what a player with ArePaidRandomItemsRestricted gets)")
            gap = []
            if not rnd.get("disclosure") or str(rnd["disclosure"]).startswith("none"):
                gap.append("odds are not shown before purchase (random.disclosure names where they are)")
            gap += [g for g in random_wiring(game, rnd)]
            for g in gap:
                (holds if open_q else errs).append(f"{key}: {g}")
        if tier == "scarce":
            if not isinstance(p.get("stock"), int) or p["stock"] <= 0:
                errs.append(f"{where}: a scarce item needs a real stock (int > 0)")
            if p.get("restocks") is not False:
                errs.append(f"{where}: a scarce item must never restock (restocks: false)")
            if p.get("shows_true_count") is not True:
                errs.append(f"{where}: the shop must show the true remaining count from the "
                            "server, or none at all (shows_true_count: true)")

    sinks = sh["paid_currency_sinks"]
    for cur in sorted(paid):
        s = str(sinks.get(cur, ""))
        if not (s.startswith("deterministic:") or s.startswith("random:")):
            errs.append(f"shop.paid_currency_sinks.{cur}: Robux buys {cur}, so say what {cur} buys: "
                        "'deterministic: <where>' or 'random: <product key>' (an indirect paid random item)")
        elif s.startswith("random:"):
            rk = s.split(":", 1)[1].strip()
            if not isinstance(declared.get(rk, {}).get("random"), dict):
                errs.append(f"shop.paid_currency_sinks.{cur} names '{rk}', which has no random block")

    g = sh["guard"]
    for k in ("max_shift_pct", "max_bundle_shift_pct"):
        if not isinstance(g.get(k), (int, float)) or not 0 < g[k] < 100:
            errs.append(f"shop.guard.{k} must be a percentage between 0 and 100")
    if not isinstance(g.get("min_shift_min", 1), (int, float)):
        errs.append("shop.guard.min_shift_min must be minutes")
    for st in g.get("strategies", []):
        if st not in c["pacing"]["strategies"]:
            errs.append(f"shop.guard.strategies '{st}' is not a pacing strategy")
    return errs, holds


def random_wiring(game: Path, rnd: dict) -> list[str]:
    """A paid random item needs PolicyService checked per player in the game's code."""
    blob = ""
    for p in sorted((game / "src").rglob("*.luau")):
        blob += p.read_text(encoding="utf-8")
    gaps = []
    if "GetPolicyInfoForPlayerAsync" not in blob or "ArePaidRandomItemsRestricted" not in blob:
        gaps.append("no PolicyService:GetPolicyInfoForPlayerAsync(...).ArePaidRandomItemsRestricted "
                    f"check in src/ (treatment '{rnd.get('restricted_treatment')}' is not wired)")
    return gaps


def prices(game: Path, c: dict, read) -> dict[str, int]:
    sh = c["shop"]
    return {k: v["price"] for k, v in config_products(game, sh, read).items()}


def report_lines(game: Path, c: dict, read) -> list[str]:
    """A readable ladder for the check output and the guard report."""
    sh = c["shop"]
    sold = config_products(game, sh, read)
    order = ["entry", "consumable", "pass", "scarce", "random"]
    rows = sorted(sh["products"], key=lambda p: (order.index(p["tier"]) if p.get("tier") in order else 9,
                                                 sold.get(p["key"], {}).get("price") or 0))
    out = []
    for p in rows:
        s = sold.get(p["key"], {})
        out.append(f"{p.get('tier', '?'):<10} {p['key']:<12} {s.get('price', '?'):>5} R$  {s.get('name', '')}")
        if isinstance(p.get("random"), dict):
            odds, _ = odds_table(game, p["random"], read)
            if odds:
                out.append(f"{'':<10}   odds it {'boosts' if p['random'].get('kind') == 'probability_modifier' else 'pays'}: "
                           + ", ".join(f"{k} {v:.2f}%" for k, v in odds.items()))
    return out
