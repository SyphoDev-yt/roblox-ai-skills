# Writing a pace model

`<game>/liveops/pace_model.py`, loaded by `pace_sim.py`. Two things are required:

```python
STRATEGIES = {
    "optimal": {"about": "one line shown in the report", ...your own knobs...},
    "casual":  {"about": "...", ...},
}

def run(cfg, rng, strategy, horizon_s) -> list[tuple[float, str]]:
    """One FRESH player. Return (seconds, milestone_id) in order."""
```

- `cfg` is `{module_stem: data}`, read through lune from every path in
  `liveops.json pacing.config`, e.g. `cfg["GameConfig"]["Zones"]`. Never open a
  JSON copy of the config.
- Milestone ids are `"Onboarding.<Key>"` and `"<Funnel>.<Key>"`, matching the
  contract keys, including `Onboarding.Join` at 0 s. pace_sim keeps only the
  first time each id appears.
- Use `rng` for every random choice, so a `--seed` reproduces a run.
- Stop at `horizon_s`.

## Purchases (stage 4, `pace_sim.py --with-purchases`)

The economy guard needs two more things from the model:

```python
PRODUCTS = {"X2Exp": "XP x2 from battles and treats", ...}   # what each product does HERE

def run(cfg, rng, strategy, horizon_s, owned=frozenset()):
    """`owned`: product keys bought at the first chance (a pass or pack on sale
    from second one is owned from t = 0)."""
```

- Every product in `liveops.json shop.products` must be in `PRODUCTS`, or carry
  `"guard": "exempt: <reason>"`. A product the model ignores is UNMODELLED, and
  the guard fails it: unproven is not safe.
- Model the systems a product feeds, not just the product. A currency doubler
  means nothing until the model spends that currency; one pilot's model gained its
  two currency sinks (a shop and an upgrade station) for exactly this, which also
  moved its baseline report.
- Say in `PRODUCTS` what is NOT modelled (for example: doubled random bag items).
- The guard compares medians with and without the purchase, per strategy in
  `shop.guard.strategies`. A product that sells speed on purpose (an XP pass) will
  fail a 25% limit; that is the finding, and only the user sets a per-product
  `"guard": {"max_shift_pct": N, "why": "..."}`.

## Inflation (stage 4, `pace_sim.py --inflation`)

```python
def ledger(cfg, rng, strategy, horizon_s) -> list[tuple[float, float, float, float | None]]:
    """(seconds, earned_total, spent_total, next_sink_cost) samples over the horizon,
    cumulative, for the soft currency. next_sink_cost = the cheapest thing the player
    would still want to buy; None when nothing is left."""
```

The horizon is `pacing.inflation_days` (default 7) x `pacing.play_min_per_day`
(default 30) minutes of PLAY time. Include offline pay if the game has it. FAIL from
day 3 on when the balance grows by more in a day than the next sink costs, or no sink
is left: the "income that never runs out" the economy guard alone cannot see.
Writes `liveops/inflation_report.md`. A model without `ledger()` fails the check.

## What makes a model trustworthy

1. **Mirror the Core modules, cite them.** Stats, damage, AI choice, spawn tables,
   XP: copy the rule from `src/shared/Core/*.luau` and name the file in a
   comment. Anything the game does that the model skips goes in the docstring
   under "NOT modelled".
2. **Times are estimates. Name them.** Put every seconds-per-action number in one
   `TIMES` dict at the top, so the human-run comparison tells you which one to fix.
3. **At least two strategies, one of them deliberately weak.** A skilled player
   hides walls. A creature-collection pilot used:
   - `optimal`
   - `casual`: worse timing, slower, fights too early; this one is the gate
   - `solo`: ignores the catch system entirely, the "skips one system" player
     from the video
4. **Exit check against a human.** One fresh-profile run, Studio Output
   `[Liveops] ... at Ns` lines, compared with the medians. Within ±30% is
   agreement. Outside it, fix `TIMES` or the rules, not the game.

## Reading the report

- **WALL in the first 15 minutes**: the video's killer. Tizzy's D1 sat at 6-8%
  until he fixed one around minute 10.
- **LATE on an onboarding step**: the first 90 seconds are not frictionless.
- **MISSING**: a system most players never reach inside the horizon. Either the
  target is wrong, or the gate in front of it is.
- **p90 far above the median**: some players are losing over and over (Whisked
  Home, deaths). Look at what the casual strategy loses to.

Bring the user the finding, ONE hypothesis and ONE Config edit. Re-run the sim
after the edit; never batch edits.
