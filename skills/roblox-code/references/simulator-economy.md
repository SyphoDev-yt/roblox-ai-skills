# Simulator economy

Read this for simulator, tycoon, clicker and idle economies: upgrade prices, income per second,
rebirths, offline earnings, big-number display, and paid eggs or crates.

Choose the numbers with a spec that pins the pacing **before** writing gameplay code. Then
implement them so the server owns every amount. A balance pass must be a Config edit, and the
specs must tell you within a second whether it broke the pacing.

---

## Where it lives

```
src/shared/Core/EconomyMath.luau        pure maths   <- references/snippets/EconomyMath.luau
tests/EconomyMath.spec.luau             edges + pacing <- references/snippets/EconomyMath.spec.luau
src/shared/Config/EconomyConfig.luau    every number (replicated: the client shows prices from it)
src/server/Services/EconomyService.luau sessions, income tick, purchase handlers
src/shared/Net.luau                     BuyUpgrade, BuyMax, Rebirth, OpenEgg, WalletChanged
```

Copy both snippets unchanged. They pass all four gates in a fresh scaffold (checked
2026-12-01, 10 tests). The config can sit in `ReplicatedStorage` because the server never reads
an amount from the client.

```lua
-- src/shared/Config/EconomyConfig.luau
return {
	BaseIncome = 1,
	Upgrades = {
		Income = { Currency = "Coins", BaseCost = 10, CostGrowth = 1.15, IncomePerLevel = 1, MaxLevel = 100 },
	},
	Rebirth = { BaseRequirement = 1e6, RequirementGrowth = 1.8, MultiplierPerRebirth = 0.5 },
	Offline = { MaxHours = 8, Efficiency = 0.5 },
	Eggs = {
		Basic = {
			Price = { Coins = 500 },
			Outcomes = { { id = "Cat", weight = 70 }, { id = "Dog", weight = 25 }, { id = "Dragon", weight = 5 } },
		},
	},
}
```

---

## Formulas

| Quantity | Formula | Notes |
|---|---|---|
| Next level price | `floor(baseCost * costGrowth ^ owned)` | 1.07-1.15 for upgrades bought many times; 1.5-3 for rare big ones |
| Cost from level a to b | `baseCost * g^a * (g^(b-a) - 1) / (g - 1)` | players pay the floored sum, slightly less |
| Buy max | walk real prices until the next exceeds the balance or `maxLevel` | the log formula is off by one with floored prices |
| Rebirth requirement k | `baseRequirement * requirementGrowth ^ k` | |
| Rebirth multiplier | `1 + k * multiplierPerRebirth` | additive grows slowly; `q ^ k` grows exponentially |
| Offline pay | `floor(min(away, maxHours * 3600) * rate * efficiency)` | away <= 0 or NaN pays 0 |

**How fast prices grow.** Price doubles every `log(2) / log(g)` levels: about every 5 levels
at `g = 1.15`, every 10 at `1.07`, every 2 at `1.5`. Level 50 at `1.5` costs about 637 million
times level 0. That is why a growth of 1.5 on an upgrade meant to be bought 50 times breaks the
game around level 20.

**Rebirth pacing.** With requirement `R0 * r^k`, an additive multiplier `1 + k*p` and a fixed
income `I` after re-buying upgrades, the wait for the next rebirth is `R_k / (I * m_k)`. The
ratio between consecutive waits is:

```
T(k+1) / T(k) = r * (1 + k*p) / (1 + (k+1)*p)
```

It starts at `r / (1 + p)` and climbs towards `r`. So with an additive multiplier, `r` alone
sets the long-run ratio. A multiplicative multiplier `q^k` gives a constant ratio `r / q`, but
then every other income source must be designed for an exponential multiplier.

Worked numbers (40 income levels, base cost 10, growth 1.15, rebirth 1e6, `p = 0.5`):

| `requirementGrowth` | Ratio column | Rebirth 8 takes |
|---|---|---|
| 3 | x2.00, x2.25, x2.40 ... x2.67 | 137 days |
| 1.8 | x1.20 rising to x1.60 | 3 days 20 hours |
| 3 with `q = 2.4` multiplicative | constant x1.25 | - |

---

## Pacing targets (starting points, not rules)

- **Early upgrades take seconds.** The first 10 levels take 3-10 s each.
- **Each rebirth takes only a little longer than the last**: x1.2 to x1.6.
- **Offline earns less than online.** Efficiency 0.25-0.5 and a cap of 8-12 hours keep playing
  worth more than idling, without zeroing players who log off.

Pin these as specs against the shipped Config, the same way the Stamina example in
`patterns.md` pins four seconds of sprint. The snippet spec has both: "the first ten levels take
3 to 10 seconds each" and "each rebirth takes x1.2 to x1.6 as long as the last". Swap its inline
`CFG` for `require("../src/shared/Config/EconomyConfig")`. Checked: retuning
`requirementGrowth` to 3 fails it with `rebirth 2 is x2 the last`. That spec replaces the
source's separate pacing calculator.

---

## Server-owned purchases

A remote carries **what the player wants** ("buy upgrade `Income`"), never an amount or a price.
The server looks up the price, checks the balance, spends and grants **without yielding in
between**, so two requests cannot both pass one balance check.

```lua
function EconomyService:KnitInit()
	self._wallet = Net.server("WalletChanged") -- server -> ONE client: wallet snapshot
	Net.server("BuyUpgrade").OnServerEvent:Connect(function(player: Player, upgradeId: unknown)
		self:_buyUpgrade(player, upgradeId)
	end)
end

function EconomyService:_buyUpgrade(player: Player, upgradeId: unknown)
	local session = self._sessions[player]
	if not session or typeof(upgradeId) ~= "string" then
		return
	end
	local upgrade = Config.Upgrades[upgradeId]
	if not upgrade then
		return -- unknown id: a request, not a fact
	end
	local owned = session.levels[upgradeId] or 0
	if owned >= upgrade.MaxLevel then
		return
	end
	local price = EconomyMath.levelCost(upgrade.BaseCost, upgrade.CostGrowth, owned)
	if EconomyMath.trySpend(session.wallet, { [upgrade.Currency] = price }) then
		session.levels[upgradeId] = owned + 1
		self._wallet:FireClient(player, table.clone(session.wallet))
	end
end
```

- `trySpend` checks every currency before subtracting any and rejects negative, NaN and
  infinite costs.
- **Buy max** uses `maxAffordable(base, growth, owned, money, maxLevel)` then one `trySpend` of
  the total. It errors on a price below 1 instead of looping forever, so keep `BaseCost >= 1`.
- **Rebirth on the server:** compare the server's balance with the requirement, then reset the
  wallet and levels and add one to the count. Never accept "I rebirthed" or a balance.
- **Rate-limit each purchase remote per player** (a cooldown in Config, for example 10 requests
  a second). One client in a loop should cost one player's requests, not the server.

## Income tick

```lua
local last = os.clock()
Guard.loop("EconomyService", 1, function()
	local now = os.clock()
	local dt = now - last
	last = now
	for player, session in self._sessions do
		session.carry += self:_incomePerSecond(session) * dt
		local whole = math.floor(session.carry)
		session.carry -= whole
		session.wallet.Coins = (session.wallet.Coins or 0) + whole
		self._wallet:FireClient(player, table.clone(session.wallet))
	end
end)
```

Real elapsed time, so a slow frame does not lose income. The `carry` field keeps fractional
multipliers (x1.5 on 41/s) from being floored away every second. `Guard.loop` keeps one bad tick
from killing income for the rest of the session (see `snippets/Guard.luau`).

---

## Save data and offline time

Persistence itself is in `datastores.md`. The economy's part:

- **Repair on load, never error.** `sanitizeAmount` turns non-numbers, NaN, infinity and
  negatives into 0 and floors fractions. `sanitizeLevel` also clamps to the current `MaxLevel`.
  Drop unknown upgrade ids and log what was repaired, so old versions and edited data load
  cleanly.
- **Never save NaN or infinity.** Run the same sanitizers before save.
- **Offline time comes from the server clock only.** Save `lastSeen = os.time()` on the server
  when the player leaves. On join, `away = os.time() - lastSeen`. A missing or future
  `lastSeen` counts as now, which pays nothing. Never accept a timestamp from the client.
- **Precision.** Luau numbers are doubles, exact for integers up to `2^53` (about `9e15`).
  Above that, adding a small income to a big balance can round away to nothing. If balances can
  pass about `1e15`, store a mantissa and exponent (or a base-10 log) and compare in that form.

---

## Big-number display

`EconomyMath.formatNumber(value, decimals?)` uses K, M, B, T, Qa, Qi, Sx, Sp, Oc, No, Dc, Ud, Dd,
Td, Qad, Qid, Sxd, Spd, Ocd, Nod, Vg (`1e63`), then scientific notation.

- **The rollover bug:** `999950 / 1000 = 999.95`, which rounds to `"1000.0K"`. Round first; if the
  rounded value reaches 1000, move up a suffix (`"1.0M"`). The spec covers it.
- Format on the client, for display only. Never parse a formatted string back into a number.

---

## Paid random items (eggs, crates, spins)

Roblox's paid random items policy applies when a random item is bought with Robux, directly,
through a currency bought with Robux, or inside a paid pack. The implementation rule does not
change with the policy wording: **build the odds panel and the roll from one list.**

- Client: `EconomyMath.oddsPercent(outcomes)` for the panel.
- Server: `EconomyMath.pickWeighted(outcomes, rng:NextNumber())` from the **same** list, after any
  boost or pity is applied. `Random:NextNumber()` can return 1; `pickWeighted` maps that to the
  last outcome.
- Before the spend, check `PolicyService:GetPolicyInfoForPlayerAsync(player)`. It yields, so call
  it **before** `trySpend`, then check the session still exists. If the lookup fails, treat the
  player as restricted. When `ArePaidRandomItemsRestricted` is true, apply a restricted-player
  treatment chosen on purpose.
- When an outcome can be owned only once, remove it from both the shown and the rolled list for
  that player.

Policy points as summarized by the source (verified there 2026-11-30, **not re-verified here**;
re-read the Creator Hub page "paid random items" before shipping):

- Show every outcome and its real odds as percentages before purchase. Long decimals may be
  rounded, with a note that the total may not be exactly 100%.
- If the list does not fit, open it from a control labelled "Info" or "Details" visible before
  purchase. An "(i)" icon alone is not enough.
- Luck boosts and pity count: explain them in numbers before purchase and show the boosted odds
  while active.
- Every outcome must give the buyer something. No "nothing" result.
- Restricted players get a listed treatment (free earnable path, fixed disclosed order, direct
  purchase, hide, or block with a message). When `IsPaidItemTradingAllowed` is false, they must
  not trade paid outcomes.
- Declare paid random items in the Content Maturity questionnaire. Studio's Player Emulator can
  toggle the two policy flags for testing.

---

## Symptoms

| Symptom | Likely cause | Fix |
|---|---|---|
| Rebirth 6 takes weeks | `RequirementGrowth` far above the multiplier's growth | the pacing spec; lower it or go multiplicative |
| Prices outrun income after ~20 levels | `CostGrowth` 1.5+ on a many-level upgrade | 1.07-1.15 |
| Late game breaks after a few rebirths | `1.5 ^ k` multiplier without a matching requirement curve | keep `r / q` near the ratio you want |
| Players gain currency they did not earn | remote accepts an amount, or the check is client-side | send ids; price on the server |
| Two purchases pass one balance check | handler yields between check and spend | spend before any yield |
| Buy max freezes the server | uncapped loop or a price of 0 | `maxLevel`; `BaseCost >= 1` |
| Offline pays days of income | client timestamp, no cap, corrupt `lastSeen` | server clock, cap, future = now |
| HUD shows "1000.0K" | suffix chosen before rounding | `formatNumber` |
| Save fails or loads as garbage | NaN or infinity in the wallet | sanitize on save and load |
| Odds panel wrong after a one-per-player pet | owned outcome still in the list | filter both lists the same way |

Where this differs from the source: `typeof` instead of `type` on remote payloads (see
`traps.md`), remotes declared in `Net.luau` and wired in a Knit service, Config keys in
PascalCase, and the Lune pacing calculator replaced by design-pinning specs. The source also
points at Studio's own skills for ConfigService and AnalyticsService: now routed as
`rbx-configs-experimentation` and `rbx-instrument-analytics` in `roblox-official-skills.md`.

Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), roblox-simulator-economy, 2026-12-01.
