# Source: Tizzy RBLX, "I Made 3 Viral Roblox Games in a Row" (2026-10-14)

https://youtu.be/_JyiKfNNqls. A public post-mortem, published by its creator, of
Raise an Anomaly, a simulator that peaked around 20K CCU during admin abuse and
was dead about a month later. The lessons below are paraphrased launch practice
(what to measure and when), credited to that source.

| Lesson (paraphrased) | Where it lives in this skill |
|---|---|
| Track every onboarding step as a funnel; the biggest drop is the fix | Stage 1 (onboarding funnel, wiring gate) |
| First 90 seconds frictionless: auto-equip, starter items pre-loaded, a big "wow" on the first core action | Stage 0 budget (7 steps, payout within 90 s); stage 2 holds every other lesson until after the payout step (the friction checklist lint is not built) |
| Teach the core loop, then teach everything else when the player first needs it (contextual tutorials fired by state) | Stage 2 (Core/ContextualTutorials, once each, a gap between them) |
| Test progression on a FRESH account; your own progressed account hides the wall | Stage 3 fresh-profile rule, dev reset resets the ledger |
| Track every progression milestone (1st/2nd/3rd upgrade, plot upgrades) | Stage 1 progression funnels |
| Paid testers log time-stamped milestones for ~3 h; feed logs + a reference game to an LLM to rebalance | Stage 3 pace sim (does this before any tester), exit check vs a human run |
| His D1 went from 6-8% to ~16% after fixing a minute-10 wall | Stage 3 WALL rule, early window |
| Launch with monetisation; no cash packs; don't over-power products | Stage 4: cash packs banned by default, economy guard (`pace_sim.py --with-purchases`) |
| In-game feedback mailbox, AI-summarised | Stage 5. Roblox already ships a feedback page + AI report; the mailbox adds step/minute context |
| Testers before launch; a published test place, because some bugs only show live | Stage 5 StoreNames + test-place rule |
| Art style guide from day one; hire fast, fire faster | Not this skill. Style lock is a create-roblox-game addition; the 30-minute stall rule already covers "fire faster" |

## Caveats to repeat when quoting him

- His numbers come from ONE game. They are not benchmarks. Use the Creator
  Dashboard's Benchmarks (100+ DAU, 50th-90th percentile of similar games).
- He says himself that some of his products probably "fried" the economy.
- Limited-stock and whale tactics are bound by Roblox policy: no false scarcity,
  no urgent purchase pressure on minors, and odds disclosure for anything random.
  Most Roblox audiences are young.
- He is leaving simulators because they last about a month. The lessons are
  about launches in general, not about a genre.
