---
name: roblox-market-research
description: Live market research for a Roblox game idea or genre. Finds out whether it has been done, who the real comparables are (live players, visits, like %, age, update recency), whether copies of the hit it riffs on actually worked (the cohort base rate), how concentrated the niche is, and what the gap is. Every number comes from Roblox's own APIs, pulled now, never from memory. Use whenever the user asks "has this been done", "is there a game like X", "how is X doing", "is this genre saturated", "who are the competitors", "what's trending on Roblox", wants a genre compared or a game idea researched, or names a game idea (Illegal Chess, a "but with guns" twist, a copy of a hit) - even if they don't say "market research". game-feasibility runs this as its first step; create-roblox-game's research section can too.
---

# Roblox market research

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

The job is a market read that holds up: what exists, how it is doing, and whether games like this one work.
Two mistakes are common, and the method is built to stop them:

- **Judging a niche by its hit.** One game at 40K players says the audience exists. It says nothing about whether
  a new game in that niche gets any of it. The cohort base rate (how the games that came *after* the hit did)
  answers that question, and it is usually much worse.
- **Numbers from memory or a blog.** Live players, visits and dates come from Roblox's API, pulled in this
  session. Tracker sites (RoTrends, RoWatcher) are only for history the API doesn't give (peak players, a
  trend line), and they disagree with each other, so say which one and when.

## Step 1: write the idea down in one line, then name the four groups

| Group | What it is | Example: "Illegal Chess" |
|---|---|---|
| **Direct** | The same concept, under any name | chess with cheating / fighting / guns |
| **Parent** | The hit the idea riffs on, if any | Illegal Soccer |
| **Copies** | Others that used the parent's formula | Illegal Basketball, Illegal Boxing... |
| **Base genre** | The plain version of the activity | normal chess games |

Each group answers a different question: is it done (direct), is there demand (parent and base genre), and does
riding the trend work (copies).

## Step 2: scan, one run per group

```bash
PYTHONUTF8=1 python <skill>/scripts/market_scan.py \
  --query "<literal idea>" --query "<synonym>" --query "<twist word>" \
  --match "<regex on names>" [--leader <parent universe id>] --out <folder>/market_<group>
```

- **Queries:** 4 to 8 per group. Use the literal name, synonyms, how a kid would type it ("chess but you can
  cheat"), the twist word on its own, and the parent's name. One query samples one corner of the search index.
- **`--match`** filters by game name, because omni-search mixes in unrelated popular games. Too tight and you
  miss direct competitors with odd names. Read the unfiltered top results once before you tighten it.
- **`--leader`** turns on the cohort: every matched game created after the parent. Without a parent,
  `--cohort-days` (default 120) gives the "new games in this niche" cohort instead.
- It writes `<out>.md` and `<out>.json`. game-feasibility reads the JSON.
- **One scan at a time, never in parallel.** Roblox rate-limits. The script backs off and retries, but if a
  lookup still fails, the report starts with a WARNING. Re-run that scan before quoting any of its numbers.
- **Two groups can be one scan.** For chess, "direct" and "base genre" return the same games. Run it once and
  sort the games into groups by their descriptions (step 3).
- **`--exclude <universe id>`** drops a game that matched by name but isn't in the group (Illegal Fishing isn't an
  Illegal Soccer copy), and recomputes the numbers. Read the descriptions first, then re-run with the exclusions.

## Step 3: read the descriptions, not just the names

A game called "Chess with guns" might be a reupload, an abandoned test or the real direct competitor. The scan
prints each game's own description. Read it before you put a game in a group. Things worth noting:

- **Reupload, reset or "if this gets taken down"** in a description: the numbers may be inflated or broken.
- **Created very recently with lots of visits:** a fresh trend, or a game boosted by ads or a YouTuber.
  Check `visits/day`.
- **Many near-identical games created the same week:** a wave of copies, often AI-built. Saturation is rising.
- **Updated long ago and still holding players:** a durable audience. Updated weekly with 0 players: dying.

## Step 3b: deep read and life-cycle stage (mandatory before any idea is shown)

Two standing rules (learned after "Sub Descent" was pitched at 70.5 from the top 14 of 148 rows and
turned out to have three dead exact copies and a wave that peaked a year earlier):

1. **Deep scan first.** 6+ queries, `--pages 3`, `--top 400`, then read EVERY row whose name or description
   matches the idea. Never present an idea after reading only the top rows. Say how many rows were read.
2. **Emerging only.** Think of a niche as a technology life cycle: S-curve maturity, bell-shaped demand. Only
   INFANCY or early GROWTH may be pitched. A niche that was a trend a year ago is DECLINE, however good its numbers
   once were.

```bash
PYTHONUTF8=1 python <skill>/scripts/lifecycle.py <out>.json --about "<the idea's own words, regex>" --out <folder>/lifecycle_<group>.md
```

It lists every matching game, counts entrants by age window, flags former waves (old games with big visits and
few players now) and names a stage. Then confirm the leader's 7-day trend on RoTrends
(`rotrends.com/game/<universe>`): a leader falling week on week is not emerging. Put the stage next to the idea in
every report and drop anything at MATURITY or DECLINE.

## Step 3c: split a crowded family before calling it saturated

A family with 100+ new games can be closed to re-skins and open to mutations at the same time. On 2026-12-02,
in the "___ for Animals" family: re-skins (same verb, new reward) 5 of 27 at 1,000, none at 10,000; mutations (a
different fantasy as the verb: snipe, fish, shoot arrows) 10 of 74 at 1,000, **5 at 10,000** (Snipe For Animals
122,107). The idea runs had called the whole family a trap.

```bash
PYTHONUTF8=1 python <skill>/scripts/mutations.py <out>.json [more scans] --family "<regex>"   --verbs "<the family's verbs>" --reskin "<the parent's own verb+object>" --since <parent created>   --exclude <parent universe> --out <folder>/mutations_<family>.md
```

Report both rates. "Saturated" applies only to the kind whose rates are poor.

## Step 4: one disconfirmation search

Run at least one web search that tries to break the conclusion, for example "<idea> roblox", "<parent> dying",
"<parent> copies". Whatever turns up, report it, including "nothing found". It is cheap, and it is the step that
catches a wrong conclusion.

## Step 5: the report

```
## Answer
Has it been done (yes / no / partly, with the closest game), and the one-line market read.

## Direct competitors
## Parent and copies   (table + the cohort line: N games, how many reached 1,000 / 100 playing, 1M visits)
## Base genre          (the size of the plain-activity audience: the top game's players, the median)
## What it means       (my inferences, marked as inference)
## Limits
```

Rules for the report:
- **Every number says when it was pulled** (the scan prints UTC). Live players swing a lot with time of day.
- **Mark the strength of each claim:** "live API", "tracker site, unverified", "my inference".
- **Survivorship:** search only sees games that still exist and rank. The real copy failure rate is worse than
  the cohort line shows, so say so whenever the cohort line is quoted.
- **Limits:** how many queries and pages, what you didn't search, and anything you couldn't verify.
- If it feeds a decision, add "what would change this": for example a direct competitor found under a name not
  searched, or the parent's players falling by half.

## What this skill is not

- Not a verdict on whether to build. That is game-feasibility, which uses this read as its market evidence.
- Not a post-launch health check. That is roblox-game-health.
- No saved note unless the idea becomes a project. A one-off read stays in chat.
