---
name: roblox-liveops
description: "Take a Roblox game that already plays and make its launch MEASURED - onboarding and progression funnels wired to AnalyticsService with a gate that proves every step has a call site, a headless pace simulator that finds the minute-10 progression wall before a player does, contextual tutorials that teach each system once when it is first needed, a shop gate (no cash packs, odds tables for paid random items, no false scarcity) plus an economy guard that fails a product which skips progression, an in-game feedback mailbox whose notes carry the step and minute they were written, a store guard so Studio and test places can never touch live saves, and a tune loop that turns a dashboard export into ONE hypothesis and ONE logged Config edit. One contract (design/liveops.json) generates the config every piece reads. Built from Tizzy RBLX's \"3 viral games\" post-mortem, checked against Roblox's own docs. Use whenever the user wants a game ready for a playtest or launch, asks about retention, D1, onboarding, funnels, analytics, \"where do players quit\", progression pacing or walls, balancing, tutorials or hints, a shop, passes, developer products, prices, paid random items or odds, \"is this product too strong\", player feedback, a feedback box, a test place, a playtest review, what to change next, or why a game \"died after a week\" - even if they only say \"get it ready to go public\". Not for prototypes: create-roblox-game's one-core-loop rule stands until a game is going public."
---

# roblox-liveops: launch a game you can measure

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

`create-roblox-game` builds a prototype and deliberately leaves out progression,
shop and saves. This skill is the step after: when a game is about to meet real
players, it makes sure you will know **where they quit, why, and what to change
first**. Source lessons and their caveats: `references/video-lessons.md`.

Everything here is checked headless in seconds, the same way `roblox-code` works.
What it cannot prove headless is said plainly at each stage.

```
Stage 0  contract     design/liveops.json  ->  liveops.py validate
Stage 1  instrument   Analytics + FunnelLedger, wired  ->  liveops.py check (wiring)
Stage 2  tutorials    ContextualTutorials + TutorialCard  ->  lune specs + check (contract, wiring)
Stage 3  pacing       pace_sim.py: fresh player, minute by minute  ->  pace gate
Stage 4  shop         shop section + pace_sim.py --with-purchases  ->  check (shop) + economy guard
Stage 5  feedback     mailbox + FeedbackScreen + feedback_report.py; StoreNames  ->  liveops.py check (stores)
Stage 6  tune loop    liveops.py review + change  ->  liveops/review_<date>.md, liveops/changes.md
```

Build order: 0, 1, 3, 5, then 2, 4, 6. Funnels and the pace sim pay off first.
`python scripts/selftest.py` runs the Python gates' own specs (27, with the
cases they must refuse) in about 12 s.

```bash
L=~/.claude/skills/roblox-liveops/scripts
python $L/liveops.py init --dir <game>       # design/liveops.json full of TODOs
python $L/liveops.py install --dir <game>    # Luau modules + specs into the project
python $L/liveops.py gen --dir <game>        # -> src/shared/Config/Liveops.luau
python $L/liveops.py check --dir <game>      # contract + generated + wiring + stores
python $L/pace_sim.py --dir <game>           # pacing report + gate
python $L/pace_sim.py --dir <game> --with-purchases   # economy guard (stage 4)
python $L/liveops.py mailbox --dir <game>    # edit-mode mailbox installer
python $L/feedback_report.py --dir <game> --pull [--csv export.csv] [--ai report.txt]
python $L/liveops.py review --dir <game> --dashboard export.csv|.json   # stage 6
python $L/liveops.py change --dir <game> --step F.Key --was 54 --hypothesis ... --edit "A.b 1 -> 2" --predict ...
python $L/liveops.py check --dir <game> --release   # before going public: no open policy HOLDs
```

`liveops.py check` and `roblox-code`'s `check.py` must BOTH be green before
anything reaches Studio. `check` prints the shop ladder (prices read from the
game's config) and every HOLD; `check --release` fails while any HOLD stands.

---

## Stage 0: the contract

`design/liveops.json` is the single source. `gen` writes `Config/Liveops.luau`
from it, and `check` fails when they drift. Fill in:

- **place**: `live_place_id` (the published place), `universe_id`, `test_place_id`
  (0 until one exists).
- **stores**: every per-place save store's BASE name. **shared_stores**: stores
  written from OUTSIDE the game that every place reads the same (e.g. a Discord
  bot's playtester allow-list).
- **onboarding**: at most **7 steps**, step 1 is always `Join`, each with a
  `target_s`. The `payout_step` (the first time the core loop pays out) must land
  within **90 s**. Over budget? Cut steps and teach the rest later with
  contextual tutorials (stage 2), as the video says.
- **funnels**: at most 10 progression funnels, at most 100 steps each. A funnel
  keyed by a config list uses `"keys_from": "GameConfig.Zones[].id"` plus
  `targets_min` for the ones that matter, so its keys can never drift from the game.
- **currencies** (at most 5), **transaction_types**, **custom_events**.
- **feedback**, **pacing**: see stages 5 and 3.
- **tutorials**, **shop**: see stages 2 and 4. Each may stay
  `"declined: <reason>"` until its stage runs.

Targets are DESIGN INTENT. When Claude sets them, say so in `_doc` and get
the user's agreement. The pace gate measures against them.

## Stage 1: instrument everything

`install` copies in `Core/FunnelLedger`, `Core/StoreNames`, `Core/FeedbackRules`
(pure, spec-tested), `server/Liveops/Analytics`, `server/Liveops/Feedback` and
`client/Liveops/FeedbackClient`. Then wire it:

- `Analytics.join(player, save, hasProgress)` when a save loads. A save that
  already played before the funnels existed is **legacy** and logs no funnel
  steps, so testers' old saves cannot skew the onboarding funnel.
- `Analytics.onboarding(player, "Key")` at the moment each step happens, in the
  service that owns it. **Literal keys only.** The wiring gate greps for them.
- `Analytics.step(player, "Funnel", key)` for progression. Milestones that come
  from state (collection size, top level) go in ONE push hook that reads the state
  after every change, never in each place that changes it (a single
  `LiveopsService` that owns the hook works well).
- `Analytics.economy(player, "source"|"sink", "Currency", amount, ending, txType, sku)`
  on BOTH sides of every currency. The gate fails a currency that is only ever a
  source or only ever a sink.

The gate (`check`, wiring) fails on: a declared step with no call site, a call
site naming an undeclared step, a currency missing a side, and no `join`.
**Why it matters:** Roblox treats a skipped step as completed, so a step nothing
fires shows up as a 100% conversion. That is worse than having no data.
FunnelLedger counts skips and the Studio Output shouts them
(`SKIPPED 3 step(s)`).

**What is NOT proven headless:** events send only from the SERVER of a PUBLISHED
place, never from Studio. In Studio every event is mirrored to the Output
(`[Liveops] ...`), which proves the order and the call sites. The real check is
a fresh-profile run on the published place with the Creator Dashboard's **View
Events** tool open (charts take about 24 h). API facts and limits:
`references/analytics-api.md`.

**Second opinion from Roblox:** after the wiring gate is green, load the Studio
MCP's `rbx-instrument-analytics` skill (`get_roblox_skill`) and audit the same
call sites against it. It carries Roblox's current event limits and shapes; where
it and `references/analytics-api.md` disagree, it is the newer source, so update
the reference.

## Stage 3: pacing, before a single tester plays

`pace_sim.py` plays N fresh players per strategy through the game's own
`liveops/pace_model.py` and reports the median, p10 and p90 minute of every
milestone next to its target. The gate runs on `gate_strategy` (default:
`casual`) and fails on:
- **LATE**: median more than 1.5x the target
- **WALL**: more than 4 minutes with nothing new inside the first 15 minutes, or
  more than 12 minutes after that
- **MISSING**: a targeted milestone reached in under half the runs

Rules that are not optional:
- **The model reads the REAL config through lune** (`config_dump.luau`), never a
  JSON copy. One launched game's battle sim read a 6-zone, 3-move `game.json` for
  weeks after the game shipped dozens of zones and 4-move sets, and would crash
  on the real numbers. A copy WILL drift.
- **The model mirrors the game's Core modules** (stats, damage, AI, spawn
  tables). Copy their rules, cite the file, and list what is not modelled.
- **Fresh profile only.** Every pacing playtest starts from a reset save; the
  game's dev reset must also reset `save.liveops` and call `Analytics.join`
  again, so the Output's `at Ns` times a real first session.
- **Exit check:** one human fresh-profile run's step times must land within
  ±30% of the sim's medians. If they don't, **fix the model first**: a model
  that disagrees with a human is wrong, not the human.
- The sim reports walls; it does NOT rebalance. Balance changes are the user's
  call: bring them the finding, one hypothesis and the one Config edit to try.
- **One bot run is a sample, not a measurement.** Two in-game bot runs with
  identical prices earned 42,640 and 65,929 by minute 8 (about 35% spread), and a
  "1.2% better" claim from one run each was noise (a launched ragdoll game).
  Tune on the seeded sim fed by survey
  data only (rapid bot data has a depleted crowd), use bots to check bands and
  errors, compare a change against a range from at least two runs, and report a
  range. Check a bot crowd for duplicate positions: stacked routes hid behind green
  numbers.

Writing a model: `references/pacing.md`.

## Stage 2: contextual tutorials

The video: teach only the core loop in the first 90 seconds, then teach each
other system the moment the player first needs it. Not a second tutorial.

`design/liveops.json`:

```json
"tutorials": {
  "screen": "TutorialCard", "after_step": "TutorialDone", "min_gap_s": 90,
  "card_seconds": 10, "tick_seconds": 5,
  "pause_when": ["inBattle == true"],
  "state": { "eggs": "eggs in the Bag", "inBattle": "in any battle", ... },
  "list": [ { "key": "Eggs", "when": "eggs >= 1",
              "title": "You found an egg!", "body": "Win 5 battles and it hatches." } ]
}
```

- **Triggers are data, not code.** `<var> <op> <number|true|false>` joined by
  `and`, over the variables declared in `state`. `liveops.py` compiles them to
  `{var, op, value}` in `Config/Liveops.luau` and refuses anything else (calls,
  fields, strings, `or`). Nothing parses a string at runtime.
- **The rules** (pure `Core/ContextualTutorials`, lune specs): at most one
  tutorial at a time, first eligible in list order; each fires once (seen keys
  in the save, `save.tutorialsSeen`); none before `after_step`; none within
  `min_gap_s` of the last one or of the session start; none while a `pause_when`
  expression holds. Two more specs walk the GAME's generated list.
- **Wiring.** `Tutorials.start({remote, context = Analytics.context, save, state})`
  on the server, `Tutorials.poke(player)` from the save's push hook,
  `TutorialClient.start({remote})` on the client. `state()` returns every
  declared variable under its exact name; the gate greps for each one. A dev
  reset must also clear `tutorialsSeen`.
- **The card comes from the game's roblox-ui builder**: names `TutorialTitle`,
  `TutorialBody`, `TutorialOkButton`; an overlay, never a page, kept clear of
  the banners. Bodies are capped at 96 characters: longer drops under the 11pt
  phone floor on a 520px card (`verify_ui` text_fit). Run `verify_ui` and
  `verify_screen_stack`, and look at the `_Open` mockup.
- Texts are scanned for pressure wording ("now", "hurry", "last chance"...).

**Not proven headless:** that each trigger fires at the right moment in play.
Watch for `[Liveops] <name> tutorial <Key>` in the Studio Output on a fresh
profile.

## Stage 4: shop and economy guard

Launch with the shop (Tizzy's limiteds came two weeks late) and prove no product
breaks progression. Rules and sources: `references/monetisation-policy.md`.

```json
"shop": {
  "config": "GameConfig.Monetization", "config_lists": ["passes", "products"],
  "soft_currencies": ["Coins", "Gems"], "banned": ["cash_pack"],
  "paid_currency_sinks": { "UpgradeTokens": "deterministic: <what it buys>" },
  "guard": { "strategies": ["optimal", "casual"], "max_shift_pct": 25,
             "max_bundle_shift_pct": 35, "min_shift_min": 2 },
  "products": [ { "key": "Tokens1", "tier": "entry", "grants": "UpgradeTokens" },
                { "key": "X2Drops", "tier": "pass", "random": { ... }, "policy": "open: ..." } ]
}
```

`check` (shop) fails on:
- a product the config sells that the contract does not declare, or the reverse
  (prices are READ from the config through lune, never copied);
- a banned tier; a **cash pack** (a product granting a soft currency);
- a currency sold for Robux whose sinks are not named (`deterministic:` or
  `random: <product>`: an indirect paid random item);
- a **paid random item** without an odds table summing to 100% (`odds`,
  `odds_from` config weights, or `chance_from` one probability), without an
  `ArePaidRandomItemsRestricted` treatment, without a disclosure, or without the
  PolicyService call in `src/`. Probability modifiers count: luck boosts, pity,
  **enhanced resource drops**;
- a `scarce` item without a real stock, that restocks, or that hides the true count;
- pressure wording in a product's name or description.

A product whose policy question is open (`"policy": "open: <question>"`) turns
its random-item gaps into **HOLDs**: printed on every `check`, fatal to
`check --release`. The answer is the user's.

**Economy guard**, `pace_sim.py --with-purchases`: the pace model re-runs with
each product owned from the first chance, and with every cheapest bundle of 3.
It fails a product that moves any milestone earlier by more than
`max_shift_pct` (a bundle: `max_bundle_shift_pct`), ignoring shifts under
`min_shift_min`, and fails any product the model does not model. The model's
side: `references/pacing.md` (Purchases). Writes `liveops/purchase_report.md`.
A product that sells speed on purpose fails; that is a finding for the user, who
alone may give it a reviewed `"guard": {"max_shift_pct": N, "why": ...}`.

**Not proven headless:** receipts. Studio purchases are mock, Team Test never
calls ProcessReceipt, so the real receipt test is on the published test place. Before that test, run
Roblox's `rbx-process-receipt-misuse` skill over the receipt handler (double
grants, granting before saving, missing `NotProcessedYet` on failure,
out-of-experience purchases); every game with a developer product gets this
audit, and a finding is fixed before `check --release`. Creating or changing
products over the MCP (`rbx-open-cloud-usage`, `open_cloud_invoke`) is an outward
action: the user confirms each one.
**Inflation check**, `pace_sim.py --inflation`: seven simulated days of play
(`pacing.play_min_per_day`, default 30) through the model's `ledger()` (soft currency
earned, spent, and the next sink's cost; `references/pacing.md`, Inflation). FAIL from
day 3 on when the balance grows by more in a day than the next sink costs, or nothing
is left to buy: income that never runs out. Fix with a new sink, a cost curve, a cap
or a rebirth reset, then re-run. Writes `liveops/inflation_report.md`. Stage 4 needs it
green alongside the economy guard.

## Stage 5: feedback, and stores that cannot leak

**Roblox already collects feedback.** Creator Dashboard > Audience > Feedback
gives rating comments with a CSV export, plus an AI report ("See full report")
once there are 20+ comments. Read those first. The mailbox adds the one thing
they lack: **where in the session** a note was written.

- **The mailbox is scenery.** `liveops.py mailbox` renders an edit-mode
  installer. Run it through `execute_luau` in EDIT mode, beside the Rojo map
  (`Workspace.LiveopsScenery`), and **save the place**. It is never built by a
  service at boot.
- **The screen comes from the game's roblox-ui builder.** Use the `input` node
  type (a TextBox; multi-line boxes use a fixed `textSize`), with these names:
  `NoteBox`, `SendButton`, `CharCount`, `FeedbackStatus`, plus the game's
  CloseButton. Run `verify_ui` and look at the PNG.
- **What happens to a note:** it is cleaned, rate-limited, run through
  TextService's filter, then written to its own `fb-<ms>-<n>` key in the
  feedback store. **No user id is stored**, so no right-to-erasure work.
- `feedback_report.py` merges new mailbox notes (it keeps a cursor, so nothing
  is read twice; it needs `ROBLOX_API_KEY` with data-store read), the dashboard
  CSV and the pasted AI report. Its keyword themes are only a reproducible first
  pass. The session reads every note and writes the summary.

**StoreNames: every place in an experience shares DataStores**, and Studio with
API access writes the real ones. So every store opener goes through
`StoreNames.name(...)`:
- Studio gets `_studio`
- the registered live place gets the real name
- **any other place gets `_test`**, whether or not anyone registered it

The stores gate fails on a store name typed anywhere but the contract, and on an
opener that bypasses StoreNames or `Liveops.SharedStores`.

**A test place** is the user's to create (Creator Hub > the experience > add a
place; Open Cloud cannot create one). It then publishes through the same Open
Cloud route as the live place. Rule: a change goes to the test place first.
Analytics stay off there unless `analytics_on_test_place` is set, because test
traffic lands on the same dashboard.

## Stage 6: the tune loop

For a value that should change without a republish (a drop rate, a price, a
feature flag) or a real A/B split, load `rbx-configs-experimentation`
(ConfigService) before inventing a mechanism. Balance values still live in
`GameConfig`; a live config only overrides them, and every override is logged in
the change entry like any other change.

After every playtest window (full method: `references/tune-loop.md`):

1. `feedback_report.py --pull` (+ `--csv`, `--ai`), so the notes are in.
2. Export the funnels from the Creator Dashboard (CSV, or
   `templates/dashboard_export.json` typed in by hand: Roblox does not document
   its export format).
3. `liveops.py review --dir . --dashboard <export>` writes
   `liveops/review_<date>.md`: every step's conversion, the **largest drop** per
   funnel (5+ players), the mailbox notes written AT that step and their themes,
   and the pace sim's median at both ends with any LATE / WALL there.
4. With the user: ONE hypothesis, ONE Config edit, one metric. Re-run both sims on
   the edit. `liveops.py change ...` logs it in `liveops/changes.md`; it refuses
   two edits in one entry and a new entry while the last is unmeasured.
5. Test place, then live. The next `review` measures the open entry's metric and
   writes the result. `check` keeps the log honest.

Compare retention with the dashboard's Benchmarks band, never with the video.
Compare complete UTC days only: the current day's Analytics figures fill in hours
late, so a midday read is a fraction of the day, not a trend (one game: 6,084
impressions at midday, 42,452 by the end).

## Getting it into Studio when Rojo is down

Use `create-roblox-game/scripts/push_sources.py` (scripts) and `rbxmx_apply.py`
(UI). Both go through `studio_mcp.py luau --studio <name>`. `rbxmx_apply` wrote
NO attributes until 2026-10-15, so a screen lost `IconName` / `ClosesPage`
(empty close button that would not close) while every gate was green. It now
decodes string, bool and number attributes. **Look at the screen in a
playtest, and click its close button by instance path.**

## What this skill never does

- Publish, release, or change who can play. Saving the place is fine.
- Rebalance, reprice, or add or remove a product on its own. It measures,
  reports and proposes; the change is the user's. Once they have agreed a
  product, create it on Roblox yourself rather than sending them to Creator Hub
  (the API call is in `create-roblox-game/references/publish-checklist.md`).
- Settle a policy HOLD. It states the question and the source; the user answers.
- Whale tactics from the video. Limited stock only as a true server count,
  never false scarcity or urgent wording; the audience is young.

## Files

```
scripts/liveops.py          init | install | validate | gen | mailbox | check [--release] | review | change
scripts/shop.py             stage 4 shop contract, odds tables, policy HOLDs (used by liveops / pace_sim)
scripts/review.py           stage 6 review + changes log (used by liveops)
scripts/pace_sim.py         fresh-player pacing + gate; --with-purchases economy guard
scripts/selftest.py         specs for the Python gates, on a throwaway fixture game
scripts/config_dump.luau    a data-only Luau config -> JSON, through lune
scripts/feedback_report.py  mailbox (Open Cloud) + dashboard CSV + AI report -> one report
templates/liveops.json      the contract
templates/dashboard_export.json   funnel numbers typed in by hand for review
templates/luau/             FunnelLedger, StoreNames, FeedbackRules, ContextualTutorials (+ specs),
                            Analytics, Feedback, FeedbackClient, Tutorials, TutorialClient, install_mailbox
references/                 analytics-api.md, pacing.md, monetisation-policy.md, tune-loop.md,
                            video-lessons.md
```

First pilot: a creature-collection game, 2026-10-15 (all seven stages). In your
own game, the pieces to look at together are `design/liveops.json`,
`liveops/pace_model.py`, `liveops/purchase_report.md`, the service that owns the
push hook, and the UI builder's tutorial card.
