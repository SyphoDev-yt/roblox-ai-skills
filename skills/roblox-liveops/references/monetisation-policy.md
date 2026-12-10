# Monetisation rules the shop gate encodes (stage 4)

Sources were opened on 2026-10-15. The wider fact sheet is `analytics-api.md`
(sections 4 to 6).

## Paid random items

Source: https://create.roblox.com/docs/production/monetization/paid-random-items

- **What counts.** Random items "purchased directly or indirectly with Robux".
  That "includes random items purchased with paid in-game currency", and keys,
  re-roll tokens or spin tickets bought with Robux. The page sorts them into
  capsule, enhancement, combination and **probability modifier** items. Its
  examples of a probability modifier are luck boosts, pity systems, **enhanced
  resource drops** and rate-up scrolls.
- **Odds.** Show every outcome with its numerical odds, as percentages that sum
  to exactly 100%, before the spend. Long decimals may be rounded with a
  disclaimer. A bare (i) icon is not enough; use a labelled pop-up. A paid item
  that changes other odds must be explained before purchase and its effect shown
  numerically, updated while it is active.
- **Free random rewards** earned without Robux or in-game currency need no odds.
  The page does not say whether a paid boost changes that. Treat it as an open
  question, not a yes.
- **Restricted players.** When `PolicyService:GetPolicyInfoForPlayerAsync(player)`
  returns `ArePaidRandomItemsRestricted`, do one of these: an unpaid path, a fixed
  disclosed order, direct purchase at expected value, hide the item, block the
  purchase with a message, or move the player out of that part of the game.
  `IsPaidItemTradingAllowed = false` means no trading of paid outcomes.

In the contract: a product with a `random` block declares `kind` (`outcome` or
`probability_modifier`), an odds source (`odds` literal, `odds_from`
config weights, or `chance_from` one config probability), a
`restricted_treatment`, and `disclosure` (where the odds show). Config sources are
read through lune, so the table checked is the table shipped.

## Scarcity and pressure

Source: https://create.roblox.com/docs/production/monetization

- Never claim an item is almost gone or time-limited when it isn't. No
  auto-restarting countdowns, no permanent "deal of the day".
- Avoid urgent wording to minors: "BUY BEFORE IT'S GONE!" becomes "Open Shop".
- Developer products have no stock setting. A "1,000 stock" item is your own
  server-side counter in front of a developer product, so the shop shows the true
  remaining count from the server, or none at all. Real Roblox Limiteds are avatar
  items only (paid Limiteds max 3,000 copies).

In the contract: a `scarce` product needs `stock`, `restocks: false` and
`shows_true_count: true`. Product names and descriptions in the config, and
tutorial texts, are scanned for pressure words.

## Cash packs and over-powered products

From the video, not from Roblox: "no cash packs", and his products "potentially
fried our economy". So `banned` defaults to `["cash_pack"]` (a product granting a
soft currency) and `pace_sim.py --with-purchases` measures how far each product
moves the milestones.

## Settling a policy question

`"policy": "open: <the question>"` turns the random-item wiring gaps into HOLDs.
`check` stays green and prints them; `check --release` fails. The answer is
the user's. When it is settled, write `"settled: <answer, source, date>"` and either
wire the treatment and disclosure (gaps then fail `check`) or, if the product is
not a paid random item, remove its `random` block and say why in `settled:`.

## Worked example (a creature-collection pilot, 2026-10-15)

- **x2 Drops** doubles how many random bag items a player finds, plus a soft
  currency. "Enhanced resource drops" is on Roblox's list, so this was left OPEN
  for the owner to settle. If it
  counts, the Store card needs the item odds and the pass's effect, restricted
  players need a treatment, and the GameConfig comment saying the questionnaire's
  paid-random answer "stays No" has to change.
- **x2 Upgrade Tokens** doubles the 30% rematch token. The same question, smaller.
- **Upgrade Tokens** are sold for Robux, so they are a paid currency. They buy
  fusions, which are deterministic (type pair -> species), so no paid random item.
