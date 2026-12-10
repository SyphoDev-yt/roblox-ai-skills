#!/usr/bin/env python3
"""Headless specs for liveops.py, shop.py, pace_sim.py's guard maths and review.py.

    python selftest.py        builds a throwaway fixture game, runs every spec, exit 1 on a failure

The Luau side has its own lune specs (templates/luau/tests); this covers the
Python gates, including the cases they must REFUSE: an odds table that does not
sum to 100%, a cash pack, an unreviewed product, false scarcity, pressure
wording, a trigger that is code, a tutorial state variable nothing provides, a
second unmeasured change. Needs lune on PATH (the gates read Luau config through it).
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import liveops  # noqa: E402
import pace_sim  # noqa: E402
import review  # noqa: E402
import shop  # noqa: E402

CONFIG = """return {
\tZones = { { id = "Zone1" }, { id = "Zone2" } },
\tItems = { kinds = { { id = "A", name = "Apple", find = 3 }, { id = "B", name = "Bean", find = 1 } } },
\tDrop = { chance = 0.25 },
\tMonetization = {
\t\tpasses = { { key = "X2", name = "x2 Speed", price = 199, id = 0, desc = "Double speed." } },
\t\tproducts = {
\t\t\t{ key = "Gems5", name = "5 Gems", price = 49, id = 0 },
\t\t\t{ key = "Gems20", name = "20 Gems", price = 149, id = 0 },
\t\t},
\t},
}
"""

CONTRACT = {
    "game": "Fixture",
    "place": {"live_place_id": 1, "universe_id": 2, "test_place_id": 0, "studio_suffix": "_studio",
              "test_suffix": "_test", "analytics_on_test_place": False},
    "stores": {"Player": "FixturePlayer_v1"},
    "onboarding": {"budget_seconds": 90, "max_steps": 7, "payout_step": "Payout",
                   "steps": [{"key": "Join", "name": "Join", "target_s": 0},
                             {"key": "Payout", "name": "First payout", "target_s": 60},
                             {"key": "Second", "name": "Second thing", "target_s": 120}]},
    "funnels": [{"name": "Wardens", "keys_from": "GameConfig.Zones[].id", "targets_min": {"Zone1": 5}}],
    "currencies": ["Coins", "Gems"],
    "transaction_types": ["Gameplay", "IAP"],
    "custom_events": [],
    "feedback": {"enabled": False, "store": "Player", "mailbox_name": "M", "screen": "S",
                 "scenery_folder": "F", "position": [0, 0, 0], "yaw": 0, "prompt": "p", "min_chars": 3,
                 "max_chars": 300, "cooldown_seconds": 300, "thanks_text": "t", "prompt_hint": "h"},
    "pacing": {"model": "liveops/pace_model.py", "config": ["src/shared/Config/GameConfig.luau"],
               "strategies": ["casual"], "gate_strategy": "casual", "runs": 10, "horizon_min": 30,
               "early_window_min": 15, "early_gap_min": 4, "wall_gap_min": 12, "late_factor": 1.5},
    "tutorials": {"screen": "TutorialCard", "after_step": "Payout", "min_gap_s": 60, "card_seconds": 8,
                  "pause_when": ["busy == true"], "state": {"coins": "coins held", "busy": "in a fight"},
                  "list": [{"key": "Shop", "when": "coins >= 10 and busy == false",
                            "title": "Coins to spend", "body": "Visit the shop."}]},
    "shop": {"config": "GameConfig.Monetization", "soft_currencies": ["Coins"], "banned": ["cash_pack"],
             "paid_currency_sinks": {"Gems": "deterministic: gems buy fixed items"},
             "guard": {"strategies": ["casual"], "max_shift_pct": 25, "max_bundle_shift_pct": 35,
                       "min_shift_min": 1},
             "products": [{"key": "X2", "tier": "pass"},
                          {"key": "Gems5", "tier": "entry", "grants": "Gems"},
                          {"key": "Gems20", "tier": "consumable", "grants": "Gems"}]},
}

WIRED = """local Tutorials = require(x)
Tutorials.start({ state = function(p, d) return { coins = d.coins, busy = false } end })
dataSvc:OnPush(function(p) Tutorials.poke(p) end)
TutorialClient.start({ remote = r })
Analytics.join(p, d, false)
Analytics.onboarding(p, "Payout")
Analytics.onboarding(p, "Second")
Analytics.step(p, "Wardens", z.id)
Analytics.economy(p, "source", "Coins", 1, 1, "Gameplay")
Analytics.economy(p, "sink", "Coins", 1, 1, "Gameplay")
Analytics.economy(p, "source", "Gems", 1, 1, "IAP")
Analytics.economy(p, "sink", "Gems", 1, 1, "Gameplay")
"""

# lune through Aftman needs a pin in the folder it runs from (liveops runs it in the game)
AFTMAN = '[tools]\nlune = "lune-org/lune@0.8.9"\n'

CARD = '{"Name": "TutorialCard", "Children": [{"Name": "TutorialTitle"}, {"Name": "TutorialBody"}, ' \
       '{"Name": "TutorialOkButton"}]}'


def make_game(root: Path, contract=None) -> Path:
    g = root / "game"
    if g.exists():
        shutil.rmtree(g)
    (g / "design").mkdir(parents=True)
    (g / "liveops").mkdir()
    (g / "src/shared/Config").mkdir(parents=True)
    (g / "src/server").mkdir(parents=True)
    (g / "src/ui").mkdir(parents=True)
    (g / "src/shared/Config/GameConfig.luau").write_text(CONFIG, encoding="utf-8")
    (g / "aftman.toml").write_text(AFTMAN, encoding="utf-8")
    (g / "src/server/Wiring.luau").write_text(WIRED, encoding="utf-8")
    (g / "src/ui/TutorialCard.model.json").write_text(CARD, encoding="utf-8")
    (g / "liveops/pace_model.py").write_text("STRATEGIES = {'casual': {}}\n"
                                             "def run(cfg, rng, strategy, horizon_s, owned=frozenset()):\n"
                                             "    return [(0, 'Onboarding.Join')]\n", encoding="utf-8")
    (g / "design/liveops.json").write_text(json.dumps(contract or CONTRACT), encoding="utf-8")
    return g


def errs_for(root: Path, mutate) -> list[str]:
    c = copy.deepcopy(CONTRACT)
    mutate(c)
    g = make_game(root, c)
    return liveops.validate(g, c)


def has(errs: list[str], *words: str) -> bool:
    return any(all(w.lower() in e.lower() for w in words) for e in errs)


# ----------------------------------------------------------------------------- specs

def spec_fixture_contract_is_valid(root):
    g = make_game(root)
    c = liveops.load(g)
    e = liveops.validate(g, c)
    assert not e, e
    assert not liveops.wiring(g, c), liveops.wiring(g, c)


def spec_trigger_compiles_to_conditions(root):
    conds, e = liveops.compile_expr("coins >= 10 and busy != false", {"coins": "", "busy": ""})
    assert not e, e
    assert conds == [{"var": "coins", "op": ">=", "value": 10}, {"var": "busy", "op": "~=", "value": False}]


def spec_trigger_that_is_code_is_refused(root):
    for bad in ("coins >= math.huge", "player.Coins > 1", "coins >= 1 or busy == true", 'name == "x"',
                "coins > true"):
        _, e = liveops.compile_expr(bad, {"coins": "", "busy": "", "name": ""})
        assert e, f"accepted {bad!r}"


def spec_undeclared_trigger_variable_is_refused(root):
    e = errs_for(root, lambda c: c["tutorials"]["list"][0].update(when="gems >= 1"))
    assert has(e, "gems", "not declared"), e


def spec_tutorial_after_step_must_be_onboarding(root):
    e = errs_for(root, lambda c: c["tutorials"].update(after_step="Nope"))
    assert has(e, "after_step"), e


def spec_tutorial_gap_has_a_floor(root):
    e = errs_for(root, lambda c: c["tutorials"].update(min_gap_s=2))
    assert has(e, "min_gap_s"), e


def spec_tutorial_pressure_wording_is_refused(root):
    e = errs_for(root, lambda c: c["tutorials"]["list"][0].update(body="Buy now before it's gone!"))
    assert has(e, "pressure"), e


def spec_tutorial_body_must_fit_the_card(root):
    e = errs_for(root, lambda c: c["tutorials"]["list"][0].update(body="x" * 140))
    assert has(e, "chars"), e


def spec_tutorial_state_nothing_provides_fails_wiring(root):
    c = copy.deepcopy(CONTRACT)
    c["tutorials"]["state"]["level"] = "top level"
    c["tutorials"]["list"].append({"key": "Lv", "when": "level >= 5", "title": "t", "body": "b"})
    g = make_game(root, c)
    e = liveops.wiring(g, c)
    assert has(e, "'level' is never set"), e


def spec_tutorial_card_parts_are_checked(root):
    g = make_game(root)
    (g / "src/ui/TutorialCard.model.json").write_text('{"Name": "TutorialCard"}', encoding="utf-8")
    e = liveops.wiring(g, liveops.load(g))
    assert has(e, "TutorialOkButton"), e


def spec_a_module_definition_is_not_a_call(root):
    files = [("src/x.luau", "-- Tutorials.start({ ... })\nfunction Tutorials.start(o) end\n")]
    assert not liveops.calls(files, "Tutorials.start")
    assert liveops.calls([("a", "Tutorials.start({})")], "Tutorials.start")


def spec_generated_config_carries_compiled_tutorials(root):
    g = make_game(root)
    t = liveops.render_tutorials(liveops.load(g))
    assert t["enabled"] and t["list"][0]["when"][0] == {"var": "coins", "op": ">=", "value": 10}
    assert t["pauseWhen"] == [[{"var": "busy", "op": "==", "value": True}]]
    off = liveops.render_tutorials({"tutorials": "declined: later"})
    assert off["enabled"] is False and off["list"] == []


def spec_cash_pack_is_banned(root):
    def m(c):
        c["shop"]["products"][1]["grants"] = "Coins"
    e = errs_for(root, m)
    assert has(e, "cash pack"), e


def spec_unreviewed_product_is_refused(root):
    e = errs_for(root, lambda c: c["shop"]["products"].pop())
    assert has(e, "Gems20", "does not declare"), e


def spec_declared_product_the_game_does_not_sell_is_refused(root):
    e = errs_for(root, lambda c: c["shop"]["products"].append({"key": "Ghost", "tier": "pass"}))
    assert has(e, "Ghost", "does not sell"), e


def spec_paid_currency_needs_its_sinks_named(root):
    e = errs_for(root, lambda c: c["shop"].update(paid_currency_sinks={}))
    assert has(e, "paid_currency_sinks.Gems"), e


def spec_random_without_odds_is_refused(root):
    def m(c):
        c["shop"]["products"][0].update(tier="random", random={"kind": "outcome",
                                                               "restricted_treatment": "hide",
                                                               "disclosure": "the shop card"})
    e = errs_for(root, m)
    assert has(e, "no odds table"), e


def spec_odds_must_sum_to_100(root):
    def m(c):
        c["shop"]["products"][0].update(tier="random", random={
            "kind": "outcome", "odds": {"a": 60, "b": 30}, "restricted_treatment": "hide",
            "disclosure": "the shop card"})
    e = errs_for(root, m)
    assert has(e, "sum to 90"), e


def spec_odds_from_config_weights_sum_to_100(root):
    g = make_game(root)
    odds, e = shop.odds_table(g, {"odds_from": "GameConfig.Items.kinds[].find", "label_field": "name"},
                              liveops.dump_luau_config)
    assert not e and abs(sum(odds.values()) - 100) < 1e-9 and abs(odds["Apple"] - 75) < 1e-9, (odds, e)
    odds, e = shop.odds_table(g, {"chance_from": "GameConfig.Drop.chance", "labels": ["hit", "miss"]},
                              liveops.dump_luau_config)
    assert not e and odds == {"hit": 25.0, "miss": 75.0}, (odds, e)


def spec_random_without_policyservice_is_an_error_unless_open(root):
    rnd = {"kind": "probability_modifier", "odds": {"a": 50, "b": 50}, "restricted_treatment": "hide",
           "disclosure": "the shop card"}
    e = errs_for(root, lambda c: c["shop"]["products"][0].update(random=dict(rnd)))
    assert has(e, "ArePaidRandomItemsRestricted"), e
    c = copy.deepcopy(CONTRACT)
    c["shop"]["products"][0].update(random=dict(rnd), policy="open: does it count?")
    g = make_game(root, c)
    e, holds = shop.validate(g, c, liveops.dump_luau_config)
    assert not e and any("ArePaidRandomItemsRestricted" in h for h in holds), (e, holds)


def spec_scarce_item_must_be_real(root):
    e = errs_for(root, lambda c: c["shop"]["products"][0].update(tier="scarce", stock=1000, restocks=True))
    assert has(e, "never restock") and has(e, "true remaining count"), e


def spec_pressure_wording_in_config_is_refused(root):
    global CONFIG
    old = CONFIG
    CONFIG = CONFIG.replace('desc = "Double speed."', 'desc = "Last chance! Buy now."')
    try:
        e = errs_for(root, lambda c: None)
    finally:
        CONFIG = old
    assert has(e, "pressure"), e


def spec_guard_override_needs_a_reason(root):
    e = errs_for(root, lambda c: c["shop"]["products"][0].update(guard={"max_shift_pct": 50}))
    assert has(e, "override"), e


def spec_inflation_flags_a_runaway_balance(root):
    days = [{"day": d, "earned": 100 * d, "spent": 10, "balance": 90 * d * d, "next_sink": 50}
            for d in range(1, 6)]
    assert any("INFLATION" in x for x in pace_sim.inflation_verdict(days))


def spec_inflation_passes_a_spending_player(root):
    days = [{"day": d, "earned": 100, "spent": 95, "balance": 5 * d, "next_sink": 200}
            for d in range(1, 8)]
    assert pace_sim.inflation_verdict(days) == []


def spec_inflation_flags_no_sink_left(root):
    days = [{"day": d, "earned": 100, "spent": 0 if d > 2 else 100, "balance": 0, "next_sink": None if d > 2 else 10}
            for d in range(1, 5)]
    assert any("NO SINK" in x for x in pace_sim.inflation_verdict(days))


def spec_cheapest_bundles_keep_ties(root):
    b = pace_sim.cheapest_bundles({"a": 49, "b": 199, "c": 199, "d": 199, "e": 499})
    assert b == [("a", "b", "c"), ("a", "b", "d"), ("a", "c", "d")], b


def spec_shift_counts_an_unlocked_milestone(root):
    base = [{"id": "X", "median": 10.0, "reached": 1.0}, {"id": "Y", "median": 50.0, "reached": 0.2}]
    buy = [{"id": "X", "median": 6.0, "reached": 1.0}, {"id": "Y", "median": 20.0, "reached": 0.9}]
    s = {x["id"]: x for x in pace_sim.shifts(base, buy, 30.0)}
    assert abs(s["X"]["gain_pct"] - 40) < 1e-9
    assert s["Y"]["unlocked"] and s["Y"]["before"] == 30.0


def spec_review_finds_the_largest_drop_and_the_notes_there(root):
    g = make_game(root)
    c = liveops.load(g)
    dash = g / "dash.json"
    dash.write_text(json.dumps({"exported": "2026-10-20", "window": "7 days", "funnels": {
        "Onboarding": [{"step": "Join", "users": 100}, {"step": "First payout", "users": 90},
                       {"step": "3", "users": 30}],
        "Wardens": [{"step": "Zone1", "users": 20}, {"step": "Zone2", "users": 15}]}}), encoding="utf-8")
    (g / "liveops/feedback").mkdir()
    (g / "liveops/feedback/raw_2026-10-19_1200.json").write_text(json.dumps([
        {"text": "where do i go", "step": "Payout", "minute": 3, "themes": ["stuck or confused"]},
        {"text": "fun", "step": "Second", "minute": 9, "themes": ["praise"]}]), encoding="utf-8")
    assert review.cmd_review(g, c, liveops.funnel_steps, dash, None, "2026-10-20", None) == 0
    md = (g / "liveops/review_2026-10-20.md").read_text(encoding="utf-8")
    assert "**Largest drop:** Payout -> Second" in md, md
    assert "where do i go" in md and "fun _(" not in md.split("## Wardens")[0].split("Largest drop")[1]
    assert "liveops.py change" in md


def spec_change_log_takes_one_edit_and_one_open_change(root):
    g = make_game(root)
    c = liveops.load(g)
    ch = lambda **kw: review.cmd_change(g, c, liveops.funnel_steps, kw.get("step", "Onboarding.Second"),
                                        "players do not see the path", kw.get("edit", "GameConfig.X 1 -> 2"),
                                        "Payout->Second from 33% to 50%", 33)
    assert ch(edit="GameConfig.X 1 -> 2; GameConfig.Y 3 -> 4") == 1, "two edits accepted"
    assert ch(step="Onboarding.Nope") == 1, "unknown step accepted"
    assert ch() == 0
    assert ch() == 1, "a second change while C1 is unmeasured"
    assert not review.check_changes(g / "liveops/changes.md")
    dash = g / "dash.csv"
    dash.write_text("Funnel,Step,Users\nOnboarding,Join,100\nOnboarding,First payout,80\n"
                    "Onboarding,Second thing,60\n", encoding="utf-8")
    review.cmd_review(g, c, liveops.funnel_steps, dash, None, "2026-10-27", None)
    log = (g / "liveops/changes.md").read_text(encoding="utf-8")
    assert "result: measured 75% Payout->Second" in log and "(was 33% when logged)" in log, log
    assert ch() == 0, "C2 allowed once C1 is measured"


def main() -> int:
    specs = [(n, f) for n, f in sorted(globals().items()) if n.startswith("spec_")]
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, fn in specs:
            try:
                fn(root)
                print(f"PASS {name[5:].replace('_', ' ')}")
            except Exception:
                failed += 1
                print(f"FAIL {name[5:].replace('_', ' ')}")
                traceback.print_exc()
    print(f"\n{len(specs) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
