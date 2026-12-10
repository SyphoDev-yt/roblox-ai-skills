# The feasibility rubric

Ten dimensions, weights summing to 100, scored 0-10 each. `scripts/score.py` holds the same weights and caps and
does the arithmetic. Each dimension below has: what it asks, why it carries the weight it does, the evidence to
use, and anchors for 2 / 5 / 8.

**No evidence means a 3 or lower, never a 5.** A 5 is "evidence says average". A score of 6+ needs a cited item
(score.py refuses it otherwise). Score the idea as it would ship, not as it might be after features nobody has
designed. Those belong in the changes table.

House numbers used below come from the first five live days of a launched creature-collection game
(`~/.claude/skills/create-roblox-game/references/lessons_from_a_launch.md`) and the retention bands in
`~/.claude/skills/roblox-game-health/references/benchmarks.json` (GameAnalytics 2026, survivors with 1M+ MAU).

---

## 1. Demand (10): is there a proven audience for this activity or fantasy?

Evidence: the parent hit's and base genre's live players and visits (roblox-market-research).
- **2:** no game doing the activity holds 100+ players.
- **5:** the base genre has a few games at 500-2,000 players.
- **8:** a game doing nearly this holds 10,000+ players and is still growing (visits/day high, updated recently).

Demand is weighted lower than you'd think, because that launched creature game had demand (creature games are huge) and still kept
players 1-3 minutes. Demand is necessary, nowhere near sufficient.

## 2. Room (12): can a new game get any of that audience?

Evidence: the cohort line (games created after the parent, how many reached 100 / 1,000 playing), the leader's
share of players, and direct competitors.
- **2:** 5+ copies in the cohort, none at 1,000 playing; or a direct competitor already does exactly this at scale.
- **5:** a few copies, one or two holding 100-1,000; the idea has a twist they lack.
- **8:** no direct competitor, the parent's copies did reasonably, and the twist is clear in one line.

Remember survivorship: the cohort only shows games that still rank. Real failure rates are worse.

**Score the theme's cohort as well as the format's.** When an idea is a format plus a theme ("tower defense
+ disasters"), scan the theme on its own across every format and count how its new games did, flops included.
On 2026-10-31 Disaster Tower Defense first scored 71 GOOD on two disaster hits (What If Disasters, Create A
Disaster). The theme cohort showed 2 of 16 "be the disaster" games and 4 of 35 "survive it" games reaching
1,000, so the theme was not a fantasy that carries new games, and the honest score was 66. A theme hit holding
10K+ while its copies sit under 100 means that one game owns the fantasy, not that the theme sells.
**Cap `copy_without_twist`** when the idea is a copy, the copies failed, and nothing in it answers why they did.
Never for an untried native combination (next section).

**Split a crowded family before calling it a trap.** A family with 100+ new games can be closed to re-skins and
open to mutations at the same time. Run `roblox-market-research/scripts/mutations.py` and score the rate that
matches the idea: re-skin rates for a re-skin, mutation rates for a mutation.

## Scoring a COMBINATION (breakout) idea: demand and room

Added 2026-12-02 after a miss. The idea runs of 17 Nov and 1 Dec called "throw X for Y" a trap (100+ new games,
a leader holding most players). Inside that family, **Snipe For Animals** (the Throw Food For Animals loop + the
sniper fantasy, created 14 Nov) reached **122,107 playing** in 18 days. The rubric could only see an idea through
the cohort of games like it, and a combination nobody has made has no cohort. So it scored "no evidence", and
that is the bias toward copies, in one line: "if a certain thing is popular in multiple niches but not already
combined, it's not considered possible."

A combination is **a proven loop from one niche + a proven fantasy from another, never combined yet**. Mark the
audit `"kind": "combination"` (score.py enforces the block). It's judged on its own evidence:

- **The loop:** its leader's live players, and whether the leader still holds them. A dead loop makes the
  mutation late too.
- **The fantasy:** its own games in other formats (sniping: Sniper Arena 6,608, Grapple Sniper Arena 4,343,
  Tiny Snipers 2,781, 2 Dec 14:14 UTC).
- **The fit:** does the fantasy become the loop's verb? **Native**: the loop pays for distance, and a sniper is
  the distance fantasy. **Decorative**: only the reward or theme changes (Throw Food For Clowns), which is a
  re-skin. That's also what the theme-cohort rule above is for. **Clash**: the fantasy fights the loop.
- **Untried:** the scan that searched for the pair (the fantasy's words plus the loop's words) and found none.
- **The family's mutation record** (`mutations.py`): split the loop's family into re-skins and mutations. On
  2 Dec, in the for-animals family since the parent launched: 5 of 27 re-skins reached 1,000 and none reached
  10,000 (best 4,139). 10 of 74 mutations reached 1,000 and **5 reached 10,000** (Snipe 122K, Fish for Secret
  Animals 38K, Shoot Arrows 18.7K, Throw a Friend for Monsters 17.9K, Cast For Fish 12.7K). Re-skins are the
  safer small win; every breakout was a mutation.

Anchors for a combination:
- **Demand** = the WEAKER parent. 8 needs both the loop and the fantasy to have a game at 10,000+. 5 is the
  weaker one's best game at 500-2,000.
- **Room 8:** untried, native fit, the loop's leader still holding players, and at least one mutation in the
  family has reached 10,000. **Room 6:** untried and native, but no mutation has broken out yet, or the loop's
  leader is past its peak. **Decorative:** score room by the re-skin rates, like any copy.
- **The life-cycle stage of a crowded family applies to its re-skins.** A native mutation of a live loop isn't
  blocked by it. It's still blocked when the loop's own leader is falling.
- **Speed is part of the idea.** A working mutation is copied within days (5 snipe, arrow and spear variants
  followed). Being first is the prize, so a combination that can't ship in about 2 weeks loses scope points.
- **Base rate, said plainly:** most mutations still fail (64 of 74 under 1,000 here). A native combination
  improves the odds of a breakout. It doesn't make one likely. These numbers come from ONE family, so every
  combination that launches gets a row in calibration.md.

## 3. First 2 minutes (15): fun and a win before the player decides to leave

The heaviest weight, because it was the launched creature game's biggest lesson: 400+ players, a typical visit
of 1-3 minutes, dozens of zones never seen. Ad players often left inside 20 seconds. Write the 10 s / 30 s / 60 s / 2 min script for
the idea and score that script.
- **2:** a tutorial, a lobby wait or a rules explanation before anything happens; the first match can be lost.
- **5:** the core action within 30 s, but the first win depends on skill or on the other player.
- **8:** the core action within 10 s, a guaranteed visible win inside 60 s, and nothing to learn first.

**Cap `no_early_win`** when a new player can't succeed at anything in 60 s.
**Cap `needs_prior_skill`** when the core needs knowledge most Roblox players lack (chess rules, an anime's lore
needed to play, real football tactics) and there is no way to play without it. The test: could someone who has
never played it win their first round? Highlighted legal moves don't pass that on their own, because you still
need to know what a good move is. A bot that blunders, or a win that doesn't need the skill (a cheat item that
takes the king), does pass it.

## 4. Day-2 hook (12): a reason to come back, shown in session 1

Evidence: in the launched creature game, players who used its offline-growth area came back 31% vs 9% for
everyone else, but only 7% found it, because it was
gated behind progress. D1 benchmark median is about 10%; under 8% is poor.
- **2:** nothing changes while you're away; no daily reward or quest.
- **5:** a daily reward or unlock track exists but isn't shown until later.
- **8:** offline growth or a daily goal, introduced in the first session with a plain "come back tomorrow" line.

**Cap `no_return_hook`** when there is nothing at all.

## 5. Cold start (10): does it work with 1-5 people online?

A new game launches small. The launched creature game, with ads and a YouTube audience, had about 400 players
over 4 days, so a
new game should expect single-digit concurrent players for its first weeks (inference from that number). A game
that needs a full server to be fun is empty for exactly the players who decide its future.
- **2:** needs 2+ real people to play at all, queues for an opponent.
- **5:** solo works but is clearly the lesser mode.
- **8:** fully fun alone; bots fill seats instantly; other players are a bonus.

**Cap `needs_two_humans`** when it can't be played without other real people and there are no bots.

## 6. Depth (10): what the player does in minutes 10-30, and why play another round

Evidence: benchmark session length median 9.8 min (under 7 is poor); playtime per day median about 15 min.
- **2:** one gimmick that is used up in a few minutes ("chess with guns" curiosity).
- **5:** a repeatable round with some progression (unlocks, ranks).
- **8:** rounds that play out differently each time, plus progression, plus a social reason (friends, ranking).

## 7. Scope (8): can it be built well in the budget, first 2 minutes first?

The launched creature game built close to 200 species in two weeks and most players saw one zone. Score whether the plan can make the
first 2 minutes excellent before any breadth, using the pipeline that exists (create-roblox-game's stage list).
- **2:** the fun needs lots of content or unproven tech (custom physics, a new genre the pipeline can't build).
- **5:** buildable, but the core needs one hard system (netcode, physics, AI opponent).
- **8:** small core, mostly proven tooling, content can be added after launch.

## 8. Discovery (8): would a player click it?

Evidence: the thumbnail formula from the launch lessons (one clear verb, avatar plus one big subject, bright, almost no
text; every claim true in game) and the parent's own thumbnail and title.
- **2:** the idea takes a sentence to explain; nothing to show in one image.
- **5:** clear title, but the image looks like every other game in the genre.
- **8:** the title and one image explain it instantly and promise something the first minute delivers.

## 9. Monetisation (7): what does a player buy, and when do they first want to?

The launched creature game made 0 purchases from 400+ players. Benchmarks: daily payer conversion under 0.3% is poor.
- **2:** nothing natural to sell, or selling it breaks fairness (pay-to-win in a 1v1).
- **5:** cosmetics or a pass that fits, but no early reason to buy.
- **8:** a cheap first purchase that makes sense in session 1 (a starter pack, a fun power) and a price ladder.

## 10. Risk (8): Roblox rules, age rating, IP, known technical traps

Check the actual rules, never from memory: Roblox Community Standards and the content maturity questionnaire
(guns and blood move the rating; alcohol needs 18+ Restricted; gambling-like paid randomness needs odds shown).
IP: using a trademarked name (an anime, a sport league) or a parent game's exact name and look.
Technical: the launch's traps (remotes created on first use, streaming before ReplicationFocus moves, UI built twice).
- **2:** the core hits a rule or needs an 18+ rating; or depends on someone else's IP.
- **5:** a fixable concern (a rating bump, a risky name).
- **8:** nothing found after checking.

**Cap `rules_risk`** when the core breaks a rule or needs Restricted.

---

## Verdict bands (score.py)

| Total | Verdict | What it means |
|---|---|---|
| 85+ | STRONG | Build it. Expect this to be rare. |
| 70-84 | GOOD | Build it, fixing the low dimensions first. |
| 55-69 | VIABLE, WITH RISKS | Only with the changes. As it stands it most likely underperforms. |
| 40-54 | WEAK | Don't build it as it stands. |
| < 40 | BAD | Don't build it. It fails on the basics. |

The bands are my judgement, not a measured scale: no dataset links a pre-build score to launch results yet. Every
audit that goes on to launch is a chance to calibrate. Record the score in the game's design folder, and when
roblox-game-health has a week of data, note in `references/calibration.md` whether the verdict held.
