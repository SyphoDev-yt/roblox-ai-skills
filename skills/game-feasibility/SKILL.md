---
name: game-feasibility
description: Brutally honest feasibility audit of a Roblox game idea, before or after it is built - every reason it would NOT perform, scored out of 100 on ten weighted dimensions (demand, room against competitors and failed copies, the first 2 minutes, a day-2 hook, cold start with few players online, depth, scope, discovery, monetisation, risk), with hard caps for fatal flaws, a plain verdict (BAD / WEAK / VIABLE / GOOD / STRONG), and the specific changes that would raise the score. Grounded in live Roblox market data (runs roblox-market-research), the analytics benchmarks, and the lessons a launched creature-collection game taught (1-3 minute visits, 0 purchases, an offline-growth hook few players found). Scores breakout COMBINATIONS (a proven loop + a proven fantasy from another niche that nobody has combined yet, like Snipe For Animals) on their parents, fit and the family's mutation record, instead of rejecting them for having no cohort. Use whenever the user asks "is this a good game idea", "would this do well", "rate my idea", "should I make X", "feasibility", "audit this game", "be honest", "why wouldn't this work", runs /game-feasibility, or pitches a game concept - even a one-liner like "Illegal Chess, like Illegal Football but chess" - or says "combine X and Y", "trend starter", "breakout game", "not a copy". If the game is already live, it also uses roblox-game-health's real numbers.
---

# Game feasibility audit

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

The brief behind this skill: "a massive audit of reasons the game wouldn't perform. Brutally honest,
without bias. If it's bad, tell me it's bad. Suggest changes that would improve the score."

So the audit's job is to find the reasons it fails. It is not to encourage. A friendly audit is worse than none,
because the cost of a bad idea is two weeks of building (a launched creature-collection game) followed by players
who leave in 2 minutes.
Saying "this is bad" early is the most useful thing this skill can do.

## Why bias creeps in, and the rules that stop it

The idea comes from the person you work for, it may also be content for their channel, and the model wants to
be agreeable. Each
of these inflates a score in a known way:

1. **Content value is not the game.** "Can AI make Illegal Chess?" may be a great video and a dead game. Score
   the game on its own. If the idea has content value, give it its own short section, outside the score.
2. **Score the idea as a stranger's pitch.** If a random developer posted this on the DevForum, would it get the
   same score? If not, the difference is bias.
3. **No evidence, no credit.** A dimension without evidence scores 3 or lower. A 6+ needs a cited item, and
   score.py refuses the file otherwise.
4. **Score what would ship, not what could be added.** "We could add a daily reward" scores as no daily reward.
   It goes in the changes table, where it raises the forecast instead.
5. **Score every dimension before adding up.** Never adjust a dimension after seeing the total. That's anchoring
   to a number you like. score.py does the sum, so there is nothing to nudge.
6. **Base rate first.** Before arguing why this idea is special, state how ideas like it usually do: the copy
   cohort, the base genre's median game, your own launches (`references/calibration.md`) and the launch lessons
   (step 3). Most Roblox games get almost no players.
7. **Say the verdict first and plainly.** "This is a bad idea as it stands" is a full sentence. Don't hedge it into
   "has some challenges".

And one bias in the other direction, which these rules caused (2026-12-02):

8. **"Nobody has done this" is not evidence against it.** Rules 3 and 6 judge an idea by the games like it. A
   combination nobody has made has no such games, so it used to score as "no evidence", and the skill could
   only approve copies. Snipe For Animals (the Throw Food For Animals loop + the sniper fantasy) reached 122,107
   playing in 18 days, in a family the idea runs had just called a trap. A combination is judged on its parents,
   the fit, the scan showing it's untried, and the family's mutation record (step 1b). That evidence is held to
   the same standard as a cohort's, and the breakout base rate is still stated (most mutations fail).

## Step 1: pin the idea down

**First, look for an existing brief.** Search your games folder (set in `LOCAL.md`; create-roblox-game uses
`ROBLOX_GAMES_HOME`, default `~/Projects/Roblox-Games`) for `<Name>/` (design/game.json, HANDOFF.md,
design/scorecard.md) and any notes you keep for a project of that name, and audit the plan as written there.
A named game was once audited as an assumed version (50 WEAK) while a full plan and a mostly built game existed;
the real plan scored 68.4 to 73.3. Auditing a guess when a plan exists misses most of what the game is.

Only when no brief exists, write, in 3 to 6 lines: the core verb, the fantasy, a session from join to leave,
solo or multiplayer, and the hit it riffs on (if any). If something important is missing (solo or 1v1?
turn-based or real-time?), **don't ask**. Audit the most likely version, say that no brief was found and which
version you assumed, and if a different version would score very differently, give that score as one line too.

"The most likely version" is the pitch taken literally, plus what its parent hit already ships (Illegal Soccer
has items, so "Illegal ___" has items). Anything the pitch doesn't mention and the parent doesn't have (bots, a
daily reward, a tutorial) is missing, and goes in the changes table. This is what rule 4 means by "what would
ship".

## Step 1b: is it a copy, a twist, or a combination?

The goal is usually a breakout game, a trend starter, not another copy. So name the idea's kind before scanning:

- **Copy / re-skin:** an existing loop with only the reward or theme swapped (Throw Food For Clowns).
- **Twist:** an existing niche plus one new feature (Illegal Chess).
- **Combination:** a proven LOOP from one niche + a proven FANTASY from another, never combined. Name the loop
  (its verb and payoff: "throw far = rarer animal, pen earns") and the fantasy (sniping, fishing, archery), then
  say whether the fantasy is **native** (it becomes the loop's verb or payoff), **decorative** (only the reward
  changes, which makes it a re-skin) or a **clash**.

For a combination, step 2 has three extra scans: the loop's family (then `mutations.py` to split re-skins from
mutations), the fantasy's own games across formats, and an untried scan for the pair. Score demand and room
with the combination anchors in `references/rubric.md`, and write `"kind": "combination"` with its block in
audit.json; score.py checks the evidence.

When the user brings a loop and asks what to do with it, or asks for a breakout, list 3-5 native combinations for
it (a fantasy from another chart that IS the loop's verb), check each for untried, and audit the best two.

## Step 2: the market evidence

Run **roblox-market-research** (its four groups: direct, parent, copies, base genre). It writes
`market_<group>.json` files. Use them for demand, room and discovery. Live API numbers only, each with its
pull time.

- **Run the scans one after another, never in parallel.** Roblox rate-limits, and a scan whose lookups failed
  says WARNING at the top. Don't score from a scan that says that: re-run it.
- **Deep read and life-cycle stage first (roblox-market-research step 3b).** Read every matching row, list every
  near-exact competitor including dead ones, and run `lifecycle.py`. A niche at MATURITY or DECLINE (a former
  wave of old games with big visits and few players now) scores room 3 or lower, and the idea is not pitched as
  an opportunity. The rule: only emerging niches, and never present an idea before this step.
  **A crowded family is not automatically a trap.** The stage judges the family's re-skins. A native combination
  of a live loop is judged by the family's mutation record and the loop leader's trend (rubric, combination
  section). It's blocked only when the loop itself is falling.
- **Fix the copy cohort by hand before using it.** A name filter catches games that share the word but not the
  formula ("Illegal Fishing" is not an Illegal Soccer copy). Read the descriptions, then re-run with
  `--exclude <universe id>` for each one that isn't really a copy, so the cohort numbers are recomputed. Say
  in the report which ones you excluded and why.

## Step 3: the house evidence

Read before scoring:
- `~/.claude/skills/create-roblox-game/references/lessons_from_a_launch.md` (the checklist at the end)
- `~/.claude/skills/roblox-game-health/references/benchmarks.json` (D1, session, playtime, conversion bands)
- `references/calibration.md` in this skill, for how earlier verdicts turned out

**If the game is already live,** run **roblox-game-health** too and score from the measured numbers. They
replace forecasts: a measured D1 under 8% puts the day-2 hook at 3 or lower whatever the design says. A sample
too small to rate is "too early", not a good score.

## Step 4: write the first-2-minutes script

Before scoring, write what the new player sees and does at 10 s, 30 s, 60 s and 2 min, on a phone, with nobody
else online. Most fatal flaws show up here (a queue, a rules screen, a loss), and it's dimension 3, the heaviest.

## Step 5: score, cap, sum

Score each dimension using the anchors in `references/rubric.md`. The anchors are 2, 5 and 8, and any whole
number between them is fine where the evidence sits between two anchors. For each, write one line of why and the
evidence items. Mark the caps that apply. Then write `audit.json` (format in score.py's docstring) and run:

```bash
python <skill>/scripts/score.py <folder>/audit.json --out <folder>/scorecard.md
```

Save the files in the game's `design/` folder if it has one, otherwise the scratchpad.

## Step 5b: the success profile percentage

The score says how the idea does on each dimension. The success profile says how close it is to the perfect
idea: every trait today's hits share, and none of the failure versions (`references/success_profile.md`, 17
traits, weights summing to 100). Answer each trait yes / no / bad in `profile.json`; the market traits can be
filled from the scans:

```bash
python <skill>/scripts/success_profile.py <folder>/profile.json --market <folder>/market_<format>.json \
  [--theme-market <folder>/market_<theme>.json] --out <folder>/success.md
```

Report it as "matches N% of the success profile", next to the score. It isn't a chance of success until
`calibration.md` shows what share of high-matching launches reached 1,000 players. Its "missing" list is the
quickest read of what to change, because each line says how many points fixing it is worth.

## Step 6: red team, then changes

- **Why it would fail:** the 3-5 likeliest causes of death, most likely first, each tied to a dimension and its
  evidence. This is the core of the audit. Make it specific: "a new player queues for an opponent nobody else is
  online to be" beats "multiplayer is risky".
- **What is genuinely good:** short and honest. If nothing is, say that.
- **Changes:** each one specific enough to build, mapped to the dimensions it moves (and any cap it lifts), with a
  cost (S / M / L). Put them in `audit.json` so score.py prints the forecast. The forecast is labelled as one:
  the changes haven't been built or measured. Be honest about what a change costs: if it adds a hard system
  (bots, netcode), move scope down in the same change.
- If even the forecast stays under 55, say so: **"no change I can find makes this a good game"**. Then name the
  nearest variant that keeps what the user liked about the idea, and score it with a second `audit.json`, so the
  better option comes with a number and not just a hunch.

## The report (posted in chat, and saved as `report.md` beside the scorecard)

```
# <idea>: <score>/100, <VERDICT>. Matches <N>% of the success profile
<2-3 sentences, verdict first, in plain words. If it's bad, "This is a bad idea as it stands" is the opener.>

## Scorecard          (score.py's table, with caps)
## Why it would fail  (ranked)
## What's good
## Changes that raise the score  (table, then "After changes: N/100, VERDICT (forecast)")
## As content         (optional, separate from the score: one or two lines)
## Evidence and limits (what was pulled when, what wasn't checked, what would change the verdict)
```

Keep it readable on a phone: short sections, tables, no walls of text.

## After the audit

- If the idea becomes a game, save the scorecard in its `design/` folder. create-roblox-game's plan should
  answer every dimension under 5.
- When the game has a week of live data, add a row to `references/calibration.md`. That's how the bands earn trust.
