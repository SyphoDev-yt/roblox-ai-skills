# Lessons from a launch - read before planning the next game

These lessons come from the first live days of a launched creature-collection game: a large content list
(many species and zones, turn-based battles, fusion, eggs, an offline-growing area, mounts, PvP, a seasonal
event), built in about two weeks. Every finding was read from the live saves or the Roblox analytics with the
roblox-game-health skill (`saves.py` plus `collect`/`rate`), never from memory.

## 1. Content does not keep players; the first 2 minutes do

- After the first few hundred new players, the typical player's whole visit was **1-3 minutes**.
  - Only about one in ten came back for a second session, and day-1 return for ad players was far lower.
  - There were no purchases at all.
  - Most of the zones, fusion, eggs and PvP were never seen by most players.
- **Build the first 2 minutes before the 60th zone.** The plan for the next game should have a "minute 0-5"
  section as detailed as the systems list: what the player sees, does and wins at 10 s, 30 s, 1 min, 2 min, 5 min.
- **The first fights must be winnable.** The clearest complaint in the in-game mailbox on launch night was a
  player who lost their first four fights and said they would quit. Two fixes followed: the first catch always
  succeeds, and an "early wins" boost (foes do half damage, double XP).

## 2. Read the raw rows before you fix anything

- A funnel drop tells you WHERE players leave. The individual saves often tell you WHY.
  - Making the first boss easier did nothing measurable.
  - The rows showed the real cause. Every loser had **0 wild wins and a starting-level team**: the first catch
    could not miss, so they caught by throwing, skipped every battle, then met the boss.
  - Sending them to win 2 battles first worked: players who won 2 battles then beat the boss several times
    more often than those who had not.
- **Cross every funnel step with progress fields** (level, wins, catches) before naming a cause.
- **Change one thing at a time, and write the prediction down first** (roblox-liveops `changes.md`).
  - First catch guaranteed: win -> catch went to 100%. A hit.
  - Easier boss: no effect.
  - Win 2 battles first: the mechanism worked, but most players still left before winning 2.
  - Next: denser first-zone spawns so the 2 wins come quickly.
- **Record the exact publish time of every change.** Several before/after splits had to use guesses, which blurs
  every measurement. Note the time when you press Publish.

## 3. Give a reason to come back, in session 1

- Players who used the **offline-growing area** (creatures grow and earn currency while you are away) came back
  about three times as often as everyone else.
  - But only a small fraction ever found it. Its tip card needed 2+ creatures placed there, which new players
    rarely had.
- **Plan the day-2 hook from the start, and introduce it in the first session**, before the player has decided
  to leave. Say it plainly: *"Come back another day to collect your rewards!"*
- **Offline progress, daily quests, a growing thing to check on** are the strongest return reasons.
  - Teach one of them early.
  - Not behind a progress gate most players never reach.

## 4. Ads amplify whatever the first minutes already do

- **Judge ads by cost per PLAY, never click rate.**
  - An Engagement campaign spent money for almost no engaged players.
  - Over-the-top ads clicked best and converted worst (a small share of clicks played). Honest gameplay ads
    converted several times better.
- **Ad players are a different audience.**
  - Ad players picked a starter less often and came back about half as often as organic players. Many left
    within 20 seconds, before the game had loaded.
- **Don't scale ads until the first minutes hold players.** Money spent before that mostly buys players who
  leave. Run a small campaign for 2-3 days, decide the pass/fail rule before you look, and judge per creative.
- **Thumbnails: copy the formula of the top games, never the picture.**
  - The formula: one clear verb, the avatar plus one big creature, a bright simple background, motion lines and
    almost no text. Rainbow "+1 LV" or "+999 DMG" pop numbers fit level-up and battle shots.
  - Your own art only: images made from renders of the game's real models, with a neutral default avatar.
  - 5-8 creatives per campaign. Roblox reviews each new ad within about 24 hours.
- **Every ad claim must be true in the game.** One live ad showed catching a creature that is fusion-only.
  Check each creature, number and feature against the config before an ad ships.
- Event art that new players can't use yet belongs on the game page, not in acquisition ads.

## 5. The store page

- **Description: 1000 characters maximum.** No "like and favourite" asks, no community-links line. Event block
  first, then one-line emoji bullets.
- **The icon is for recognition, not acquisition.** It should match the lead ad's creature and colours. For
  events, re-dress the creature (a pumpkin) rather than adding a badge.
- **Early votes swing hard.** A week-one rating can be dragged down by one night of launch frustration.

## 6. Events

- **Give events a recommended level and say it on the entrance** ("Recommended Lv12+").
  - Simulate the event against a brand-new player's team first. A new player beat the event boss only about
    half the time.
- **Tell new players where the event is**, but expect most of them to be too low-level to use it yet.

## 7. Technical traps that cost real time

- **Pre-create every server-to-client remote at server start.** A remote created on first use arrives after the
  client's 10-second wait has given up, so the feature is silently dead. This happened to two popup texts.
- **Stream before you move ReplicationFocus.** Moving the focus to a battle stage that hadn't streamed caused
  "Gameplay paused". Fix: `RequestStreamAroundAsync` first, anchor the character during the battle, release it
  after the area streams back in.
- **Make UI builders idempotent.** Streaming can dress the same object twice: the event portal showed its sign
  twice. Destroy the old copy before building.
- **Size UI from the screen, not by re-measuring it.** A popup that measured its own content every frame wobbled
  during its pop animation.
- **Studio uses its own save store.** Test-only debug seams must be gated on `RunService:IsStudio()`, and the
  Studio test save must be put back after every test.
- **Publishing is manual, and an unsaved Studio place reverts.** Remind the user to save, then publish. Keep
  a list of what each publish carries.
- **Uploads for a group game go to the group** (`--group-id`), or Studio's LoadAsset fails with "not authorized".
- **A map with no void in the camera's view:** keep the camera tilted at least 55 degrees down at bird's-eye
  height, over the first-streamed region, with a terrain ring around it. Check with rays, not screenshots.

## 8. Process that worked

- **One health check covers everything**: ads, store page, analytics, funnel by cohort, economy, mailbox
  (roblox-game-health runs all three scripts every time).
- **Analytics lag 1-2 days and small samples lie.** Rate a metric only when its sample is big enough. Say "too
  early" plainly. Small-sample "watch" flags are hints, never instructions.
- **The in-game mailbox is gold.** The two most useful notes were the "lost every fight" complaint and a
  stuck-in-the-map report. Put it in on day 1, and record step, minute and version with each note.
- **Verify in a playtest, measure frame by frame or with rays, and only then say "done".**

## The checklist for the next game

1. Write the minute-0-to-5 script before any content list. Playtest it on a phone-sized screen with a fresh save.
2. First fight impossible to lose; first catch or first core reward guaranteed; a visible win within 60 seconds.
3. A day-2 hook (offline growth, daily reward or quest) shown in session 1 with a "come back tomorrow" line.
4. Funnel ledger, analytics events, mailbox and a test place on day 1 (roblox-liveops).
5. Pre-created remotes, streaming-safe teleports, idempotent UI.
6. Launch to organic players and your own community first, then fix the biggest early drop. Only then add a
   small, honest Plays campaign judged on cost per play and day-1 return.
7. Thumbnails in the top games' formula with your own creatures; every claim true.
8. Note the publish time and the expected effect of every live change.
