--!strict
-- ReceiptLedger - the grant-exactly-once decision for developer product receipts. Copy to
-- src/shared/Core/ReceiptLedger.luau unchanged. Pure: no Instances, no services, no Enum, so the
-- spec (ReceiptLedger.spec.luau beside this file) runs under `lune run test`. The edge
-- (Purchases.server.luau) passes in the loaded profile, the product's grant function and a save
-- function, and maps the returned decision onto Enum.ProductPurchaseDecision.
--
-- The rule it enforces, in order:
--   1. no loaded profile                     -> NotProcessedYet (Roblox redelivers on rejoin)
--   2. PurchaseId not in the ledger yet      -> grant, then record the id, with NO yield between
--   3. save the profile under the session lock
--   4. PurchaseGranted ONLY if that save landed. A failed save returns NotProcessedYet; the grant
--      and the id stay in memory together, so a redelivery (or the next autosave) can never grant
--      it a second time.
-- Grounded in create.roblox.com MarketplaceService.ProcessReceipt (checked 2026-12-02). Shape of
-- the problem from nonlooped/roblox-suite roblox-gamepasses (MIT).

local ReceiptLedger = {}

export type Entry = { id: string, at: number }
export type Ledger = { Entry }
export type Profile = { [string]: any }
export type Decision = "Granted" | "NotProcessedYet"

export type Step = {
	purchaseId: string,
	profile: Profile?, -- nil: player not in this server, or data not loaded (or load failed)
	grant: ((profile: Profile) -> boolean)?, -- nil: no handler for this product id
	save: () -> boolean, -- true only when the write containing the ledger landed
	now: number,
	cap: number, -- newest `cap` purchase ids are kept
}

-- The key the ledger lives under in the saved profile. One place, so a rename is one edit.
ReceiptLedger.KEY = "Receipts"

--- Repairs whatever came out of a save into a valid ledger: drops entries without a string id,
--- duplicates and a non-table value. Run on load (and it runs on every process call).
function ReceiptLedger.sanitize(value: unknown): Ledger
	local out: Ledger = {}
	if type(value) ~= "table" then
		return out
	end
	local seen: { [string]: boolean } = {}
	for _, entry in value :: { any } do
		if
			type(entry) == "table"
			and type(entry.id) == "string"
			and entry.id ~= ""
			and not seen[entry.id]
		then
			seen[entry.id] = true
			local at = if type(entry.at) == "number" and entry.at == entry.at then entry.at else 0
			table.insert(out, { id = entry.id, at = at })
		end
	end
	return out
end

function ReceiptLedger.has(ledger: Ledger, purchaseId: string): boolean
	for _, entry in ledger do
		if entry.id == purchaseId then
			return true
		end
	end
	return false
end

--- Appends the id (if new) and trims the OLDEST entries down to `cap`. Mutates and returns the
--- ledger. Only a count cap, never an age cap: Roblox can redeliver an unresolved receipt long
--- after the purchase (unresolved purchases are not removed when escrow ends).
function ReceiptLedger.record(ledger: Ledger, purchaseId: string, now: number, cap: number): Ledger
	if not ReceiptLedger.has(ledger, purchaseId) then
		table.insert(ledger, { id = purchaseId, at = now })
	end
	local keep = math.max(1, math.floor(cap))
	while #ledger > keep do
		table.remove(ledger, 1)
	end
	return ledger
end

--- The whole receipt decision. Returns the decision and a short reason for the log line.
function ReceiptLedger.process(step: Step): (Decision, string)
	local profile = step.profile
	if not profile then
		return "NotProcessedYet", "profile not loaded"
	end
	if type(step.purchaseId) ~= "string" or step.purchaseId == "" then
		return "NotProcessedYet", "receipt has no PurchaseId"
	end

	local ledger = ReceiptLedger.sanitize(profile[ReceiptLedger.KEY])
	profile[ReceiptLedger.KEY] = ledger

	local reason
	if ReceiptLedger.has(ledger, step.purchaseId) then
		-- Granted before (this server, or a save we loaded). Do NOT grant again; confirm the save.
		reason = "already granted"
	else
		local grant = step.grant
		if not grant then
			return "NotProcessedYet", "no handler for this product"
		end
		local ok, result = pcall(grant, profile)
		if not ok then
			return "NotProcessedYet", `handler threw: {result}`
		end
		if result ~= true then
			return "NotProcessedYet", "handler refused"
		end
		-- Same frame as the grant: nothing can observe a granted-but-unrecorded profile.
		ReceiptLedger.record(ledger, step.purchaseId, step.now, step.cap)
		reason = "granted"
	end

	local saved, saveResult = pcall(step.save)
	if not saved or saveResult ~= true then
		return "NotProcessedYet", `{reason}, save did not land`
	end
	return "Granted", reason
end

return ReceiptLedger
