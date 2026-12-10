--!strict
-- Analytics - the ONE place this game talks to AnalyticsService.
-- (roblox-liveops template. Steps, funnels and currencies are declared in
-- design/liveops.json and generated into Config/Liveops.luau; every call here
-- names a step by its KEY, and verify_funnels.py fails the build if a declared
-- key has no call site.)
--
-- Facts this is built around (Creator Docs, checked 2026-10-15):
--   * events send only from the SERVER of a PUBLISHED place - never from Studio
--     and never from a client. In Studio every event is mirrored to the Output
--     instead, so the order can still be checked there.
--   * Roblox counts the first instance of a step and treats a skipped step as
--     done; FunnelLedger counts skips so a forgotten call is visible.
--   * charts take ~24 h; the dashboard's View Events tool is near real time.
--   * limits: 10 funnels, 100 steps each, 100 custom event names, 3 custom
--     fields, 120 + 20 x CCU requests per minute. liveops.py validate enforces
--     the first four.
--
-- Every call is pcall-wrapped and returns nothing: analytics can never break
-- gameplay (roblox-code rule 4).

local AnalyticsService = game:GetService("AnalyticsService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)
local FunnelLedger = require(ReplicatedStorage.Shared.Core.FunnelLedger)
local StoreNames = require(ReplicatedStorage.Shared.Core.StoreNames)

local ONBOARDING = "_onboarding" -- the ledger's name for the onboarding funnel

local Analytics = {}

type Session = { joinedAt: number, ledger: FunnelLedger.State }
local sessions: { [Player]: Session } = {}

-- key -> index lookups, built once from the generated config
local onboardingIndex: { [string]: number } = {}
for i, s in Liveops.Onboarding do
	onboardingIndex[s.key] = i
end
local funnelIndex: { [string]: { [string]: number } } = {}
local funnelName: { [string]: { [number]: string } } = {}
for _, f in Liveops.Funnels do
	funnelIndex[f.name], funnelName[f.name] = {}, {}
	for i, s in f.steps do
		funnelIndex[f.name][s.key] = i
		funnelName[f.name][i] = s.name
	end
end
local currencies: { [string]: boolean } = {}
for _, c in Liveops.Currencies do
	currencies[c] = true
end
local customEvents: { [string]: boolean } = {}
for _, e in Liveops.CustomEvents do
	customEvents[e] = true
end

local where = StoreNames.where(RunService:IsStudio(), game.PlaceId, Liveops.Place.livePlaceId)
local sending = where == "live" or (where == "test" and Liveops.Place.analyticsOnTestPlace)

local function debugOn(): boolean
	return where == "studio" or workspace:GetAttribute("LiveopsDebug") == true
end

local function say(msg: string)
	if debugOn() then
		print(`[Liveops] {msg}`)
	end
end

local function loud(msg: string)
	-- a wrong key is a code bug: shout in Studio, stay quiet-ish live
	if where == "studio" then
		warn(`[Liveops] {msg}`)
	else
		say(msg)
	end
end

local function send(what: string, fn: () -> ())
	if not sending then
		return
	end
	local ok, err = pcall(fn)
	if not ok then
		say(`{what} failed: {err}`)
	end
end

--- Start tracking a player whose save just loaded. `save` is the table the
--- ledger is kept in (it writes `save.liveops`); `hasProgress` says whether
--- this save already played before the funnels existed (see FunnelLedger.adopt).
function Analytics.join(player: Player, save: { [string]: any }, hasProgress: boolean)
	local ledger = FunnelLedger.adopt(save.liveops, hasProgress)
	save.liveops = ledger
	sessions[player] = { joinedAt = os.time(), ledger = ledger }
	say(
		`{player.Name} joined ({if ledger.legacy then "legacy save, funnels off" else "funnels on"}, {where})`
	)
	if Liveops.Onboarding[1] then
		Analytics.onboarding(player, Liveops.Onboarding[1].key)
	end
end

function Analytics.leave(player: Player)
	sessions[player] = nil
end

--- Onboarding step `key` (Config.Liveops.Onboarding) happened for `player`.
function Analytics.onboarding(player: Player, key: string)
	local s = sessions[player]
	local step = onboardingIndex[key]
	if not step then
		loud(`unknown onboarding step '{key}'`)
		return
	end
	if not s then
		return
	end
	local log, skipped = FunnelLedger.advance(s.ledger, ONBOARDING, step)
	if not log then
		return
	end
	local name = Liveops.Onboarding[step].name
	local secs = os.time() - s.joinedAt
	if skipped > 0 then
		loud(`{player.Name} onboarding {step} {key} SKIPPED {skipped} step(s) before it`)
	end
	say(`{player.Name} onboarding {step}/{#Liveops.Onboarding} {key} at {secs}s`)
	send("onboarding", function()
		AnalyticsService:LogOnboardingFunnelStepEvent(player, step, name)
	end)
end

--- Progression funnel `funnel`, step `key`, happened for `player`.
function Analytics.step(player: Player, funnel: string, key: string)
	local s = sessions[player]
	local idx = funnelIndex[funnel]
	local step = idx and idx[key]
	if not step then
		loud(`unknown funnel step '{funnel}.{key}'`)
		return
	end
	if not s then
		return
	end
	local log, skipped = FunnelLedger.advance(s.ledger, funnel, step)
	if not log then
		return
	end
	if skipped > 0 then
		say(`{player.Name} {funnel} jumped to {step} ({skipped} earlier step(s) never happened)`)
	end
	say(
		`{player.Name} {funnel} {step} {key} at {FunnelLedger.minutes(s.joinedAt, os.time())} min into the session`
	)
	local sessionId = `{player.UserId}-{funnel}`
	send("funnel", function()
		AnalyticsService:LogFunnelStepEvent(
			player,
			funnel,
			sessionId,
			step,
			funnelName[funnel][step]
		)
	end)
end

--- Currency moved. flow: "source" (earned/bought) or "sink" (spent/lost).
--- txType: an Enum.AnalyticsEconomyTransactionType name ("Gameplay", "Shop",
--- "IAP", "ContextualPurchase", "TimedReward", "Onboarding") or your own.
function Analytics.economy(
	player: Player,
	flow: "source" | "sink",
	currency: string,
	amount: number,
	endingBalance: number,
	txType: string,
	sku: string?
)
	if not currencies[currency] then
		loud(`undeclared currency '{currency}'`)
		return
	end
	if amount <= 0 then
		return
	end
	say(
		`{player.Name} {flow} {amount} {currency} ({txType}{if sku then "/" .. sku else ""}) -> {endingBalance}`
	)
	local ft = if flow == "source"
		then Enum.AnalyticsEconomyFlowType.Source
		else Enum.AnalyticsEconomyFlowType.Sink
	send("economy", function()
		AnalyticsService:LogEconomyEvent(
			player,
			ft,
			currency,
			amount,
			endingBalance,
			txType,
			sku or ""
		)
	end)
end

--- A custom event declared in liveops.json custom_events.
function Analytics.custom(player: Player, name: string, value: number?)
	if not customEvents[name] then
		loud(`undeclared custom event '{name}'`)
		return
	end
	say(`{player.Name} custom {name} = {value or 1}`)
	send("custom", function()
		AnalyticsService:LogCustomEvent(player, name, value or 1)
	end)
end

--- Where the player is right now, for feedback notes and debugging:
--- { minute = minutes into this session, step = last onboarding step key }.
function Analytics.context(player: Player): { [string]: any }
	local s = sessions[player]
	if not s then
		return {}
	end
	local last = FunnelLedger.last(s.ledger, ONBOARDING)
	local ctx: { [string]: any } = {
		minute = FunnelLedger.minutes(s.joinedAt, os.time()),
		step = if last > 0 then Liveops.Onboarding[last].key else "none",
		legacy = s.ledger.legacy,
	}
	for _, f in Liveops.Funnels do
		local n = FunnelLedger.last(s.ledger, f.name)
		if n > 0 then
			ctx[f.name] = f.steps[n].key
		end
	end
	return ctx
end

return Analytics
