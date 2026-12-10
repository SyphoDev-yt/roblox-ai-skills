--!strict
-- Feedback - the server half of the in-game feedback mailbox.
-- (roblox-liveops template. The mailbox MODEL is scenery: it is installed into
-- the place in edit mode by install_mailbox.luau and saved, never built here.
-- This module only finds it, owns its prompt, and stores what players write.)
--
-- Roblox already collects rating comments and summarises them (Creator
-- Dashboard > Audience > Feedback, and the AI "See full report" once there are
-- 20+ comments). Read those first. A note left here adds the one thing a star
-- rating cannot carry: WHERE in the session it was written - the onboarding
-- step and the minute - so a "stuck" note lines up with a funnel drop.
--
-- Each note: cleaned (FeedbackRules), rate-limited per player, run through
-- TextService's filter, then written to its own key in the feedback store
-- (StoreNames: Studio and test places write their own copy). No user id is
-- stored. Read them with roblox-liveops/scripts/feedback_report.py.
--
-- Wiring (the game's own Net owns the remote):
--   Feedback.start({ remote = Net.server("Feedback"), context = Analytics.context })
-- Remote payloads: C->S (text: string)   S->C ({ ok: boolean, msg: string })

local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TextService = game:GetService("TextService")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)
local FeedbackRules = require(ReplicatedStorage.Shared.Core.FeedbackRules)
local StoreNames = require(ReplicatedStorage.Shared.Core.StoreNames)

local F = Liveops.Feedback
local Feedback = {}

local lastSent: { [Player]: number } = {}
local nonce = 0

local function say(msg: string)
	if RunService:IsStudio() or workspace:GetAttribute("LiveopsDebug") == true then
		print(`[Liveops] {msg}`)
	end
end

local function filtered(player: Player, text: string): string?
	local ok, result = pcall(function()
		local r =
			TextService:FilterStringAsync(text, player.UserId, Enum.TextFilterContext.PublicChat)
		return r:GetNonChatStringForBroadcastAsync()
	end)
	return if ok then result else nil
end

local function store(key: string, entry: { [string]: any }): boolean
	local where = StoreNames.where(RunService:IsStudio(), game.PlaceId, Liveops.Place.livePlaceId)
	local name = StoreNames.name(Liveops.Stores[F.store], where, Liveops.Place)
	for attempt = 1, 3 do
		local ok, err = pcall(function()
			DataStoreService:GetDataStore(name):SetAsync(key, entry)
		end)
		if ok then
			say(`note stored in {name} as {key}`)
			return true
		end
		say(`note write {attempt}/3 to {name} failed: {err}`)
		task.wait(attempt)
	end
	return false
end

function Feedback.start(opts: { remote: RemoteEvent, context: ((Player) -> { [string]: any })? })
	if not F.enabled then
		return
	end
	local mailbox = workspace:FindFirstChild(F.mailboxName, true)
	local prompt = mailbox and mailbox:FindFirstChildWhichIsA("ProximityPrompt", true)
	if not prompt then
		-- scenery is installed in edit mode; a missing mailbox is a build defect
		warn(
			`[Liveops] no {F.mailboxName} with a ProximityPrompt in Workspace: run install_mailbox.luau and save the place`
		)
	end

	opts.remote.OnServerEvent:Connect(function(player: Player, raw: unknown)
		local now = os.time()
		if not FeedbackRules.allow(lastSent[player], now, F.cooldownSeconds) then
			opts.remote:FireClient(
				player,
				{ ok = false, msg = "Thanks! You can send another note in a few minutes." }
			)
			return
		end
		local text, why = FeedbackRules.clean(raw, F.minChars, F.maxChars)
		if not text then
			-- (a plain branch, not an if-expression inside the table: stylua
			-- formats that differently on its second pass, so --check never settles)
			local msg = "That note can't be sent."
			if why == "too short" then
				msg = "Write a little more first."
			end
			opts.remote:FireClient(player, { ok = false, msg = msg })
			return
		end
		lastSent[player] = now
		local clean = filtered(player, text)
		if not clean then
			lastSent[player] = nil
			opts.remote:FireClient(
				player,
				{ ok = false, msg = "Couldn't send that right now. Try again soon." }
			)
			return
		end
		nonce += 1
		local ctx = if opts.context then opts.context(player) else {}
		local entry = FeedbackRules.entry(clean, os.time(), game.PlaceVersion, ctx)
		local ok = store(FeedbackRules.key(workspace:GetServerTimeNow(), nonce), entry)
		opts.remote:FireClient(player, {
			ok = ok,
			msg = if ok then F.thanksText else "Couldn't send that right now. Try again soon.",
		})
		if not ok then
			lastSent[player] = nil
		end
	end)

	Players.PlayerRemoving:Connect(function(player)
		lastSent[player] = nil
	end)
end

return Feedback
