--!strict
local FunnelLedger = require("../src/shared/Core/FunnelLedger")

return {
	["a step logs once"] = function()
		local s = FunnelLedger.fresh()
		local log1 = FunnelLedger.advance(s, "Onboarding", 1)
		local log2 = FunnelLedger.advance(s, "Onboarding", 1)
		assert(log1 == true and log2 == false, "the repeat must not log")
	end,
	["an earlier step never logs after a later one"] = function()
		local s = FunnelLedger.fresh()
		FunnelLedger.advance(s, "Onboarding", 3)
		local log = FunnelLedger.advance(s, "Onboarding", 2)
		assert(log == false, "step 2 after step 3 must not log")
		assert(FunnelLedger.last(s, "Onboarding") == 3, "last stays 3")
	end,
	["a skip is counted, not hidden"] = function()
		local s = FunnelLedger.fresh()
		FunnelLedger.advance(s, "Onboarding", 1)
		local log, skipped = FunnelLedger.advance(s, "Onboarding", 4)
		assert(log == true and skipped == 2, `expected 2 skipped, got {skipped}`)
	end,
	["funnels are independent"] = function()
		local s = FunnelLedger.fresh()
		FunnelLedger.advance(s, "Onboarding", 5)
		local log = FunnelLedger.advance(s, "Zones", 1)
		assert(log == true, "a different funnel starts at 0")
	end,
	["a save that played before the ledger is legacy and never logs"] = function()
		local s = FunnelLedger.adopt(nil, true)
		assert(s.legacy, "progress without a ledger = legacy")
		local log = FunnelLedger.advance(s, "Onboarding", 1)
		assert(log == false, "legacy never logs")
	end,
	["a fresh save is not legacy"] = function()
		local s = FunnelLedger.adopt(nil, false)
		assert(not s.legacy, "no progress = fresh")
	end,
	["an existing ledger is kept as saved"] = function()
		local saved = { legacy = false, steps = { Onboarding = 4 } }
		local s = FunnelLedger.adopt(saved, true)
		assert(not s.legacy, "a saved ledger keeps its legacy flag even with progress")
		assert(FunnelLedger.last(s, "Onboarding") == 4, "steps survive a rejoin")
	end,
	["minutes floor and never go negative"] = function()
		assert(FunnelLedger.minutes(1000, 1119) == 1, "119 s = 1 min")
		assert(FunnelLedger.minutes(1000, 900) == 0, "clock skew = 0")
	end,
}
