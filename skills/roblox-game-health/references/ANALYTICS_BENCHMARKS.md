# Roblox analytics benchmarks: what "good" looks like

Researched 2026-10-21 (a game's launch day) for this stats checker. Every source listed at the end was opened during this pass or the 2026-10-15 pass recorded in `~/.claude/skills/roblox-liveops/references/analytics-api.md`.

## Answer

Roblox publishes no platform-wide "good" value for any of these metrics. Two independent origins agree on retention, though. Roblox's own docs give an illustrative similar-game D1 band of 12.11% (median) to 18.73% (90th percentile). GameAnalytics measured 500+ Roblox games with 1M+ MAU and found a median D1 of 10.3%, D7 1.6%, D30 0.5% and per-game session length 9.8 minutes. Those numbers anchor the table below. Monetisation, play-through rate and ads have only thin official anchors and a few creator reports. Those rows are marked as inference.

Three official facts matter more for a new, small game than any threshold:

1. **Ad-acquired players never feed Home recommendations.** Roblox excludes the engagement, retention and spend of users first acquired from ads from the RFY ranking stage, even when they later come back through Home. Ads do still help in one way: "signals from sponsored ads, curation, search, charts, friends, teleport, notifications" can speed up a game's *consideration* for RFY (discovery doc, re-read 2026-11-18). So ads get a new game tested by the algorithm faster; the game's own Home cohort then has to earn the ranking. The checker has to split retention by `AcquisitionSource`. Otherwise it rates the ad cohort and treats that as the game's Home health. [official]
2. **Qualified play-through rate (qPTR) was dropped as an RFY signal on 2026-06-15.** It was replaced by play-through rate (PTR) plus first-play bounce rates (0-60 s, 61-180 s), with signals measured over D1, D2-7 and D8-28. The API still exposes `ThumbnailQualifiedPTR` for thumbnail tests. [official]
3. **RFY signals are per-user averages, not totals.** Roblox says small games are not disadvantaged by size. [official]

## Strength tags

- **official**: a Roblox doc, staff DevForum post, newsroom post or SEC filing.
- **measured**: a third-party dataset with a stated method (GameAnalytics Roblox reports) or a named game's own numbers.
- **creator-reported**: one developer's post or video. Unaudited. Each one is a single data point.
- **mobile proxy**: GameAnalytics mobile benchmarks. Roblox numbers run much lower: Roblox D7 median is 1.6%, mobile D7 median 3.4-3.9%.
- **inference**: my arithmetic or judgement from the sources. Never treat it as a finding.

## 1. Rating table

Percentiles labelled "GA 2026" come from the GameAnalytics 2026 Roblox Benchmark Report (500+ games with 1M+ MAU, 2025-08-01 to 2026-07-31, 4.76B sessions). "GA 2025" is the 2025 report (games with 1M+ MAU, 2023-01 to 2025-07). Both samples are **survivors**: games that reached 1M MAU. GameAnalytics says including smaller games would lower its benchmarks. A brand-new game sitting at "OK" against this pool is doing better than the bare label suggests.

### Retention

| Metric (API id) | POOR | OK | GOOD | GREAT | Sources and strength |
|---|---|---|---|---|---|
| D1 `ForwardD1Retention` | < 8% | 8-12% | 12-18% | >= 18% | GA 2026: p25 8.4%, p50 10.3%, p75-p90 range 12.9-15.9%, p99 22.2% [measured]. Roblox docs' example similar-game band: p50 12.11%, p90 18.73% [official, illustrative example, not a target]. Tizzy's simulator went from 6-8% to about 16% after he fixed one wall [creator-reported]. Cut points are mine [inference]. |
| D7 `ForwardD7Retention` | < 1% | 1-2% | 2-4% | >= 4% | GA 2026: p25 1.0%, p50 1.6%, p99 9.1% [measured]. GA 2025 by session bucket: p75 1.0-2.9%, p90 1.8-5.9% [measured]. Mobile: median 3.4-3.9%, top 25% 7-8% [mobile proxy; do not use for Roblox cut points]. |
| D30 `ForwardD30Retention` | < 0.3% | 0.3-0.6% | 0.6-1.5% | >= 1.5% | GA 2026: p25 0.3%, p50 0.5%, p99 4.7% [measured]. GA 2025 buckets: p75 0.3-1.2%, p90 0.6-1.45% [measured]. |
| Stickiness `DauMauStickiness` | < 5% | 5-10% | 10-18% | >= 18% | No Roblox per-game figure found. GameAnalytics mobile (2018-19 data): median about 8%, top 15% about 19%, "18%+ is very good". Idle games averaged 18% in a 2020 study [mobile proxy, old]. Meaningless in the launch month, when MAU is mostly one-visit players. |

### Engagement

| Metric (API id) | POOR | OK | GOOD | GREAT | Sources and strength |
|---|---|---|---|---|---|
| Session length `AverageSessionLengthMinutes` | < 7 min | 7-10 | 10-15 | >= 15 | GA 2026 per-game average session: p25 7.3, p50 9.8, p75 12.0, p90 14.7, p95 16.6, p99 21.1 [measured]. GA 2025: median D1 rises with session length, 4.3% for 0-3 min games against 11.5% for 19-24 min games [measured]. Session definitions may differ from Roblox's own; check the gap once your game has both. |
| Playtime per DAU `AveragePlayTimeMinutesPerDAU` | < 10 min | 10-20 | 20-40 | >= 40 | No direct per-game benchmark. GA 2026 per-game sessions per player per day: median 1.56, top 10% 3.22 [measured]. Multiplied by session length, that gives about 15 min at the median and about 47 min near the top 10% [inference]. GA 2025 total daily playtime per user across games: p50 16.8, p75 34.6, p90 64.9 [measured]. RFY counts at most 60 min per user per game per day, so playtime above 60 earns nothing extra in ranking [official]. |

### Monetisation

| Metric (API id) | POOR | OK | GOOD | GREAT | Sources and strength |
|---|---|---|---|---|---|
| Payer conversion `PayingUsersCVR` (daily, % of DAU) | < 0.3% | 0.3-1% | 1-2% | >= 2% | Platform-wide, 2022: 725,000 daily unique paying users out of 56.0M DAU, which is 1.29% [official, SEC letter; covers all spending, avatar items included]. One creator: 0.12% at 2-3k CCU, best day 0.22%, "other games around 1% or higher" [creator-reported]. A Roblox analytics PM called a low CVR "pretty low" but gave no number [official, no value]. GA: 3.80% of players paid anything over a year [measured; that is an annual window, not daily]. The cut points are entirely mine [inference]. Weekly or monthly granularity gives a larger number than daily. |
| ARPDAU `AverageRevenuePerUser` (Robux) | < 0.3 | 0.3-1 | 1-3 | >= 3 | Tizzy: ARPDAU about 0.9-1.0, rising to about 2.0 after he added high-price limited items [creator-reported]. Platform bookings per DAU in Q2 2026 work out to about $0.14 per day ($1.6B / 123M DAU / 91 days), but a DAU spreads that across many games and avatar items [inference from official totals]. Roblox: ARPDAU = CVR x ARPPU [official]. The cut points are entirely mine [inference]. Check whether the dashboard reports Robux spent or Robux earned (70%) before comparing against Tizzy. |
| ARPPU `AverageRevenuePerPayingUser` (Robux) | < 50 | 50-150 | 150-400 | >= 400 | GA 2026 per-game ARPPU in USD: p25 $0.32, p50 $0.70, p75 $1.25, p90 $2.33 [measured]. GA does not say how it converts Robux to USD. $0.70 is about 56 Robux at the retail rate (400 for $4.99) or about 184 at the DevEx rate [inference]. **No credible Robux benchmark exists.** Use this row mainly for the shape check: high ARPPU with low ARPDAU means "revenue comes from a limited user subset" [official]. |

### Discovery (Home recommendations)

| Metric (API id) | POOR | OK | GOOD | GREAT | Sources and strength |
|---|---|---|---|---|---|
| `RFYPlayThroughRate` (PTR) | < 1% | 1-2.5% | 2.5-4% | >= 4% | **No credible PTR number exists.** These cut points are a qPTR proxy from creators: 0.07% called "super low"; 2.3-2.8% for about a month before the game "dropped below the 50th percentile"; 3.2% for "my best thumbnail" [creator-reported, 3 posts]. Plain PTR counts all plays, so it is at least as high as qPTR. Read the proxy as a floor [inference]. Once the game passes 100 DAU, Roblox's own benchmark band replaces this row. |
| `ThumbnailQualifiedPTR` / `ThumbnailL7QualifiedPTR` | Same proxy scale | | | | In Roblox's testing, thumbnail personalization raised qPTR by 8.5% on average (relative) and by up to 50% for some games [official]. Judge thumbnails against each other, not against this scale. |
| `RFYDuration0To60`, `RFYDuration61To180` (first-play bounce) | No number | | | | Officially a "most important" negative signal [official]. No benchmark value was found anywhere. Rate it against your game's own baseline. |
| `ImpressionCVR`, `ClickCVR`, `EndToEndCVR`, `QualifiedEndToEndCVR` | No number | | | | No credible value found. A vendor's 1.2% sponsored CTR has no stated method [vendor, not used]. One creator reported 2.35% CTR on search ads [creator-reported]. Use the funnel shape: a low ImpressionCVR points at the icon or thumbnail; a good ImpressionCVR with a low ClickCVR-to-play rate points at the detail page [inference]. |

### Ads

| Metric | POOR | OK | GOOD | GREAT | Sources and strength |
|---|---|---|---|---|---|
| Plays objective, CPP (USD = ad credits) | > $0.02 | $0.01-0.02 | $0.005-0.01 | < $0.005 | Roblox (RDC recap, 2025-09-10): CPP "over 71% cheaper", plays "for less than $0.01" [official]. 1 ad credit = 263 Robux, which is about $1.00 at the 0.0038 DevEx rate [official rate; the USD figure is my inference]. One creator's March 2025 campaigns: 2 credits for 1.5k plays, 3.34 for 2.1k, 20 for 4k, so 0.0013-0.005 credits per play [creator-reported]. A reply quoted $7-11 per 1,000 plays from an earlier staff post [creator-quoted; original not opened]. **Caveat:** for a new user, Ads Manager credits every play for 30 days to the ad, so CPP is spend per attributed play, not per new player [official]. |
| Plays objective, quality | Ad cohort D1 well under the organic cohort | | Ad cohort D1 close to organic | | Compare `ForwardD1Retention` broken down by `AcquisitionSource`. Roblox says behaviour differs by source and that ad users do not feed RFY [official]. No numeric gap benchmark exists [inference]. |
| Engagement objective | Highly engaged player count flat after 3-5 days | | Count visibly rising within 3-5 days | | CPP is officially "higher" than Plays, with no figure published. The campaign does not auto-pause at the threshold. If there is no progress after 3-5 days, Roblox says to improve onboarding first [official]. |
| Earnings objective, ROAS | < 1.0 | | >= 1.0 | | ROAS is the USD value of attributed earnings divided by spend; below 1 loses money [official definition; cut point is arithmetic]. Use the "Estimated" label while the 30-day window is open. |

### Kids and Select

| Item | Value | Strength |
|---|---|---|
| Entry bar | 250 unique plays by highly engaged, age-checked users in a rolling 60 days, evaluated hourly, shown on the Audience Reach tab. It dropped from 500 on 2026-08-19. **Announced to drop to 100 in November 2026** (DevForum "Making Publishing Easier", 2026-09-11; "A Simpler Path to Publish", 2026-10-12: "next month"). On 2026-11-05 Creator Hub still showed 250, and on 2026-11-18 the Kids and Select doc still said 250 (a developer post on 2026-11-14 also still quoted 250). When it changes, set `kids_select.target` in benchmarks.json to 100. | official |
| Expedited review (skip the bar) | A one-time, **refundable** fee of **50,000 Robux** per game (cut from 100,000 on 2026-09-11, "Making Publishing Easier"). Refunded automatically 90 days after the game becomes eligible, or 90 days after payment if it never does; not refunded if the game is permanently removed for Community Standards violations. Review is quoted at up to 48 hours (developers report longer). It skips the bar, it does not make the players highly engaged: one developer who paid it on 2026-11-14 then got ad traffic that was 71% not age-checked. | official (fee, refund) / creator-reported (outcome) |
| Maintenance bar | 25 highly engaged players over the last 60 days (since 2026-07-16) | official |
| Highly engaged player | Account tenure, playtime in your game, and a purchase anywhere on Roblox in the last 60 days (not necessarily in your game). Exact thresholds unpublished. | official |
| Typical time to reach 250 | **No official or measured figure exists.** One creator reached the old 500 bar "in about 4 days of ads". Roblox: "many games reach the threshold organically over time". The 2026-07-06 definition relaxation brought 33% more new games into the catalog. | creator-reported / official (no time) |
| Worked estimate (a small new game) | Days to 250 = 250 / (new unique players per day x share who are highly engaged). At 25 new players a day and a 10-20% share, that is 50-100 days, which is at or past the 60-day window. Organically at today's DAU, plan on ads (Plays or Engagement) or on not qualifying. As a proxy for the share, use the `UserSegmentationPlatformSpenderStatus` breakdown ("Active" = $9.99+ spent on Roblox in 60 days); it is stricter than the HEP spend rule, so it gives a lower bound. | inference |

## 2. Minimum sample sizes

Roblox gives three gates: the dashboard needs more than 10 DAU and 10 play hours for 7 consecutive days [official]; benchmark bands need 100+ DAU [official]; and the API flags a data point `NotStatisticallySignificant` when "the sample size is insufficient to produce a reliable value", with the threshold undisclosed [official]. **The checker must drop or grey out any point carrying that status.** The numbers below are my binomial arithmetic (95% intervals) [inference].

| Metric | Minimum before rating | Reasoning |
|---|---|---|
| D1 | **150 new users** in the pooled cohort (about ±5 pp); 400 for ±3 pp | At 10%, n = 1.96^2 x 0.09 / 0.05^2 = 138. With 20 new users, 2 returners gives a Wilson interval of 2.8-30%, which spans POOR to GREAT. Pool daily cohorts, weighted by cohort size. Never average daily percentages. |
| D7 | **750 new users** for ±1 pp | At 2%, ±1 pp needs n = 753. Below that, report "too early". |
| D30 | **750+ new users** for ±0.5 pp | At 0.5%, ±0.5 pp needs 764. Only meaningful from day 31 onward anyway. |
| Retention by source | The same minimums, **per source** | An ad cohort of 400 and an organic cohort of 30 means only the ad number can be rated. |
| Payer CVR | **1,500 DAU-days** for ±0.5 pp at 1% | With 0 payers in n DAU-days, the 95% upper bound is about 3/n (rule of three). Zero payers in 100 DAU-days still allows a CVR up to 3.7%. |
| ARPPU / ARPDAU | **20+ paying users** | One whale moves the mean. Report the median purchase alongside it. ARPDAU inherits CVR's minimum. |
| Session length, playtime | **100 sessions / 100 DAU-days** | Heavy-tailed. With SD about equal to the mean, ±20% precision needs about 96. Prefer the median where the API allows it. |
| PTR | **1,100 RFY impressions** for ±1 pp at 3% | Also, early PTR drops "when impressions increase" are normal during the explore phase [official]. Don't rate a single day. |
| Funnel steps | 5+ players at the step (already in `review`) | See tune-loop.md. |

The checker should print the interval, not just the point, and rate only when the whole interval falls inside one band. Otherwise it should show "between OK and GOOD, need N more". At 1-25 DAU, expect D1 to become ratable within about 1-3 weeks, D7 to take months without ads, and payer CVR to stay unratable for a long time [inference].

## 3. What matters most, and in what order

### For Home recommendations [official unless marked]

Roblox lists the signals in two tiers and says to start with the first:

1. **PTR and first-play bounce rate (0-60 s, 61-180 s).** These measure the first session and "kick in immediately" for new games. API: `RFYPlayThroughRate`, `RFYDuration0To60`, `RFYDuration61To180`.
2. **Playtime per user and play days per user**, in the order D1, then D2-7, then D8-28. API: `RFYD1Playtime`, `RFYD2To7PlayDays`, `RFYD8To28PlayDays` and so on. "It's very unlikely a game has a strong Day 8-28 signal if Day 1 and Day 2-7 are poor."
3. **Second tier:** intentional co-play days ("the average number of unique days that users come back to play your game with friends", counting joins through invites or private servers), qualified play sessions, spend days, and Robux spent per user. RDC 2026 added a Friends chat tab that "follows players across games", so a friend group can move into a new game together [official, newsroom 2026-09-11]; a friend bonus and an invite button are the obvious hooks for it [inference].

The Q2 2026 shareholder letter confirms that RFY "intentionally provides more impressions for highly retentive games at the expense of near term monetization". Retention outranks monetisation.

All of these use **only users organically acquired from Home recommendations**. Benchmarks and benchmark games have no effect on ranking. Genre is not an explicit ranking factor. Impressions can fall even when your signals are flat, if competitors improve more.

The checker should therefore read the `RFY*` metrics first, then the generic `ForwardD1Retention` filtered to the Home recommendation source, and only then monetisation [inference from the above].

### For Kids and Select [official]

Eligibility gates come first, before any metric: good standing, age check, 2FA, a Minimal/Mild/Moderate questionnaire rating, and the fee or subscription. Then the only metric is **unique plays by highly engaged players (250 in 60 days)**, and after that the **25-player maintenance bar**. Roblox's advice is engagement with age-checked 16+ users. In metric terms, the checker should watch the Audience Reach count and its daily slope. It should also watch retention and playtime among `PlatformSpenderStatus = Active` users, because a highly engaged player has to play the game, not just click it [inference].

## 4. Diagnosis map

| Weak metric (others normal) | Likely cause | Usual fix | Source strength |
|---|---|---|---|
| High 0-60 s bounce | Load time, a crash or stall on low-end phones, a thumbnail or title that promises something else | Profile the join on low-RAM devices; make metadata match play (FAQ: "Inaccurate descriptions lead to bounces"); get to the fun fast | official (cause list partly inference) |
| High 61-180 s bounce, short session | The first core action is late, or a tutorial gates the fun | Fun within 5 minutes; short contextual tooltips; starter items and currency | official (engagement and retention docs) |
| Short session + low D1 | Early wall or onboarding friction (Tizzy's minute-10 wall) | Onboarding funnel; find the largest drop; one fix at a time (tune-loop.md) | official + creator-reported |
| Good session, low D1 | No reason to come back: no visible next goal, no progress preview | Preview the progress ("Preview the progress that users can make"); short, mid and long goals; a daily reason to return; co-play | official |
| OK D1, low D7 | Progression runs out, runs too fast, or stalls | Clear goals, content variety, difficulty balance (the D7 guidance) | official |
| OK D7, low D30 / D8-28 play days | Not enough content depth or social pull | Live content, seasonal events, social systems; co-play days are an RFY signal | official (signal) + inference (fix) |
| Low PTR / ImpressionCVR | Icon, thumbnail or title | 2+ thumbnails for personalization (+8.5% average qPTR in testing); accurate title and description; keep the name short and put a limited-time mode or update in the Promotional Text field (beta from 2026-11-03, Creator Hub > Creations > Game > Game details, built "to increase playthrough"); make the thumbnail's promise show up in the first minute, or the extra clicks turn into 0-60 s bounces; images and video on the details page; a custom thumbnail is required for any RFY impressions | official |
| Good ImpressionCVR, low play rate from the details page | Details page does not sell the game, or a server or join failure | Gameplay video and screenshots; check join errors | official (media) + inference |
| Low payer CVR | Shop hard to find, entry price too high, offers not appealing | Starter packs and new-player bonuses, a visible store, a cheap first purchase (Tizzy's 5 and 9 Robux tiers); instrument economy events | official (Roblox PM reply, monetization doc) + creator-reported |
| OK CVR, low ARPPU | Nothing to buy after the first purchase | A price ladder, consumables, variety, seasonal items | official |
| High ARPPU, low ARPDAU | A few whales carry revenue | Widen the cheap tiers | official |
| CVR and ARPDAU fall as the game grows | Mix shift to new players who are not yet spending | Expected. Check CVR by `IsNewUser` / `AccountAge` before acting | creator-reported + inference |
| High CPP | Weak ad creative, a crowded audience, or a non-unique game | Test up to 10 creatives; Roblox warns that clones get "no ad spend and no conversions" | official |
| Ad cohort D1 far below organic | Creative promises a different game, or targeting is off | Match the creative to the first minute of play | inference |
| RFY impressions drop after an ad run | Ad-acquired users are "already acquired" and will not see you in RFY | Not a penalty. Judge total acquisition, not RFY alone | official |
| RFY impressions drop, signals flat | Competitors improved more, seasonality (weekly peak on Saturday), or a Home traffic change | Compare against your own week-ago baseline before changing the game | official |
| Engagement objective, no HEP progress in 3-5 days | The game does not hold age-checked spenders | Fix onboarding before spending more (Roblox's own advice) | official |

## 5. What the evidence does not support

- **"20% D1 is good, 40% is excellent."** GameAnalytics calls this inflated. At the measured median of 10.3%, 20% sits near the top 1-2%. [measured]
- **Vendor genre tables** (BLOXG: RPG D1 35%, D7 16%; Simulator 32% / 14%). These come from "850+ promoted games" with no method, and run 3x or more above both GameAnalytics and Roblox's own example band. Not used. RoWatcher's genre ranges (obby 25-35%, RPG "below 40% is uncomfortable") come from a blog that admits they are anecdotal. Not used. [rejected]
- **"Don't advertise until D1 is at least 20%"** (a common creator rule of thumb) and **"above 30%"** (RoWatcher). Neither has a source. Under the measured distribution, that rule would bar almost every game. A better gate is ad-cohort retention against organic, plus ROAS. [rejected]
- **BLOXG's $0.45 average cost per play.** Roblox's own RDC 2025 figure is under $0.01, and creator data in 2025 ran at $0.001-0.005. [rejected]
- **"Benchmarks affect ranking" / "ads hurt ranking".** Roblox says no to both. Ads do lower RFY impressions mechanically, because ad users are already acquired. [official]
- **"Small games are penalized by the algorithm."** Signals are per-user averages. [official]
- **"Roblox now judges your game on its first 28 days."** Misframed. D1, D2-7 and D8-28 "measure the subsequent behavior of users who were initially acquired through RFY" (FAQ), averaged per user, so they are windows after each Home player's first play, not the game's first four weeks. "New games do not have to wait 28 days before Home can recommend them." [official] The practical advice that comes with the claim (give players a reason to come back on days 2-28, plan a week-two update) still stands. [inference]
- **qPTR as the current Home signal.** It was removed on 2026-06-15. Older notes and guides that optimise qPTR are out of date for RFY. They still apply to thumbnail tests. [official]
- **"Longer sessions always rank better."** RFY counts playtime only up to 60 min per user per game per day. GameAnalytics finds long sessions "necessary but not sufficient"; return frequency matters more. [official + measured]
- **Mobile benchmarks as Roblox targets.** Mobile medians (D7 3.4-3.9%) are about twice Roblox's (1.6%). Using them would rate healthy Roblox games as POOR. [measured vs mobile proxy]
- **Any public Roblox benchmark for PTR, bounce rate, ImpressionCVR, ClickCVR, EndToEndCVR, stickiness, payer CVR or ARPDAU in Robux.** None found. Every value in those rows is a proxy or my inference.
- **A typical time to reach 250 highly engaged plays.** None published. One creator's "about 4 days of ads" is the only figure.
- **Roblox studio and agency case studies with numbers** (Gamefam, Super League/Bloxbiz, Metaverse Team, The Gang). The targeted search returned none with retention or monetisation figures. Absent, not disproven.

## 6. Limits

- About 35 searches and 40 page opens. Roblox docs were read as raw markdown in full where cited (discovery, discovery FAQ, analytics dashboard, retention, engagement, monetization, acquisition, ads manager, analytics API guide). DevForum threads were read as page 1 only. Screenshots in posts could not be read, which is where most creators put their numbers.
- **Concentration risk:** every measured third-party percentile comes from one origin, GameAnalytics. Its sample is 1M+ MAU games that use its SDK. Retention agrees with Roblox's own example band, which is a second, independent origin, but only for D1. The D7 and D30 cut points rest on GameAnalytics alone.
- GameAnalytics' metric definitions (session, retention day, Robux-to-USD conversion) may not match Roblox's API exactly. Once your game reaches 100+ DAU, the dashboard's own similar-game band beats every row here.
- RDC 2024 and 2025 discovery talks were not watched. Their content is covered through the docs and staff posts that superseded them (June 2026 RFY change, discovery FAQ). The RDC 2025 ads recap post was read.
- Investor figures: the Q2 2026 DAU (123M), hours (29B) and payer (27M MUPs) figures were read in the SEC 8-K exhibit. The $1.6B bookings figure came from PocketGamer.biz, because the supplemental PDF's charts are images.
- GameAnalytics mobile stickiness data is from 2018-2020.
- I stopped once new searches returned the same GameAnalytics figures and vendor blogs, and when DevForum threads stopped yielding numbers in their text.

**What would change these thresholds:** your game reaching 100+ DAU (use the official band); a Roblox post publishing PTR or bounce percentiles; or a GameAnalytics report that covers games under 1M MAU.

## Sources opened

Roblox official:
- https://create.roblox.com/docs/cloud/guides/analytics (API guide; `NotStatisticallySignificant` status; no benchmark field)
- https://create.roblox.com/docs/cloud/guides/analytics/metrics (metric ids; no benchmark or percentile metric for game KPIs)
- https://create.roblox.com/docs/discovery and https://create.roblox.com/docs/discovery-faq (signals, ad exclusion, 60-minute cap, new-game staging)
- https://create.roblox.com/docs/production/analytics/analytics-dashboard (eligibility, benchmarks, 12.11%-18.73% example, spender segments)
- https://create.roblox.com/docs/production/analytics/retention, .../engagement, .../monetization, .../acquisition (improvement guidance)
- https://create.roblox.com/docs/production/publishing/thumbnails (personalization +8.5% average, up to +50%)
- https://create.roblox.com/docs/production/promotion/ads-manager (objectives, attribution, CPP, ROAS)
- https://create.roblox.com/docs/production/publishing/kids-and-select (250 in 60 days, HEP definition, 50,000 Robux expedited fee; re-read 2026-11-18)
- https://devforum.roblox.com/t/making-publishing-easier-our-vision-and-whats-coming/4865780 (2026-09-11: fee 100k -> 50k; HEP 250 -> 100 planned)
- https://devforum.roblox.com/t/rdc26-what-we-announced/4865880 and https://about.roblox.com/newsroom/2026/09/rdc-2026-the-world-needs-more-play (HEP 100 "this November"; Friends chat across games; Moments fully live in the US)
- https://devforum.roblox.com/t/beta-promotional-text/4973915 (2026-11-03)
- https://devforum.roblox.com/t/recommended-for-you-algorithm-improvements-that-better-value-long-term-retention/4684575 (2026-06-15, qPTR removed)
- https://about.roblox.com/newsroom/2026/06/optimizing-discovery-great-games-reach-millions-players-roblox
- https://devforum.roblox.com/t/highly-engaged-player-threshold-drops-to-250/4820164 (pages 1 and 2)
- https://devforum.roblox.com/t/roblox-kids-and-select-global-launch-upcoming-updates-to-eligibility-ads-manager-and-expedited-review/4685717
- https://devforum.roblox.com/t/ads-for-creators-rdc-recap-and-what%E2%80%99s-next/3929106 (CPP under $0.01, 263 Robux per credit)
- https://devforum.roblox.com/t/leveling-up-ads-manager-with-new-features/3587640 (creator spend and plays figures)
- https://devforum.roblox.com/t/sponsored-experiences-moving-to-ads-manager/2661756 (play definition, 2023 credit rate)
- https://devforum.roblox.com/t/analytics-recommendations-qualified-play-through-rate-and-similar-experiences-benchmarks/3075185
- https://devforum.roblox.com/t/super-low-payer-conversion-rate/3411035 (Roblox analytics PM reply)
- https://www.sec.gov/Archives/edgar/data/0001315098/000162828026051059/ex991-robloxq22026earnin.htm (Q2 2026 letter)
- https://www.sec.gov/Archives/edgar/data/1315098/000131509823000077/filename1.htm (2022 daily paying users)

Third-party and creator:
- https://www.gameanalytics.com/reports/2026-roblox-report and https://www.gameanalytics.com/reports/2025-roblox-report [measured]
- https://gamedevreports.substack.com/p/gameanalytics-key-roblox-and-roblox (summary of GA 2026, "20% D1 is good" called inflated)
- https://gamedevreports.substack.com/p/gameanalytics-mobile-gaming-benchmarks [mobile proxy]
- https://wnhub.io/news/analytics/item-2261 and https://gameworldobserver.com/2020/12/22/gameanalytics-names-benchmark-engagement-metrics-idle-games [mobile proxy, stickiness]
- https://devforum.roblox.com/t/qualified-play-through-rate-decreasing-unexpectedly/3904399, https://devforum.roblox.com/t/qualified-play-through-rate-best/3751740, https://devforum.roblox.com/t/extremely-low-home-recommendation-play-through-rate/3548913 [creator-reported qPTR]
- https://devforum.roblox.com/t/very-bad-payer-conversion-rate-for-game-monetization-how-can-i-do-better/3302200 [creator-reported CVR]
- https://www.pocketgamer.biz/roblox-revenue-rises-36-yy-but-young-north-americans-see-falling-per-hour-monetisation/ (Q2 2026 bookings)
- Tizzy RBLX, "I Made 3 Viral Roblox Games in a Row" (YouTube, 2026-10-14), https://youtu.be/_JyiKfNNqls [creator-reported]
- Rejected after checking the publisher: https://bloxg.com/statistics/roblox-retention-benchmarks, https://bloxg.com/statistics/roblox-advertising-benchmarks, https://rowatcher.com/news/roblox-ads-in-2026-the-break-even-math-small-devs-ignore
