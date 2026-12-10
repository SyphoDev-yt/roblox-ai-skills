---
name: roblox-game-ideas
description: One command for Roblox game suggestions that are likely to perform, pulled from the market as it is TODAY. Scans every Roblox chart live (Top Trending, Up-and-Coming, all 16 genre charts) plus Steam breakouts and viral YouTube/TikTok game clips with a Roblox port check, plus memes from the last 1-3 days with a check for Roblox games already using them, finds the games breaking out and the genres letting new games in, groups them into niches, deep-scans each niche and drops anything past its peak (only INFANCY / early GROWTH survive), then designs an idea for each survivor and runs the full game-feasibility audit on it. Returns a ranked shortlist with scores, life-cycle stage, evidence with pull times, and the traps to avoid, and remembers past runs so it can say what changed since last time. Use whenever the user says "give me game ideas", "game suggestions", "what game should I make next", "what should I build", "what's trending / emerging on Roblox", "scan the market for ideas", "find me a game that will do well", "emerging markets", "what's trending on Steam / TikTok / YouTube that could work on Roblox", "follow Steam and social media trends", "what memes are trending", "meme game ideas", runs /roblox-game-ideas, or asks for up-to-date ideas - even if they say nothing else. Not for auditing one idea they already have (that is game-feasibility) or researching one named niche (roblox-market-research).
---

# Roblox game ideas: what to build next, from today's market

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

One skill you can just say, that gives UP TO DATE game suggestions likely to perform. It chains these pieces
into one run:

| Stage | Tool |
|---|---|
| 1. What is breaking out now | `scripts/trend_scan.py` (this skill) |
| 1b. Off-platform leads: Steam + social | `scripts/steam_scan.py` (this skill) + an optional social check |
| 1c. Memes from the last 1-3 days | `scripts/meme_scan.py` (this skill) + free TikTok tag pages |
| 2. Niche deep scan | `roblox-market-research/scripts/market_scan.py` |
| 3. Life-cycle stage (emerging only) | `roblox-market-research/scripts/lifecycle.py` |
| 4. Feasibility score + success profile | `game-feasibility/scripts/score.py`, `success_profile.py` |
| 5. Memory between runs | `data/snapshots/`, `data/steam_snapshots/`, `data/meme_history.json`, `data/ideas_log.md` (this skill) |

Say the paths as `MR = ~/.claude/skills/roblox-market-research/scripts`, `GF = ~/.claude/skills/game-feasibility`,
`ME = ~/.claude/skills/roblox-game-ideas`. Always `PYTHONUTF8=1` on Windows.

**A fresh install has no `data/` folder.** That is normal: the first run has nothing to compare with, says so
("no earlier snapshot"), and creates `data/` as it goes. The second run onwards shows movers and what changed.

## The non-negotiables (read `references/house_rules.md` in full before step 2)

1. **Every number is pulled in this run.** Never quote a player count from memory, from the log or from an
   earlier run, except as "was X on <date>" next to today's number.
2. **Emerging only.** Only INFANCY or early GROWTH niches are pitched. MATURITY / DECLINE go in "traps", however
   big the numbers.
3. **Deep read before pitching.** Every niche that reaches the shortlist had a 6+ query, 3-page scan and every
   matching row read. Say how many rows were read. (Sub Descent was pitched at 70.5 from 14 of 148 rows and was
   dead. Never again.)
4. **Copy the genre, not the game.** A suggestion is a new game in a rising format with a twist the format's games
   lack, never a re-skin of the leader.
5. **Fewer good ideas beat a full list.** If only one idea scores VIABLE or better, show one. If none do, say
   "nothing worth building came out of today's market" and show the closest. Never pad to a number.
6. **Honest scores.** game-feasibility's anti-bias rules apply in full (stranger's pitch, no evidence no credit,
   score what ships). Any content value of an idea (a video, a post) is never part of its score.

## Step 0: context (2 minutes)

- Read `data/ideas_log.md` if it exists: what was pitched before, what was ruled out and why, what the user kept
  or built. An idea already ruled out comes back only if today's data contradicts the reason, and the report
  says so. No log yet means this is the first run.
- Read `references/house_rules.md`.
- Note what the user is already running (their live games, listed in `LOCAL.md` or their own notes): don't pitch
  a copy of their own live game, and say when an idea could reuse code they already have.
- **Assumptions, unless the user says otherwise:** a game built solo with the create-roblox-game pipeline, first
  version in about 2 weeks, all ages, no licensed IP, launched with little or no ad budget. If they name a
  different brief ("for a team", "a big game", "a genre I like"), use their brief and say so at the top.

## Step 1: the trend scan (live, ~3 minutes)

```bash
mkdir -p <run>   # <run> = ME/data/runs/<YYYY-MM-DD> (kept), not the scratchpad
PYTHONUTF8=1 python ME/scripts/trend_scan.py --out <run>/trends --rotrends 25
```

It writes `trends.md` / `trends.json` and saves a snapshot, so the next run can show movers. Read ALL of
`trends.md`: the breakouts table, every breakout description, genre openness, and movers (if there is an earlier
snapshot). If it prints WARNING, re-run before using it.

What to look for:
- **Young games with lots of players** (under 60 days, 1,000+): a format that new games can win right now.
- **now/peak near 1** (RoTrends): still rising or at its peak. Under 0.4: already past it.
- **Genre openness:** a genre chart where young games hold 30%+ of players is letting newcomers in. One under 10%
  is owned by old games: don't pitch into it unless a niche inside it is clearly new.
- **Movers since last run** (30%+ only): what is rising this week, and what fell off.
- **Several different young games sharing one format** = a format wave (good if it is early, a trap if there
  are already 20+ copies).

## Step 1b: off-platform leads, Steam + social (~10 minutes)

The finding that shapes how to use it: **Steam and social hits get copied onto Roblox within days, straight
copies die, and loops ADAPTED to a working Roblox format win** (Dressmaker: 16 Roblox ports in 2 weeks, best 445;
Rat Game: a Roblox copy with an AI chef shipped on the Steam launch day and peaked at 46; snowball games 2% of 58
reach 100 despite a 4.4M-view reel. Versus Half Sword -> Half Punch 29.5k, Bodycam -> RO-CAM 7.6k). So the output
of this step is LEADS for step 2, never ideas on their own.

1. **Social first (optional).** If you have the vidIQ MCP connected (5 credits a call), run `vidiq_balance`
   (free) and spend at most 4 calls, fewer if the balance is low: `vidiq_trending_videos` long-form "new indie
   game" (sortBy recentVph, last 3 weeks); `vidiq_outliers` "viral Steam indie game with friends" (thisMonth);
   `vidiq_trending_videos` short "roblox new game" (last 2 weeks); `vidiq_instagram_tiktok_outlier_search` for
   indie gameplay clips (audience: gamers 10-20). Without it, browse YouTube's trending gaming and TikTok tag
   pages by hand. Note every game whose clips break out at 10x+ the channel's usual views. Say in the report
   what the social check covered (and any credits spent).
2. **Steam + port check:**
   ```bash
   PYTHONUTF8=1 python ME/scripts/steam_scan.py --out <run>/steam \
     --add "<game seen on social>" ... --extra "<Steam name>=<loop words>|<more>"
   ```
   It pulls Steam popular-new, top sellers, most played and SteamSpy, keeps indie breakouts (last 120 days, <= $25,
   not MMO, plus most-played risers under a year old), searches Roblox for each by its own name, and labels it
   UNPORTED / COPIES / PORTED-HIT. It saves a snapshot so the next run lists what's new. **Read the listed ports**:
   the match is a name heuristic.
3. **What counts as a lead:** a Steam or social game whose LOOP fits a Roblox format that is winning in today's
   trend scan, and that is UNPORTED or only has dead COPIES. The idea must be the adaptation (Half Sword ->
   battlegrounds), not the port. Before pitching, deep-scan the loop in step 3 like any niche, and always search
   the game's own name on Roblox too: a scan that searched loop words only once missed a dead Roblox copy of the
   very game it was looking at.
4. Skip social hits that need VR, real-name IP, 18+ content or a full server of friends.

## Step 1c: memes from the last 1-3 days (~5 minutes)

Memes popular RIGHT NOW, **1-3 days old at most**, because a meme that has been active for a week likely has a
bunch of games already. Freshness is the whole point of this step, so anything older than 3 days is never
pitched as a meme idea, however big it is.

1. **Social first, free route.** Short-form is where kids' memes start, and Know Your Meme only writes them up days
   later. In a browser, open the TikTok tag pages `tiktok.com/tag/meme`, `/tag/robloxmeme` and `/tag/trend`,
   and note the clips 3 days old or less with high views (if you have a reference-scouting skill with a social
   stats script, use it to read the dates and views). vidIQ (`vidiq_instagram_tiktok_outlier_search`, last 3
   days, audience 10-20) is an optional extra, counted toward step 1b's 4-call budget. Note each meme or sound
   that breaks out, by its own name.
2. **The scan:**
   ```bash
   PYTHONUTF8=1 python ME/scripts/meme_scan.py --out <run>/memes \
     --add "<meme seen on TikTok/Shorts>" ... --extra "<meme>=<roblox query>|<query>"
   ```
   It reads Know Your Meme (popular now, newest entries, newest "what's up with the ___ meme" explainers) and
   Google's daily search spikes (US, GB), dates each meme by the EARLIEST of its publish date and the first run that
   ever saw it (`data/meme_history.json`, created on the first run), and labels it FRESH (<= 3 days), WARM (4-7)
   or STALE. For every fresh or warm meme it searches Roblox by the meme's words and labels it UNTAKEN, TAKEN-NEW
   (games made in the last 7 days: the race has started) or TAKEN. Google spikes are mostly news: pick out any
   memes by hand and re-run with `--add`. **Optional Reddit pulse:** if you have a separate reddit-fetch style
   skill that reads the Arctic Shift archive, the scan lists the most-commented posts of the last 2 days in
   r/memes, r/dankmemes and r/OutOfTheLoop (it looks for `~/.claude/skills/reddit-fetch/scripts/reddit.py`, or
   the path in the `REDDIT_FETCH_SCRIPT` environment variable; window `--reddit-days`, off with `--no-reddit`).
   Without it the report says the pulse was skipped. Post titles are not meme names, so pick the memes out by
   hand and re-run with `--add`. Never read reddit.com directly or get past its block: it refuses bots, and that
   would be bot-detection evasion. If the scan prints WARNING, re-run before trusting a label.
3. **Read before believing.** The Roblox match is a word heuristic: open the listed games. A KYM date is a floor on
   a meme's age, never its start, so a meme KYM calls 1 day old may have been on TikTok for a week; search its name
   on Roblox by hand too.
4. **What counts as a lead:** FRESH, UNTAKEN or TAKEN-NEW with nothing at 1,000, and something a 9-15 year old
   would recognise (a sound, a phrase, a character, a dance), not adult Twitter discourse. Drop memes about real
   people (gossip, likeness) or someone else's IP (a GTA 6 character, a show), and anything sexual or political:
   the house rules forbid them.
5. **A meme is a hook, never a game.** Pass a lead to step 2b as the FANTASY half of a combination: the meme
   becomes the theme or payoff of a loop that is live in step 1 (meme + "+1 every second", meme + "steal a ___").
   Speed decides it: a meme game has to ship while the meme is still alive (days, not 2 weeks), so it only
   counts when it can reuse a loop the user already has built. Say that in the idea, and score scope and the
   day-2 hook honestly: a meme fades, so the game needs a loop that outlives it.

## Step 2: group into candidate niches (judgement, ~5 minutes)

From the breakouts and the step 1b and 1c leads, write a table of 8-12 candidate NICHES. A niche is a format (the core loop), not a game or a
theme: "throw X for Y", "steal a ___", "+1 ___ every second", "draw it to life", "bridge engineering". For each:
the games in it from the scan (name, players, age), why it might be emerging, and one line on what a twist could
be. Sort by promise: several young games doing well beats one giant (one giant holding 80%+ means it owns the
niche).

Drop straight away, and list in "traps" with the reason:
- niches already ruled out in `ideas_log.md` where today's data does not contradict the reason;
- formats that need things the house rules forbid (licensed IP, Restricted rating, real PvP with no bots as the
  only mode, gambling for Robux);
- the giants' own genres (Brookhaven RP, Blox Fruits-style RPG) unless a clearly new niche sits inside them.

## Step 2b: breakout combinations (~10 minutes)

The goal is trend starters, not copies. Step 2 finds niches to enter; this step finds pairs nobody has made.
Snipe For Animals (122,107 playing at 18 days) is the model: the live Throw Food For Animals loop with the
sniper fantasy as its verb.

1. **Live loops:** from step 1, the formats whose leader is under ~90 days old and still holding players. Write
   each as a verb and a payoff ("throw far = rarer animal, pen earns"; "steal and run back"; "+1 every second").
2. **Proven fantasies:** things kids already want that have their own 1,000+ games in OTHER formats (sniping,
   fishing, archery, parkour, being a giant, driving, cooking...). Take them from the charts in step 1.
3. **Cross them** and keep only the NATIVE pairs, where the fantasy becomes the loop's verb or payoff (sniping in a
   distance loop, fishing in a cast-far loop). Drop decorative pairs (only the reward changes: that's a re-skin)
   and clashes.
4. **Untried check:** one scan per pair, using the fantasy's words plus the loop's words. Drop any pair that already
   has a game, and note which ones do: it means the mutation is happening now.
5. **The family's mutation record:** `MR/mutations.py` on the loop's scan. If no mutation in the family has
   reached 1,000, the loop may not take mutations; say so.
6. Pass the best 2-3 untried native pairs to step 4 as `"kind": "combination"`, alongside the niche ideas. The
   report gives combinations their own heading, so they never get buried under niche ideas.

## Step 3: deep scan + life cycle, top 5-6 niches (~4 minutes each, ONE AT A TIME)

For each niche, in order, never in parallel (Roblox rate-limits):

```bash
PYTHONUTF8=1 python MR/market_scan.py --query "<a>" --query "<b>" ... (6-8 queries) \
  --match "<regex>" [--leader <leader universe>] --pages 3 --top 400 --out <run>/market_<niche>
PYTHONUTF8=1 python MR/lifecycle.py <run>/market_<niche>.json --about "<the format's own words>" \
  --out <run>/lifecycle_<niche>.md
```

- Read every row lifecycle prints. Exclude games that matched by name but aren't the format (`--exclude`), and
  re-run so the numbers are right.
- Check the leader with the trend scan's now/peak, or RoTrends (`rotrends.com/game/<universe>`) if it wasn't in
  the top 25. A leader falling week on week is not emerging, whatever the stage heuristic says.
- **Keep only INFANCY and early GROWTH.** Everything else goes to traps with its stage and evidence.
  The stage judges re-skins. Before trapping a crowded family, run `MR/mutations.py`: if its mutations are
  breaking out (any at 10,000), the family is a trap for re-skins and a source for step 2b, and both go in the
  report.
- Stop scanning when you have 3-4 survivors, or after 8 niches. If none survive, say so plainly; that is a
  valid result.

## Step 4: design one idea per surviving niche

For each survivor, design the most promising game a solo builder could ship there:
- the format's proven loop + ONE twist none of its games have (from the descriptions you read);
- a specific hook kids already want (not "Monster", "Anime", "Magic");
- the house must-haves: core action in 10 s, a guaranteed win in 60 s, fully fun alone, a day-2 hook shown in
  the first 2 minutes, a cheap first purchase, a title that says what you do, one image that shows the fun;
- a name and a one-line pitch.

## Step 5: feasibility on each idea (the full rubric, compact report)

Run game-feasibility's method on each idea: the first-2-minutes script, all ten dimensions with evidence from
this run's scans, caps, changes. Write `<run>/<idea>/audit.json` and `profile.json`, then:

```bash
python GF/scripts/score.py <run>/<idea>/audit.json --out <run>/<idea>/scorecard.md
PYTHONUTF8=1 python GF/scripts/success_profile.py <run>/<idea>/profile.json \
  --market <run>/market_<niche>.json --out <run>/<idea>/success.md
```

Then one disconfirmation web search per idea ("<format> roblox", "<leader> dying / copies"), and report what it
found, including "nothing". Only ideas at VIABLE (55+) or better, as they stand or with changes costing S/M, go in
the suggestions. The rest go in "near misses" with their score.

## Step 6: the report (chat + `<run>/report.md`)

Keep it readable on a phone. Verdict first.

```
# Game ideas, <date> (market pulled <UTC times>)
<1-2 sentences: how many ideas survived, the best one, and how the market moved since the last run.>

## 1. <Idea name>: <score>/100 <VERDICT> now -> <forecast> with changes. Stage: <INFANCY/GROWTH>. Profile <N>%
<pitch in one line>
- Why now: <the rising evidence, numbers with pull time>
- Room: <competitors, cohort line, leader share>
- The twist: <what none of the niche's games do>
- First 2 minutes: <10 s / 60 s / 2 min in one line each>
- Biggest risk: <the likeliest cause of death>
- Must-do changes: <the 2-3 changes that make the forecast>
(repeat for each idea, best first; 1-4 ideas)

## Breakout combinations   (loop + fantasy, fit, untried scan, the family's mutation record, score, forecast)
## Near misses   (idea, score, the one reason it fell short)
## Traps right now   (niche, stage, the evidence: big now but past it, saturated, or owned by one game)
## What changed since <last run date>   (movers, ideas from last time that rose or died; "first run" if none)
## Off-platform leads   (Steam/social games worth watching: port status, why they are or aren't a lead; what the social check covered)
## Fresh memes   (each FRESH meme: age, source, Roblox label with the games found, lead or why not)
## Limits   (pull times and day of week, queries/pages/rows read, tracker data used, what wasn't checked)
```

Then:
1. Append a dated block to `data/ideas_log.md` (create it on the first run): each idea with score/stage, each
   trap with its reason. Keep it short; it is the memory the next run reads.
2. If you keep a notes system (the pack has a memory skill for this), stage a capture note there. Not final until the user
   picks an idea.
3. If the session can publish a shareable page and the report has 2+ ideas, offer one in one line.

## Modes

- **Default (no words):** the full run above. Expect 30-60 minutes; say at the start roughly how long.
- **"quick" / "just the trends":** steps 0-3 only. Report the surviving niches with stage and evidence, clearly
  labelled UNSCORED, no feasibility.
- **"in <genre>" / "for <brief>":** filter step 2 to that genre or brief; everything else the same.
- **"again" / "what changed":** a full run; lead the report with the movers and what happened to last run's ideas.
- **"steam" / "social" / "what's viral off Roblox":** step 1b only, then deep-scan the best 2-3 leads (step 3) and
  score any that survive. Lead the report with the port table.
- **"memes" / "what's trending meme-wise":** step 1c only, then step 2b on the fresh leads against today's live
  loops (needs a quick step 1 trend scan) and score any that survive. Lead the report with the fresh-meme table.
- **No vidIQ credits or connector:** run steam_scan.py alone, check social by hand if you can, and say what the
  social check skipped.

## Why each piece is here

- **The trend scan is the discovery step.** Search (market_scan) only answers questions you already thought to
  ask. The charts show what is actually breaking out, including formats nobody would have guessed (Throw Food
  For Animals, Steal An Egg).
- **Genre openness** turns "what's popular" (useless: old giants) into "where new games are getting in".
- **Steam + social (step 1b)** sees a loop before it reaches the Roblox charts. Its port check exists because the
  danger is the opposite of what it looks like: by the time a game is viral, a straight Roblox copy has often
  already shipped and died, and pitching another one is pitching a corpse (Rat Game).
- **Snapshots** make the second run better than the first: real week-on-week movement from the API instead of
  a tracker site.
- **The log** stops the skill re-pitching the same dead ideas every run, and is the start of calibration: when
  you build one, its launch numbers go into `game-feasibility/references/calibration.md`.
