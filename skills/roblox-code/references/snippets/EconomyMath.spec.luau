--!strict
-- EconomyMath.spec - copy to tests/EconomyMath.spec.luau. Two kinds of test:
--   1. the maths holds at its edges (floors, caps, NaN, the 1000.0K rollover);
--   2. the SHIPPED numbers still pace the way the design says. Swap CFG for
--      require("../src/shared/Config/EconomyConfig") so a retune that breaks pacing fails here,
--      in a second, instead of in week two of a live game. This replaces a separate calculator.
-- Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), roblox-simulator-economy.

local EconomyMath = require("../src/shared/Core/EconomyMath")

local CFG = {
	baseIncome = 1,
	upgrade = { baseCost = 10, costGrowth = 1.15, incomePerLevel = 1, maxLevel = 40 },
	rebirth = { baseRequirement = 1e6, requirementGrowth = 1.8, multiplierPerRebirth = 0.5 },
	offline = { maxHours = 8, efficiency = 0.5 },
}

local function near(actual: number, expected: number, tolerance: number, label: string)
	assert(math.abs(actual - expected) <= tolerance, `{label}: expected ~{expected}, got {actual}`)
end

local function rebirthWait(k: number): number
	local rb, up = CFG.rebirth, CFG.upgrade
	local income = CFG.baseIncome + up.maxLevel * up.incomePerLevel
	return EconomyMath.secondsToEarn(
		EconomyMath.rebirthRequirement(rb.baseRequirement, rb.requirementGrowth, k),
		income * EconomyMath.rebirthMultiplier(rb.multiplierPerRebirth, k)
	)
end

return {
	["level price is floored"] = function()
		assert(EconomyMath.levelCost(10, 1.15, 1) == 11, "11.5 floors to 11")
	end,

	["buy max spends exactly what it reports and one more level is unaffordable"] = function()
		local owned, money = 4, 1000
		local count, spent = EconomyMath.maxAffordable(10, 1.15, owned, money, 100)
		assert(spent == EconomyMath.cumulativeCostExact(10, 1.15, owned, owned + count))
		assert(spent <= money)
		assert(spent + EconomyMath.levelCost(10, 1.15, owned + count) > money)
	end,

	["buy max stops at maxLevel and refuses inputs that would never end"] = function()
		assert((EconomyMath.maxAffordable(10, 1, 0, 1e12, 25)) == 25)
		assert(not pcall(EconomyMath.maxAffordable, 0.5, 1.15, 0, 100, 10), "price 0")
		assert(not pcall(EconomyMath.maxAffordable, 10, 1.15, 0, math.huge, 10), "inf money")
	end,

	["trySpend is all or nothing"] = function()
		local wallet = { Coins = 100, Gems = 5 }
		assert(not EconomyMath.trySpend(wallet, { Coins = 60, Gems = 10 }))
		assert(wallet.Coins == 100, "a failed spend must not touch any currency")
		assert(not EconomyMath.trySpend(wallet, { Coins = -10 }), "negative cost")
		assert(not EconomyMath.trySpend(wallet, { Coins = 0 / 0 }), "NaN cost")
		assert(EconomyMath.trySpend(wallet, { Coins = 60, Gems = 5 }))
		assert(wallet.Coins == 40 and wallet.Gems == 0)
	end,

	["tampered or old save values repair to safe numbers"] = function()
		assert(EconomyMath.sanitizeAmount(0 / 0) == 0)
		assert(EconomyMath.sanitizeAmount(math.huge) == 0)
		assert(EconomyMath.sanitizeAmount(-5) == 0)
		assert(EconomyMath.sanitizeAmount("999") == 0)
		assert(EconomyMath.sanitizeAmount(250.9) == 250)
		assert(EconomyMath.sanitizeLevel(80, 50) == 50)
	end,

	["offline pay is capped and a backwards clock pays nothing"] = function()
		assert(EconomyMath.offlineIncome(48 * 3600, 10, 8, 1) == 8 * 3600 * 10)
		assert(EconomyMath.offlineIncome(-500, 10, 8, 1) == 0)
		assert(EconomyMath.offlineIncome(0 / 0, 10, 8, 1) == 0)
	end,

	["the HUD never shows 1000.0K"] = function()
		assert(EconomyMath.formatNumber(999950) == "1.0M")
		assert(EconomyMath.formatNumber(999949) == "999.9K")
		assert(EconomyMath.formatNumber(1e63) == "1.0Vg")
		assert(EconomyMath.formatNumber(1e66) == "1.00e+66")
	end,

	["shown odds and the roll read the same weights"] = function()
		local outcomes = {
			{ id = "Common", weight = 70 },
			{ id = "Rare", weight = 25 },
			{ id = "Legendary", weight = 5 },
		}
		local odds = EconomyMath.oddsPercent(outcomes)
		near(odds.Common + odds.Rare + odds.Legendary, 100, 1e-9, "sum")
		assert(EconomyMath.pickWeighted(outcomes, 0.6999) == "Common")
		assert(EconomyMath.pickWeighted(outcomes, 0.7) == "Rare")
		assert(EconomyMath.pickWeighted(outcomes, 1) == "Legendary", "NextNumber can return 1")
	end,

	["the shipped numbers: the first ten levels take 3 to 10 seconds each"] = function()
		local up = CFG.upgrade
		for owned = 0, 9 do
			local income = CFG.baseIncome + owned * up.incomePerLevel
			local wait = EconomyMath.secondsToEarn(
				EconomyMath.levelCost(up.baseCost, up.costGrowth, owned),
				income
			)
			assert(
				wait >= 3 and wait <= 10,
				`level {owned + 1} takes {wait}s, the design says 3-10`
			)
		end
	end,

	["the shipped numbers: each rebirth takes x1.2 to x1.6 as long as the last"] = function()
		-- Pinning the DESIGN. With an additive multiplier the ratio climbs towards
		-- requirementGrowth, so a retune to 3 fails here (x2.0 rising to x2.7, rebirth 8 at
		-- 137 days) before any player meets it.
		for k = 0, 6 do
			local ratio = rebirthWait(k + 1) / rebirthWait(k)
			assert(ratio >= 1.19 and ratio <= 1.61, `rebirth {k + 2} is x{ratio} the last`)
		end
	end,
}
