--!strict
local CT = require("../src/shared/Core/ContextualTutorials")
local Liveops = require("../src/shared/Config/Liveops")

local function c(var: string, op: string, value: any): CT.Cond
	return { var = var, op = op, value = value }
end

local function rules(): CT.Rules
	return {
		enabled = true,
		minGapSeconds = 60,
		afterStep = "Payout",
		pauseWhen = { { c("inBattle", "==", true) } },
		list = {
			{ key = "Eggs", when = { c("eggs", ">=", 1) }, title = "Egg", body = "Hatch it" },
			{
				key = "Shop",
				when = { c("coins", ">=", 10), c("level", ">", 2) },
				title = "Shop",
				body = "Spend",
			},
		},
	}
end

local READY = { eggs = 1, coins = 50, level = 5, inBattle = false }

return {
	["nothing fires during onboarding"] = function()
		local m = CT.memory(nil, 0)
		local t, why = CT.pick(rules(), READY, m, 1000, false)
		assert(t == nil and why == "onboarding", `got {why}`)
	end,
	["the first eligible tutorial in list order fires, and only one"] = function()
		local m = CT.memory(nil, 0)
		local t = CT.pick(rules(), READY, m, 1000, true)
		assert(t and t.key == "Eggs", "Eggs is first in the list")
	end,
	["each tutorial fires once"] = function()
		local m = CT.memory(nil, 0)
		local r = rules()
		local seen: { [string]: number } = {}
		for now = 100, 5000, 10 do
			local t = CT.pick(r, READY, m, now, true)
			if t then
				seen[t.key] = (seen[t.key] or 0) + 1
				CT.mark(m, t.key, now)
			end
		end
		assert(seen.Eggs == 1 and seen.Shop == 1, "each exactly once")
	end,
	["no two tutorials within minGapSeconds"] = function()
		local m = CT.memory(nil, 0)
		local r = rules()
		local last = -math.huge
		for now = 60, 5000, 1 do
			local t = CT.pick(r, READY, m, now, true)
			if t then
				assert(now - last >= r.minGapSeconds, `fired {now - last}s after the last one`)
				last = now
				CT.mark(m, t.key, now)
			end
		end
	end,
	["the session start counts as the last tutorial"] = function()
		local m = CT.memory(nil, 500)
		local t, why = CT.pick(rules(), READY, m, 530, true)
		assert(t == nil and why == "gap", "30 s into the session is inside the 60 s gap")
		assert(CT.pick(rules(), READY, m, 560, true) ~= nil, "60 s in, it fires")
	end,
	["a saved seen-set survives a rejoin"] = function()
		local m = CT.memory({ Eggs = true }, 0)
		local t = CT.pick(rules(), READY, m, 1000, true)
		assert(t and t.key == "Shop", "Eggs was seen last session")
	end,
	["nothing fires while a pause expression holds"] = function()
		local m = CT.memory(nil, 0)
		local s = table.clone(READY)
		s.inBattle = true
		local t, why = CT.pick(rules(), s, m, 1000, true)
		assert(t == nil and why == "paused", `got {why}`)
	end,
	["every condition of a trigger must hold"] = function()
		local m = CT.memory({ Eggs = true }, 0)
		local s = table.clone(READY)
		s.level = 2
		assert(CT.pick(rules(), s, m, 1000, true) == nil, "level > 2 fails, so Shop waits")
	end,
	["a missing state variable never fires"] = function()
		local ok, why = CT.holds(c("ghost", ">=", 1), READY)
		assert(
			not ok and why and string.find(why, "ghost"),
			"missing var is false, with the reason"
		)
		local m = CT.memory(nil, 0)
		local t = CT.pick(rules(), { coins = 50, level = 5, inBattle = false }, m, 1000, true)
		assert(t and t.key == "Shop", "Eggs is skipped (no eggs var), Shop fires")
	end,
	["comparing a non-number with < is false, not an error"] = function()
		local ok = CT.holds(c("inBattle", ">", 0), READY)
		assert(not ok, "boolean > number is false")
	end,
	["the game's generated tutorials only read declared state variables"] = function()
		local T = Liveops.Tutorials
		local declared: { [string]: boolean } = {}
		for _, v in T.stateVars do
			declared[v] = true
		end
		for _, t in T.list do
			assert(#t.when > 0, `{t.key} has no trigger`)
			for _, cnd in t.when do
				assert(declared[cnd.var], `{t.key} reads undeclared '{cnd.var}'`)
			end
		end
		for _, p in T.pauseWhen do
			for _, cnd in p do
				assert(declared[cnd.var], `pauseWhen reads undeclared '{cnd.var}'`)
			end
		end
	end,
	["the game's tutorials, walked by a fresh player, never break the rules"] = function()
		local T = Liveops.Tutorials
		if not T.enabled then
			return
		end
		-- a state where every trigger holds and no pause does
		local state: { [string]: any } = {}
		for _, v in T.stateVars do
			state[v] = 1e9
		end
		for _, t in T.list do
			for _, cnd in t.when do
				if type(cnd.value) == "boolean" then
					state[cnd.var] = if cnd.op == "==" then cnd.value else not cnd.value
				elseif cnd.op == "<" or cnd.op == "<=" or cnd.op == "==" then
					state[cnd.var] = if cnd.op == "<" then cnd.value - 1 else cnd.value
				end
			end
		end
		for _, p in T.pauseWhen do
			local cnd = p[1]
			if type(cnd.value) == "boolean" then
				state[cnd.var] = if cnd.op == "==" then not cnd.value else cnd.value
			end
		end
		for _, p in T.pauseWhen do
			assert(not CT.all(p, state), "a pause expression shares a variable with a trigger")
		end
		local m = CT.memory(nil, 0)
		local shown, last = 0, 0
		for now = 1, 60 * 60 do
			local t = CT.pick(T, state, m, now, true)
			if t then
				assert(now - last >= T.minGapSeconds, `{t.key} came {now - last}s after the last`)
				shown += 1
				last = now
				CT.mark(m, t.key, now)
			end
		end
		assert(shown == #T.list, `{shown} of {#T.list} tutorials shown in an hour`)
	end,
	["disabled rules fire nothing"] = function()
		local r = rules()
		r.enabled = false
		assert(CT.pick(r, READY, CT.memory(nil, 0), 1000, true) == nil, "disabled")
	end,
}
