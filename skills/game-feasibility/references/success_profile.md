# The success profile

The brief behind it: "a part of the skill for success metrics: everything good and nothing
bad. That's how a percentage is made."

So this is the perfect idea written down as 17 traits. An idea with every trait and none of their failure
versions is 100%. Each trait an idea has adds its weight. Each failure version present takes its weight away.
`scripts/success_profile.py` does the sum.

**What the percentage means:** how close the idea is to the profile of the games that worked in today's
scans. It is not yet a chance of success. It becomes one when `calibration.md` has enough launched games to
show what share of 80%+ ideas actually reached 1,000 players. Say "matches N% of the success profile", not
"N% likely to succeed", until then.

Every trait comes from a contrast in the live data (2026-10-31 scans): what the hits had and the flops didn't.
Survivorship applies to every rate quoted: search only sees games that still exist.

Each trait is marked `yes` (the idea has it), `no` (it doesn't, and doesn't have the failure version
either), or `bad` (it has the failure version). A `yes` needs evidence, just like a 6+ in the rubric.

## Market (38): does the data say ideas like this get players?

The market traits can be filled automatically from a market_scan JSON (`--market`, and `--theme-market`
when the theme is separate from the format). Check the automatic answer against the descriptions before
you trust it, because the name filter catches games that don't belong.

| Trait | Weight | Yes | Bad | Where it came from |
|---|---:|---|---|---|
| `fantasy_proven` | 10 | 25%+ of the activity's new games (cohort) reach 1,000 playing | under 10% do | Ragdoll 46-58%, Steal 42%, +1 39% vs magic 6%, aura RNG 12% |
| `theme_proven` | 6 | the theme's own new games, across all formats, reach 1,000 at 25%+ | under 15% do | Disaster themes: 2/16 "be the disaster" and 4/35 "survive it". Disaster TD scored 71 before this was checked, 66 after |
| `no_dominant_leader` | 6 | the top game holds under 50% of the niche's players | over 80% | DONT SPLASH 93%, Bug Evolution 96%, Scare Your Neighbor 97%: their copies got nothing |
| `copies_work` | 6 | 2+ games other than the leader, made in the window, hold 1,000+ | the parent has 3+ copies and none reached 1,000 | Illegal Soccer: 4 copies, best 228. Makeup: 3 copies at 1,000+ |
| `wave_live` | 4 | the niche's best new game is under 60 days old and still getting visits | the niche's newest hit is over a year old and nothing new is getting through | Ragdoll leaders 18-34 days old; new anime TDs: none of the 10 recent TD hits |
| `specific_hook` | 6 | the hook is a specific, recognisable thing kids already want (Venom, Sharingan eyes, Skibidi, a ragdoll that limps) | the hook is a generic word ("Anime", "Aura", "Magic", "Monster") | Specific +1 powers: 8/12 at 1,000+. Generic: 0/6 (Anime Evolution 35, Monster 24) |

**For a combination (`"kind": "combination"`), answer the market traits by hand** (a hand answer overrides the
automatic one), because a scan of the exact idea finds nothing by definition:
- `fantasy_proven`: from the family's MUTATION rate (`mutations.py`), not the whole family. Yes when at least
  one native mutation reached 10,000 and 10%+ reached 1,000; bad when none reached 1,000.
- `theme_proven`: from the fantasy's own games across formats (yes when it has a game at 1,000+).
- `copies_work`: **no**, not bad, when the pair is untried, because there are no copies yet.
- `wave_live`: the LOOP's leader is under 90 days old and still holding players.
- `not_a_clone`: yes for a native fit, bad for a decorative one.

## The first 2 minutes (21): is it fun before they leave?

| Trait | Weight | Yes | Bad | Where it came from |
|---|---:|---|---|---|
| `action_in_10s` | 8 | the core action happens within 10 s of spawning, on a phone | a cutscene, lobby, queue or menu comes before the first input | A launched creature game's ad players left within 20 s |
| `win_in_60s` | 8 | a guaranteed, visible win inside 60 s | the first round, fight or match can be lost | A launched creature game's mailbox: "4 Fights 4 lost... Would quit now" |
| `nothing_to_learn` | 5 | someone who has never played it wins their first round | it needs knowledge most players lack (chess rules, real tactics, an anime's lore) | The rubric's needs_prior_skill test |

## Coming back and playing alone (17)

| Trait | Weight | Yes | Bad | Where it came from |
|---|---:|---|---|---|
| `day2_hook_in_2min` | 9 | offline growth or a daily goal, shown inside the first 2 minutes with a plain "come back tomorrow" | nothing changes while you're away | A launched creature game's offline-growth area: 31% vs 9% return, but only 7% found it. Raise The Biggest Family (29K): "Your children AGE OFFLINE, come back daily" |
| `solo` | 8 | fully fun alone; bots or NPCs fill any seat | needs 2+ real people and has no bots | The ragdoll leaders and Create A Disaster run 1-player servers. New games start with single-digit players |

## Getting clicked (12)

| Trait | Weight | Yes | Bad | Where it came from |
|---|---:|---|---|---|
| `title_says_it` | 4 | the title alone says what you do ("+1 Spider Arm", "Create A Disaster") | the title needs a sentence of explanation | Every new hit in the scans has a verb or object title |
| `one_image` | 4 | one picture shows the fun (an avatar plus one big subject, a clear verb) | the fun can't be shown in a still | The thumbnail formula in create-roblox-game's launch lessons |
| `not_a_clone` | 4 | one line says what it does that the niche's games don't | it's the leader's game re-skinned | Roblox Ads: clones get "no ad spend and no conversions" (official) |

## Build, money, rules (12)

| Trait | Weight | Yes | Bad | Where it came from |
|---|---:|---|---|---|
| `build_in_2_weeks` | 5 | the first 2 minutes and the core loop can ship in 2 weeks with the existing pipeline | the fun needs a system the pipeline has never built (netcode-heavy PvP, active ragdoll, custom physics) | A launched creature game shipped close to 200 species in 2 weeks, and most players saw one zone |
| `first_purchase` | 4 | a cheap first purchase that makes sense in session 1 (a starter pack, a fun power) | the only thing to sell breaks fairness (pay to win in 1v1) | A launched creature game: 0 purchases from 400+ players |
| `rules_clear` | 3 | Minimal, Mild or Moderate rating, and no rule problem after checking | needs Restricted (17+), or the core breaks a rule | Roblox content-maturity docs |

Weights add up to 100. They are my judgement, set by how often each trait separated hits from flops today.
Change them only with calibration evidence.
