--!strict
-- Purchases - the ONE ProcessReceipt for the place, plus game-pass ownership. Copy to
-- src/server/Purchases.server.luau (a Script, not a Knit service: ProcessReceipt must be set once,
-- by one server Script, and set IMMEDIATELY - a place with no callback auto-acknowledges
-- receipts, and an acknowledged receipt can never be fetched again).
--
-- Needs: src/shared/Core/ReceiptLedger.luau (pure, spec'd), src/shared/Config/StoreConfig.luau,
-- and a DataService (datastores.md) with two methods:
--   DataService:GetProfile(player) -> table?   nil until the load AND the session-lock claim succeeded
--   DataService:SaveNow(player)    -> boolean  UpdateAsync + SessionLock.save; true only if the write landed
-- After any edit here, run Roblox's `rbx-process-receipt-misuse` skill over this file.
-- Facts: create.roblox.com MarketplaceService (ProcessReceipt, UserOwnsGamePassAsync,
-- PromptGamePassPurchaseFinished), checked 2026-12-02.

local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Knit = require(ReplicatedStorage.Packages.Knit)
local ReceiptLedger = require(ReplicatedStorage.Shared.Core.ReceiptLedger)
local StoreConfig = require(ReplicatedStorage.Shared.Config.StoreConfig)

type Profile = ReceiptLedger.Profile
type Product = StoreConfig.Product
type Grant = (player: Player, profile: Profile, product: Product) -> boolean
type Handler = { name: string, product: Product, grant: Grant }

-- One function per KIND of product. Each must not yield, and must check everything BEFORE it
-- changes anything: a handler that throws halfway leaves a half-grant in memory.
local GRANTS: { [string]: Grant } = {
	Currency = function(_player: Player, profile: Profile, product: Product): boolean
		local wallet = profile.Wallet
		local currency, amount = product.Currency, product.Amount
		if
			type(wallet) ~= "table"
			or type(currency) ~= "string"
			or type(amount) ~= "number"
			or amount <= 0
		then
			return false
		end
		wallet[currency] = (wallet[currency] or 0) + amount
		return true
	end,
}

-- Product id -> handler, built once from Config. A product sold without a handler would sit
-- unresolved forever, so every gap is logged at boot.
local function buildHandlers(): { [number]: Handler }
	local byId: { [number]: Handler } = {}
	for name, product in StoreConfig.Products do
		local grant = GRANTS[product.Grant]
		if product.Id <= 0 then
			warn(`[Purchases] product {name} has no id yet (placeholder)`)
		elseif byId[product.Id] then
			warn(
				`[Purchases] product id {product.Id} is used by {byId[product.Id].name} AND {name}`
			)
		elseif not grant then
			warn(`[Purchases] product {name}: no grant kind "{product.Grant}"`)
		else
			byId[product.Id] = { name = name, product = product, grant = grant }
		end
	end
	return byId
end

local HANDLERS = buildHandlers()

-- Waits for Knit, then for the player's profile, while the player is still here. ProcessReceipt
-- fires on JOIN for pending receipts, usually before the data has loaded, and has no timed retry:
-- returning NotProcessedYet now means "not until the next purchase or rejoin".
local function loadedProfile(player: Player): (any, Profile?)
	local started = Knit.OnStart():await()
	if not started then
		return nil, nil
	end
	local DataService = Knit.GetService("DataService")
	local deadline = os.clock() + StoreConfig.WaitForDataSeconds
	while player.Parent == Players and os.clock() < deadline do
		local profile = DataService:GetProfile(player)
		if profile then
			return DataService, profile
		end
		task.wait(0.5)
	end
	return DataService, nil
end

local function processReceipt(receipt: { [string]: any }): Enum.ProductPurchaseDecision
	local player = Players:GetPlayerByUserId(receipt.PlayerId)
	if not player then
		return Enum.ProductPurchaseDecision.NotProcessedYet -- redelivered when they next join
	end
	local DataService, profile = loadedProfile(player)
	local handler = HANDLERS[receipt.ProductId]
	local buyer: Player = player
	local decision, reason = ReceiptLedger.process({
		purchaseId = if type(receipt.PurchaseId) == "string" then receipt.PurchaseId else "",
		profile = profile,
		grant = if handler
			then function(p: Profile): boolean
				return handler.grant(buyer, p, handler.product)
			end
			else nil,
		save = function(): boolean
			return DataService ~= nil and DataService:SaveNow(buyer) == true
		end,
		now = os.time(),
		cap = StoreConfig.ReceiptHistory,
	})
	local line =
		`[Purchases] {player.UserId} product {receipt.ProductId} receipt {receipt.PurchaseId}: {decision} ({reason})`
	if decision == "Granted" then
		print(line)
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end
	warn(line)
	return Enum.ProductPurchaseDecision.NotProcessedYet
end

-- Set at the top level, synchronously, before anything yields.
MarketplaceService.ProcessReceipt = function(
	receipt: { [string]: any }
): Enum.ProductPurchaseDecision
	local ok, result = xpcall(processReceipt, debug.traceback, receipt)
	if ok then
		return result
	end
	warn(`[Purchases] receipt {receipt.PurchaseId} errored: {result}`)
	return Enum.ProductPurchaseDecision.NotProcessedYet
end

-- Game passes ---------------------------------------------------------------------------------
-- Ownership is mirrored onto a server-set attribute, Pass_<Name> = true/false. Attributes set by
-- the server replicate to the client (shop shows "Owned") and any server code can read them; a
-- client cannot change them for the server. Perks check `== true`, so an unknown (nil, lookup
-- failed) counts as not owned. Never save pass ownership to a DataStore: Roblox is the record,
-- and a refunded pass must stop working on the next join.

local passNameById: { [number]: string } = {}
for name, id in StoreConfig.Passes do
	if id > 0 then
		passNameById[id] = name
	end
end

local function attributeFor(name: string): string
	return `Pass_{name}`
end

local function refreshPasses(player: Player)
	for name, id in StoreConfig.Passes do
		if id <= 0 then
			continue
		end
		task.spawn(function()
			for attempt = 1, 3 do
				local ok, owns = pcall(function()
					return MarketplaceService:UserOwnsGamePassAsync(player.UserId, id)
				end)
				if player.Parent ~= Players then
					return
				end
				if ok then
					player:SetAttribute(attributeFor(name), owns == true)
					return
				end
				warn(
					`[Purchases] pass {name} lookup failed for {player.UserId} (try {attempt}): {owns}`
				)
				task.wait(2 ^ attempt)
			end
		end)
	end
end

-- Server-side only: the client copy of this event must never decide anything.
MarketplaceService.PromptGamePassPurchaseFinished:Connect(
	function(player: Player, passId: number, wasPurchased: boolean)
		local name = passNameById[passId]
		if not wasPurchased or not name then
			return
		end
		player:SetAttribute(attributeFor(name), true)
		print(`[Purchases] {player.UserId} bought pass {name}`)
	end
)

Players.PlayerAdded:Connect(refreshPasses)
for _, player in Players:GetPlayers() do
	refreshPasses(player)
end
