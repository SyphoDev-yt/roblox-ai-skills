# House rules for picking a Roblox game to build

Everything earlier market research decided, in one place, with where it came from. The full detail stays in
its own skill; this is the checklist the idea run applies. Add your own rules and traps here as your runs find
them, with the date and the evidence, so the next run applies them too.

## Standing rules

| Rule | Since | Source |
|---|---|---|
| Only pitch EMERGING niches: INFANCY or early GROWTH on the S-curve. A niche that was a trend a year ago is DECLINE | 2026-11-09 | roblox-market-research step 3b |
| The stage applies to RE-SKINS. A native combination (a proven fantasy that becomes a live loop's verb, untried) is not blocked by a crowded family, only by a falling loop leader | 2026-12-02 | Snipe For Animals 122K in a family two earlier idea runs called a trap |
| Look for BREAKOUTS (trend starters), not copies: every run proposes combinations (step 2b) alongside niche ideas | 2026-12-02 | "if a certain thing is popular in multiple niches but not already combined it's not considered possible" is the bias to avoid |
| Deep scan before presenting: 6+ queries, `--pages 3`, `--top 400`, read EVERY matching row, say how many were read | 2026-11-09 | Sub Descent mistake (14 of 148 rows read, three dead exact copies missed) |
| Brutally honest, no bias: if it's bad, say it's bad; any content value is never in the score | 2026-10-31 | game-feasibility |
| Copy the genre, not the game | 2026-11-09 | rising niches scan |

## What the data says works (from the scans, 2026-10-31 to 2026-12-02)

- **Breakouts are mutations (2 Dec, `mutations.py`):** in the for-animals family since its parent launched,
  re-skins (same verb, new reward) reached 1,000 at 19% but never 10,000. Mutations (a different proven fantasy as
  the verb: snipe, fish, shoot arrows, throw a friend) reached 1,000 at 14% and 10,000 at 7%: Snipe For Animals
  122,107, Fish for Secret Animals 38,030, Shoot Arrows For Animals 18,692, Throw a Friend for Monsters 17,862,
  Cast For Fish 12,700. A re-skin is the safer small win; the trend starters were all native mutations.

- **Fantasy proven:** 25%+ of a format's new games reaching 1,000 playing. Ragdoll 46-58%, Steal a ___ 42%,
  +1 ___ 39%; versus magic 6%, aura RNG 12%.
- **No dominant leader:** if one game holds 80%+ of a niche's players, its copies get nothing (DONT SPLASH 93%,
  Bug Evolution 96%, Scare Your Neighbor 97%, Throw Food For Animals 89%).
- **Specific hook beats generic:** specific +1 powers 8 of 12 at 1,000+; generic ("Anime", "Monster") 0 of 6.
- **Meta trend (9 Nov):** Steam indie loops ported to Roblox are rising (Sweep The Moon from Moon Sweepers,
  Build a Bridge, LINE UP Metro Tycoon). **1 Dec check:** still holds, but only for ADAPTED loops (Half Sword ->
  Half Punch 29.5k, Bodycam -> RO-CAM 7.6k). Straight ports die within weeks: Dressmaker got 16 Roblox copies in
  2 weeks, best 445; snowball games 2% of 58 reach 100 despite a 4.4M-view SNOWBALLZ reel. Social views for a
  format are not Roblox demand on their own. Check whether it still holds in each run.
- **Launch lessons** (`~/.claude/skills/create-roblox-game/references/lessons_from_a_launch.md`): a launched
  creature-collection game saw visits of 1-3 minutes and 0 purchases from 400+ players; its offline-growth area
  brought players back 31% vs 9%, but only 7% found it. So: action in 10 s, a win in 60 s, the day-2 hook shown
  in the first 2 minutes, a first purchase that makes sense in session 1.
- **Home beats ads:** in a launched ragdoll game, Home recommendations, not ads, brought most of the players.
  Ad players' D1 was around 4%; Home players' around 16-20%. A game that Home can recommend matters more than an
  ad budget.
- **Cold start:** a new game has single-digit players for its first weeks. Anything that needs other people must
  have bots.

## Brief defaults (unless the user says otherwise)

- Built solo with the create-roblox-game pipeline; first version in about 2 weeks.
- All ages (Minimal / Mild / Moderate). Never needs Restricted.
- No licensed or borrowed IP (an anime, a brand, another game's name or look).
- No paid randomness for Robux without odds shown; prefer known items at known prices.
- The pipeline is strong at: tycoon / incremental loops, creature and pet systems, ragdoll physics, maps, UI,
  VFX, SFX. Things it has not proven: netcode-heavy competitive PvP, custom vehicle physics, player-drawn content
  moderation at scale. Those cost scope points. Edit this list to match what YOU have shipped.

## Traps confirmed so far (re-check only if the run's data contradicts the reason)

| Niche | Why | Date |
|---|---|---|
| Ragdoll sandboxes / playgrounds | 13+ new in a month; saturated | 2026-11-09 |
| Sweep / Clean X | 27 copies since Clean the Moon | 2026-11-09 |
| Throw Food For Animals RE-SKINS only (same verb, new reward) | 2 Dec: 5 of 27 at 1,000, none at 10,000, best 4,139. NOT its mutations: 5 of 74 reached 10,000 (Snipe 122K) | 2026-11-09, split 2026-12-02 |
| +1 X Evolution | 26 in the cohort, crowded | 2026-11-09 |
| Chess / Illegal Chess | 8 clones in 2 weeks; needs PvP + chess knowledge (33.5 BAD) | 2026-10-31 |
| Sports managers | 18 new in 90 days, leader falling | 2026-11-09 |
| Get Your X License | ~20 copies, all but the leader under 600 | 2026-11-09 |
| Survive Your Ideas copies | 15 copies, none at 1,000 | 2026-11-09 |
| Make-X craft shops | 46 in 60 days | 2026-11-09 |
| Anomaly jobs (incl. Christmas) | DECLINE: 31 new in 60 days, 11 former waves | 2026-11-09 |
| Sub / dive descent | DECLINE: 19 former waves, exact copies at 0-25 | 2026-11-09 |
| Game-dev tycoons | all under 50 | 2026-11-09 |
| "Draw it better" AI-judge contests | fading (Draw a Monster! -43.6% week) | 2026-11-09 |
| Anime mech PvP / magic guild | MATURITY / DECLINE; 30-57 scores | 2026-11-11 |

These dates are old by the time you read this: markets move in weeks. Treat each trap as a hypothesis the next
run re-checks, not a fact.
