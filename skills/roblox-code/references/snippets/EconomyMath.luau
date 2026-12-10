--!strict
-- EconomyMath - pure maths for simulator, tycoon, clicker and idle economies. Copy to
-- src/shared/Core/EconomyMath.luau unchanged. No Instances, no services, no yielding, so the
-- spec (EconomyMath.spec.luau beside this file) runs under `lune run test` and the server runs
-- the exact maths the spec proved. Every number it is fed comes from Config/EconomyConfig.
-- Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), roblox-simulator-economy.

local EconomyMath = {}

-- One suffix per factor of 1000. Index 1 is 1e3 (K); index 21 is 1e63 (Vg).
EconomyMath.SUFFIXES = {
	"K",
	"M",
	"B",
	"T",
	"Qa",
	"Qi",
	"Sx",
	"Sp",
	"Oc",
	"No",
	"Dc",
	"Ud",
	"Dd",
	"Td",
	"Qad",
	"Qid",
	"Sxd",
	"Spd",
	"Ocd",
	"Nod",
	"Vg",
}

export type WeightedOutcome = { id: string, weight: number }

local function isFinite(value: number): boolean
	return value == value and value ~= math.huge and value ~= -math.huge
end

--- Price of the next level when `owned` levels are owned: floor(base * growth ^ owned).
function EconomyMath.levelCost(base: number, growth: number, owned: number): number
	return math.floor(base * growth ^ owned)
end

--- Smooth cost from `from` to `to` levels (geometric series, no per-level floor).
function EconomyMath.cumulativeCost(base: number, growth: number, from: number, to: number): number
	if to <= from then
		return 0
	end
	if growth == 1 then
		return base * (to - from)
	end
	return base * growth ^ from * (growth ^ (to - from) - 1) / (growth - 1)
end

--- What players actually pay from `from` to `to`: the sum of floored per-level prices.
function EconomyMath.cumulativeCostExact(
	base: number,
	growth: number,
	from: number,
	to: number
): number
	local total = 0
	for level = from, to - 1 do
		total += EconomyMath.levelCost(base, growth, level)
	end
	return total
end

--- Buy max: how many levels `money` buys from `owned`, never past `maxLevel`. Returns the
--- count and the total. Walks real prices (the log formula is off by one with floored
--- prices). Errors on a price below 1 or non-finite input, which would loop forever.
function EconomyMath.maxAffordable(
	base: number,
	growth: number,
	owned: number,
	money: number,
	maxLevel: number
): (number, number)
	if not isFinite(money) or not isFinite(maxLevel) then
		error("maxAffordable: money and maxLevel must be finite", 2)
	end
	local count, spent = 0, 0
	while owned + count < maxLevel do
		local price = EconomyMath.levelCost(base, growth, owned + count)
		if price < 1 then
			error("maxAffordable: every price must be at least 1 (raise baseCost)", 2)
		end
		if spent + price > money then
			break
		end
		spent += price
		count += 1
	end
	return count, spent
end

--- Currency needed for the next rebirth after `done` rebirths.
function EconomyMath.rebirthRequirement(base: number, growth: number, done: number): number
	return math.floor(base * growth ^ done)
end

--- Additive income multiplier after `done` rebirths.
function EconomyMath.rebirthMultiplier(perRebirth: number, done: number): number
	return 1 + done * perRebirth
end

--- Seconds to earn `amount` at `perSecond`; math.huge when there is no income.
function EconomyMath.secondsToEarn(amount: number, perSecond: number): number
	if not (perSecond > 0) then
		return math.huge
	end
	return amount / perSecond
end

--- Offline pay: server-clock seconds away, capped at maxHours, scaled, floored.
--- Zero, negative (clock went back) or NaN time away pays nothing.
function EconomyMath.offlineIncome(
	secondsAway: number,
	perSecond: number,
	maxHours: number,
	efficiency: number
): number
	if not (secondsAway > 0) then
		return 0
	end
	return math.floor(math.min(secondsAway, maxHours * 3600) * perSecond * efficiency)
end

--- Spend several currencies at once, or none. The wallet changes only when every cost is a
--- finite, non-negative number the wallet covers. Never yields, so a check and its spend
--- cannot be split by a second request.
function EconomyMath.trySpend(wallet: { [string]: number }, costs: { [string]: number }): boolean
	for currency, cost in costs do
		if type(cost) ~= "number" or not isFinite(cost) or cost < 0 then
			return false
		end
		if (wallet[currency] or 0) < cost then
			return false
		end
	end
	for currency, cost in costs do
		wallet[currency] = (wallet[currency] or 0) - cost
	end
	return true
end

--- Repair one stored amount: anything not a finite, non-negative number becomes 0;
--- fractions are floored. Never errors.
function EconomyMath.sanitizeAmount(value: unknown): number
	if type(value) ~= "number" or not isFinite(value) or value < 0 then
		return 0
	end
	return math.floor(value)
end

--- Repair one stored level: a whole number from 0 to maxLevel.
function EconomyMath.sanitizeLevel(value: unknown, maxLevel: number): number
	return math.min(EconomyMath.sanitizeAmount(value), maxLevel)
end

local function totalWeight(outcomes: { WeightedOutcome }): number
	if #outcomes == 0 then
		error("weighted outcomes: the list is empty", 3)
	end
	local total = 0
	for _, outcome in outcomes do
		local w = outcome.weight
		if type(w) ~= "number" or not isFinite(w) or w <= 0 then
			error(`weighted outcomes: "{outcome.id}" needs a finite weight above 0`, 3)
		end
		total += w
	end
	return total
end

--- Percent chance of each outcome, keyed by id. Feed it the SAME list the server rolls
--- (after any boost or pity) so the odds panel and the roll cannot drift apart.
function EconomyMath.oddsPercent(outcomes: { WeightedOutcome }): { [string]: number }
	local total = totalWeight(outcomes)
	local percents: { [string]: number } = {}
	for _, outcome in outcomes do
		percents[outcome.id] = outcome.weight / total * 100
	end
	return percents
end

--- Pick an outcome id from `unit`, a uniform number in [0, 1] (Random:NextNumber()).
--- A unit of 1 or more returns the last outcome.
function EconomyMath.pickWeighted(outcomes: { WeightedOutcome }, unit: number): string
	local target = unit * totalWeight(outcomes)
	local running = 0
	for _, outcome in outcomes do
		running += outcome.weight
		if target < running then
			return outcome.id
		end
	end
	return outcomes[#outcomes].id
end

--- Display only: 999 -> "999", 1500 -> "1.5K", 999950 -> "1.0M" (rounds BEFORE choosing the
--- suffix, so it never prints "1000.0K"). Past the last suffix, scientific notation.
--- Never parse the result back into a number.
function EconomyMath.formatNumber(value: number, decimals: number?): string
	local places = decimals or 1
	if value ~= value then
		return "nan"
	elseif value == math.huge then
		return "inf"
	elseif value == -math.huge then
		return "-inf"
	end
	local sign = if value < 0 then "-" else ""
	local scaled = math.abs(value)
	if scaled < 1000 then
		return sign .. string.format("%d", math.floor(scaled))
	end
	local tier = 0
	while scaled >= 1000 and tier < #EconomyMath.SUFFIXES do
		scaled /= 1000
		tier += 1
	end
	if scaled >= 1000 then
		return sign .. string.format("%.2e", math.abs(value))
	end
	local factor = 10 ^ places
	local rounded = math.floor(scaled * factor + 0.5) / factor
	if rounded >= 1000 then
		if tier == #EconomyMath.SUFFIXES then
			return sign .. string.format("%.2e", math.abs(value))
		end
		rounded /= 1000
		tier += 1
	end
	return sign .. string.format(`%.{places}f`, rounded) .. EconomyMath.SUFFIXES[tier]
end

return EconomyMath
