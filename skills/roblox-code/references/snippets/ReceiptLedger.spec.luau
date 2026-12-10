--!strict
-- ReceiptLedger.spec - copy to tests/ReceiptLedger.spec.luau. Each test is one way a real receipt
-- handler has paid out twice or lost a purchase: redelivery, a save that failed, a player whose
-- data was not loaded, a product nobody wired, a handler that threw halfway.

local ReceiptLedger = require("../src/shared/Core/ReceiptLedger")

type Profile = ReceiptLedger.Profile

local function coinsGrant(amount: number): (Profile) -> boolean
	return function(profile: Profile): boolean
		profile.Coins = (profile.Coins or 0) + amount
		return true
	end
end

local function step(profile: Profile?, purchaseId: string, grant: ((Profile) -> boolean)?, save: () -> boolean)
	return {
		purchaseId = purchaseId,
		profile = profile,
		grant = grant,
		save = save,
		now = 1000,
		cap = 100,
	}
end

local function alwaysSaves(): boolean
	return true
end

return {
	["a new receipt grants once and the id is in the profile BEFORE the save runs"] = function()
		local profile: Profile = { Coins = 0 }
		local sawIdAtSave = false
		local decision = ReceiptLedger.process(step(profile, "P1", coinsGrant(100), function()
			sawIdAtSave = ReceiptLedger.has(profile[ReceiptLedger.KEY], "P1") and profile.Coins == 100
			return true
		end))
		assert(decision == "Granted", `expected Granted, got {decision}`)
		assert(sawIdAtSave, "the save must carry the grant AND the PurchaseId together")
	end,

	["a redelivered receipt does not grant twice but still confirms"] = function()
		local profile: Profile = { Coins = 0 }
		local grant = coinsGrant(100)
		ReceiptLedger.process(step(profile, "P1", grant, alwaysSaves))
		local decision, reason = ReceiptLedger.process(step(profile, "P1", grant, alwaysSaves))
		assert(decision == "Granted", "a receipt already in the ledger is acknowledged")
		assert(reason == "already granted", `unexpected reason {reason}`)
		assert(profile.Coins == 100, `granted twice: {profile.Coins}`)
	end,

	["no loaded profile returns NotProcessedYet and never calls the grant"] = function()
		local called = false
		local decision = ReceiptLedger.process(step(nil, "P1", function(_p: Profile): boolean
			called = true
			return true
		end, alwaysSaves))
		assert(decision == "NotProcessedYet")
		assert(not called, "granted into a profile that does not exist")
	end,

	["a failed save returns NotProcessedYet and the retry does not grant again"] = function()
		local profile: Profile = { Coins = 0 }
		local grant = coinsGrant(100)
		local first = ReceiptLedger.process(step(profile, "P1", grant, function()
			return false
		end))
		assert(first == "NotProcessedYet", "never PurchaseGranted on a save that did not land")
		local second = ReceiptLedger.process(step(profile, "P1", grant, alwaysSaves))
		assert(second == "Granted")
		assert(profile.Coins == 100, `failed save led to a double grant: {profile.Coins}`)
	end,

	["a save that throws is treated as a failed save"] = function()
		local profile: Profile = {}
		local decision = ReceiptLedger.process(step(profile, "P1", coinsGrant(5), function(): boolean
			error("DataStore 502")
		end))
		assert(decision == "NotProcessedYet")
	end,

	["an unknown product records nothing"] = function()
		local profile: Profile = {}
		local decision = ReceiptLedger.process(step(profile, "P1", nil, alwaysSaves))
		assert(decision == "NotProcessedYet")
		assert(not ReceiptLedger.has(profile[ReceiptLedger.KEY], "P1"), "recorded a receipt nobody granted")
	end,

	["a handler that throws or refuses records nothing"] = function()
		local profile: Profile = {}
		local threw = ReceiptLedger.process(step(profile, "P1", function(_p: Profile): boolean
			error("boom")
		end, alwaysSaves))
		local refused = ReceiptLedger.process(step(profile, "P2", function(_p: Profile): boolean
			return false
		end, alwaysSaves))
		assert(threw == "NotProcessedYet" and refused == "NotProcessedYet")
		assert(#profile[ReceiptLedger.KEY] == 0, "a failed grant must not be marked as granted")
	end,

	["the cap keeps the newest ids and drops the oldest"] = function()
		local ledger: ReceiptLedger.Ledger = {}
		for i = 1, 5 do
			ReceiptLedger.record(ledger, `P{i}`, i, 3)
		end
		assert(#ledger == 3, `cap not applied: {#ledger}`)
		assert(ledger[1].id == "P3" and ledger[3].id == "P5", "oldest must go first")
		ReceiptLedger.record(ledger, "P5", 99, 3)
		assert(#ledger == 3, "recording a known id must not duplicate it")
	end,

	["a corrupt saved ledger is repaired, not trusted"] = function()
		local clean = ReceiptLedger.sanitize({ { id = "A", at = 1 }, { id = "A", at = 2 }, { at = 3 }, "junk", { id = 5 } })
		assert(#clean == 1 and clean[1].id == "A", `sanitize kept {#clean} entries`)
		assert(#ReceiptLedger.sanitize("not a table") == 0)
		assert(#ReceiptLedger.sanitize(nil) == 0)
	end,
}
