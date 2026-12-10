---
name: roblox-game-health
description: Check how a live Roblox game is doing and what to fix - analytics AND the funnel, economy and mailbox from the live saves, always together in one check. Pulls real numbers (Roblox Open Cloud Analytics Query API + public counters), reads every live save read-only for the onboarding funnel by cohort, open liveops changes before/after, currencies, purchases and new feedback notes, rates retention (D1/D7/D30), session length, playtime, payer conversion, ARPDAU and Home play-through rate against researched benchmarks with sample-size honesty (95% ranges, "too early" until the data can support a verdict), gives an overall A-F grade, tracks Kids & Select progress (250 highly engaged players) and ad cost per play, and maps each weak metric to its likely cause and fix. Use this whenever the user asks how their game is doing, to check the stats / analytics / numbers, whether the ads or an update worked, why players aren't staying, the day-3 ad check, "rate my game", where players drop off, the funnels, the economy, purchases or player feedback - even if they only say "check the stats" or "check analytics".
---

# Roblox game health check

> **First time on this machine?** Read `LOCAL.md` in this folder. If it does not exist, run the
> `roblox-skills-setup` skill (or copy `LOCAL.template.md` to `LOCAL.md` and fill it in).
> `LOCAL.md` holds your paths and tool locations; it is yours and is never shared.

Answers three questions with evidence: **how is the game doing, how sure are we, and what should be done next.**

The bands come from a researched benchmark set (`references/ANALYTICS_BENCHMARKS.md`, 2026-10-21). Retention has
two independent sources (GameAnalytics, 500+ big Roblox games; Roblox's own example band). Monetisation and
play-through bands are largely inference and are labelled that way. Once a game has **100+ DAU**, Roblox's own
Benchmarks band in Creator Hub (similar games, 50th to 90th percentile) beats every band here, so read it then.

## Setup (once per game)

- **Your game's ids.** The universe id (Creator Hub > the experience > the URL, or the experience's settings),
  and optionally badge ids (a launch badge's award count is a good unique-player proxy). Pass the universe id as
  `--universe`, or set the `ROBLOX_UNIVERSE_ID` environment variable. Note both in `LOCAL.md`.
- **An Open Cloud key** with `universe-analytics`, `universe.analytics:read`, scoped to the experience.
  - A personal **user** key works for a group-owned game. Group keys didn't list `universe-analytics` on
    2026-10-21.
  - Store it yourself as the user environment variable `ROBLOX_ANALYTICS_KEY` (collect.py reads it; saves.py falls
    back to it). On Windows, `scripts/set_group_key.ps1 -Name ROBLOX_ANALYTICS_KEY` stores it from a masked prompt:
    `powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.claude\skills\roblox-game-health\scripts\set_group_key.ps1" -Name ROBLOX_ANALYTICS_KEY`
    On macOS or Linux, export it in your shell profile.
  - **A group key, for a group-owned game's data stores:** run `scripts/set_group_key.ps1` with no `-Name` to
    store it as `ROBLOX_GROUP_KEY`, beside the analytics key (it does not replace it). saves.py tries it first for
    Open Cloud data-store reads, because a group game's read and list scopes can sit on the group key.
    Both are run by you, in a terminal, never through the chat.
  - **Never take a key pasted in chat, and never print it.** If one is pasted, decline and point to the script.
  - **Ads scopes (optional):** add `ad.campaign:read` and `ad.billing:read` to the same key and collect.py reads
    the game's ad campaigns from the Ads Manager API (test). It only reads: never call its POST `/campaigns` or
    PATCH (create, pause, budget change). Those are the user's, in Ads Manager.
- **For the saves check (your DataStore names and save layout).** saves.py needs to know where your saves live
  and what is in them:
  - **The default schema is roblox-liveops'.** A game set up with roblox-liveops already has
    `design/liveops.json` with `place.universe_id`, `stores` (`Player`, `Feedback`, optional `Health`) and the
    funnels; each save carries the funnel ledger at `save.liveops.steps` (funnel name -> last step index,
    `_onboarding` for onboarding). saves.py reads all of that from the contract.
  - **`<game>/design/health.json`** adds what only you know: the save fields that are the economy and progress
    (`economy`, `progress`: name + a field path such as `currencies.Coins`; `a[]` walks a list, `|` joins paths),
    where purchases are kept (`purchases`), `cohorts` (release times that split the onboarding funnel),
    `ledger_path` if your ledger is not at `liveops`, and `"exclude_users": [<userId>]` to keep the developer's
    own saves out of every stat (always list your own account and any test accounts). Start from
    `templates/health.example.json`.
  - **A game without roblox-liveops** can still be read: put `universe_id`, `player_store` (the DataStore name),
    `onboarding_steps` (step keys) and optionally `funnels`, `feedback_store` and `log_store` in health.json. With
    no funnel ledger in the saves, you get only the economy and progress part.
  - The saves are read **through Studio** (the place open, the Studio MCP on; Edit, or a playtest's Server
    when one runs: never stop someone's playtest to get Edit).
  - **No Studio needed** once the key has the data-store scopes `universe-datastores.objects:list` and
    `universe-datastores.objects:read` (read only, never write; add them in Creator Hub > Open Cloud). Check the
    first cloud result against a Studio run.

## Run - ALL THREE, every time

"Check the stats", "check analytics" or any health question runs all three and answers them in one message,
so the funnel and economy never have to be asked for separately.

```bash
python <skill>/scripts/collect.py --universe <id> --out <game>/work/stats/snapshots --badge Founder=<badgeId>
python <skill>/scripts/rate.py <game>/work/stats/snapshots --hep <highly engaged count> [--ad-spend <credits> --ad-plays <n>]
python <skill>/scripts/saves.py <game>
```

**The fast read, `saves.py <game> --log`.** The full read is one GetAsync per save inside Studio's budget (~100-165 a minute once the banked budget is gone; Open Cloud is capped at 300 a minute a game), so it grows with every player: 6,400 saves took over an hour. A game with a HealthLog (`src/server/Liveops/HealthLog.luau`: each server copies the saves it writes into one key per UTC hour of its own store, kept 7 days) is read with `--log`: the keys from the hour of the newest snapshot on are laid over that snapshot, a day in a minute or two. It needs `log_store` in health.json (or a `Health` entry in liveops.json `stores`) and `log_from` (the publish that started it). Run a full read about weekly (the log keeps 7 days), and check the first `--log` result against a full read. **No Studio needed:** `--log` reads the log keys over Open Cloud when ROBLOX_GROUP_KEY (or the analytics key) has the data-store read and list scopes, and falls back to Studio otherwise; `--source studio` forces Studio. A measured cloud run: 1,510 keys, 1,198 saves, 5 minutes, 12 keys unreadable (left out, picked up next run).

**Installing HealthLog in a game** (template: `templates/HealthLog.luau`). It needs roblox-liveops' generated
`ReplicatedStorage.Shared.Config.Liveops` and `Shared.Core.StoreNames`, so a game without roblox-liveops cannot
use it as is.
1. Add a `"Health": "<Game>Health_v1"` store to `design/liveops.json` `stores`, then `python ~/.claude/skills/roblox-liveops/scripts/liveops.py gen --dir <game>`.
2. Copy the template to `src/server/Liveops/HealthLog.luau`.
3. In the game's save service (for example `src/server/Services/ProfileService.luau`): `HealthLog.start()`
   once at boot, `HealthLog.note(tostring(player.UserId), profile)` every time a save is written (autosave and
   leave), and `HealthLog.flush()` at the end of `game:BindToClose`. Don't note a profile that failed to load, or
   its blank copy wins over the real save. `profile.firstSeen` (optional) becomes the row's created time.
4. Publish, then set `log_from` in health.json to that publish time and run one full read.

(Set `PYTHONIOENCODING=utf-8` on Windows: a game name with an emoji breaks rate.py's print otherwise.)
If the saves can't be read (Studio closed and no data-store scope), still give the analytics, and say in one line
that the funnel and economy need Studio open; don't skip it silently.

- **collect.py** writes a dated snapshot of 30 metrics plus 4 breakdowns: new vs returning users, and D1 and D7 by
  acquisition source. It backs off when the beta API rate-limits (HTTP 429).
  - It also writes `ads`: each campaign on the experience with status, delivery status and reasons (`SERVING`,
    `NOT_SERVING` + `COMPLETED`...), objective, payment type, budget (daily or lifetime, USD), start, creative
    count, and the billing account's time zone. A DAILY budget resets at midnight in that zone, so a late-day
    traffic drop can be the budget running out: check the time against the zone.
  - Endpoints (read only): GET `https://apis.roblox.com/ads-management/v1/campaigns` and `/billing-accounts`.
- **rate.py** writes `<game>/work/stats/reports/health_<date>.md` and prints it.
- **saves.py** reads every live save and the mailbox, read-only, and writes `reports/funnel_<date>.md` plus a
  snapshot `funnels/saves_<date>_<time>.json` (with every row, for re-analysis). The report has:
  - the onboarding funnel per cohort, each step as % of the step before with a 95% range, and the biggest drop;
  - each open change in `liveops/changes.md`, measured on its step: the cohort before it vs after it;
  - the other funnels pooled, the economy fields (median, quartiles, share at zero), purchases (payers),
    progress fields and how many came back for a second session;
  - the mailbox notes new since the last snapshot, and the change in each step since the last snapshot.
- **Things no API gives,** so ask for a screenshot and pass them as flags:
  - the **Kids & Select highly engaged count**, from Creator Hub > Reach more players, as `--hep`. The script
    remembers it, so the next run shows the slope and the days left to 250.
  - **Ads Manager spend and plays**, as `--ad-spend` and `--ad-plays`. Still screenshot-only after the ads scopes
    (tested 2026-11-05): no campaign, billing or report endpoint returns spend, and the Analytics API's only ad
    metrics (`AdsPublisherReporting*`) are ad *earnings*. Roblox says campaign reporting will come "later through
    the Analytics API": when a spend metric appears in the supported-metrics page, add it to METRICS.

## Reading it honestly (the rules the script enforces; keep them when talking)

- **Retention is pooled over daily cohorts, weighted by new users.** Never average daily percentages.
- **Every rate has a 95% range.** A metric is rated only when its sample reaches the minimum (D1 150 new users,
  D7 750, session and playtime 100 DAU-days, payer CVR 1,500 DAU-days, ARPDAU 20 payers) **and** the range sits
  inside one band. Otherwise it reads "between X and Y" or "too early, leaning X".
- **Actions come only from rated metrics.** Small-sample leanings are listed under **Watch**. Say plainly that they
  are hints, and don't tell the user to change the game because of them.
- **Today's incomplete day is excluded, and the API lags about a day.** A launch day shows up the next day.
  Never call a trend from the current UTC day's figures (ThumbnailImpressions, QualifiedPlays fill in hours
  late): a midday read of 6,084 impressions was once called a pull-back, and the finished day was 42,452 with a
  record the next day. For today, compare the live saves (joins and online by the same hour across days) and the
  public playing counter, and say plainly that any Analytics figure for today is partial.
- **Judge ad creatives by cost per play (clicks to plays), never by click rate.** Over-the-top hooks click best and
  convert worst: "GET RICH!" 3.3% CTR but 8% of clicks played, against honest gameplay at about 2.2% CTR and 34-39%
  played ($0.02-0.03 per play). Recommend 5-8 creatives, pull the 2 dearest per play after 2-3 days, and keep
  event art off ads new players cannot use yet.
- **Ad-acquired players don't feed Home recommendations.** A Plays campaign's CPP should be under $0.01. The
  Engagement objective costs more by design, so judge it by whether the highly engaged count rises within 3 to 5
  days. If it doesn't, fix onboarding before spending more (Roblox's own advice).
- **Priority when several things are weak:** Home PTR and first-play bounce, then D1, then playtime, then session,
  then D7 and D30, then monetisation. Retention outranks monetisation in Roblox's ranking.

## After the report

1. Lead with the overall line and the **one** top action. If nothing is ratable, say "too early" and when it will
   be: for example, D1 becomes ratable at about 150 new users. One message, in this order: ads (if running),
   store-page counters, analytics, funnel (with the open changes' before/after), economy, feedback.
   - **Read the funnel's raw rows before naming a cause.** A drop is a WHERE; the rows often show the WHY
     (in one launched game, all 5 players who lost the first boss had 0 wild wins and a level-5 team). Cross a
     step with the progress fields before suggesting a fix.
   - Cohorts of under ~20 saves are hints, like the analytics leanings: say so.
2. For an onboarding or wall diagnosis, hand off to **`roblox-liveops`** (`references/tune-loop.md`): its funnel
   review finds the exact step, makes one change and measures again. This skill says *whether* something is wrong;
   liveops finds *where*.
3. Compare with the previous report in the same folder. Trends matter more than one snapshot at small DAU.
4. When the cause is technical rather than design (players mention lag, mobile sessions are much shorter than
   desktop, crashes, a slow first load), this skill cannot see it. Load the Studio MCP's `rbx-perf-profiling`,
   `rbx-scene-analysis` and `rbx-device-simulator-lua` skills and measure before suggesting a design fix.
   Which one when: `roblox-code/references/roblox-official-skills.md`.

## Files

- `scripts/collect.py`: snapshot collector (public APIs plus the Analytics Query API, with breakdowns, the
  significance flag and 429 backoff).
- `scripts/rate.py`: bands, Wilson ranges, grade, diagnosis, the Kids & Select slope, the report.
- `scripts/saves.py`: the live-saves funnel, economy and mailbox check (Open Cloud data stores, else Studio
  through create-roblox-game's `studio_mcp.py`; settings from `<game>/design/liveops.json` and `health.json`).
- `scripts/set_group_key.ps1`: stores an Open Cloud key as a user environment variable from a masked prompt
  (`ROBLOX_GROUP_KEY` by default, `-Name ROBLOX_ANALYTICS_KEY` for the personal key; you run it yourself).
- `templates/health.example.json`: a starting `design/health.json` (stores, steps, field paths, exclusions).
- `templates/HealthLog.luau`: the per-hour save log that `saves.py --log` reads (install steps above).
- `references/benchmarks.json`: bands, minimum samples, weights, priority, diagnosis map. Change thresholds here.
- `references/ANALYTICS_BENCHMARKS.md`: the research, with sources and strength tags.
