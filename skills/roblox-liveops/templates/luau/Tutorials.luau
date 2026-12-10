--!strict
-- Tutorials - the server half of contextual tutorials (roblox-liveops stage 2).
-- (roblox-liveops template. The rules are pure Core/ContextualTutorials; the
-- triggers, the gap and the texts are data in Config/Liveops.luau, generated
-- from design/liveops.json `tutorials`.)
--
-- The server decides, because the state that triggers a tutorial (eggs held,
-- tokens, a full party, a Whisked Home) is server state. It re-checks a player
-- whenever the game calls Tutorials.poke(player) (wire it to the save's push
-- hook) and on a slow tick, so a tutorial held back by the gap still fires once
-- the gap is over. Seen keys are written into the save (save.tutorialsSeen), so
-- a tutorial never repeats across sessions.
--
-- Wiring (the game's own Net owns the remote):
--   Tutorials.start({
--       remote = Net.server("Tutorial"),
--       context = Analytics.context,          -- onboarding step reached
--       save = function(player) return DataService:Get(player) end,
--       state = function(player, save) return { eggs = #save.eggs, ... } end,
--   })
--   DataService:OnPush(function(player) Tutorials.poke(player) end)
-- `state` returns every variable named in liveops.json tutorials.state, under
-- that exact key (liveops.py check greps for each one).
-- Remote payload: S->C ({ key: string, title: string, body: string })

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)
local CT = require(ReplicatedStorage.Shared.Core.ContextualTutorials)

local T = Liveops.Tutorials
local Tutorials = {}

type Opts = {
	remote: RemoteEvent?,
	context: (Player) -> { [string]: any },
	save: (Player) -> { [string]: any }?,
	state: (Player, { [string]: any }) -> { [string]: any },
}

local opts: Opts? = nil
local memories: { [Player]: CT.Memory } = {}
local warned: { [string]: boolean } = {}

local afterIndex = 0
for i, s in Liveops.Onboarding do
	if s.key == T.afterStep then
		afterIndex = i
	end
end

local function say(msg: string)
	if RunService:IsStudio() or workspace:GetAttribute("LiveopsDebug") == true then
		print(`[Liveops] {msg}`)
	end
end

local function onboardingDone(ctx: { [string]: any }): boolean
	if ctx.legacy then
		return true -- played before the funnels existed: well past onboarding
	end
	for i, s in Liveops.Onboarding do
		if s.key == ctx.step then
			return i >= afterIndex
		end
	end
	return false
end

--- Re-check `player` now (call it from the save's push hook).
function Tutorials.poke(player: Player)
	local o = opts
	if not o or not T.enabled or not o.remote then
		return
	end
	local save = o.save(player)
	if not save then
		return
	end
	local now = os.clock()
	local mem = memories[player]
	-- a dev reset swaps the save's tables: start over from the new seen-set
	if not mem or mem.seen ~= save.tutorialsSeen then
		save.tutorialsSeen = save.tutorialsSeen or {}
		mem = CT.memory(save.tutorialsSeen, now)
		memories[player] = mem
	end
	local okState, state = pcall(o.state, player, save)
	if not okState then
		if not warned["state()"] then
			warned["state()"] = true
			warn(`[Liveops] tutorials state() failed: {state}`)
		end
		return
	end
	-- a variable the game forgot to provide never fires its tutorial: say so once
	for _, v in T.stateVars do
		if state[v] == nil and not warned[v] then
			warned[v] = true
			warn(`[Liveops] tutorials state() has no '{v}': tutorials that use it never fire`)
		end
	end
	local tut, why = CT.pick(T, state, mem, now, onboardingDone(o.context(player)))
	if not tut then
		return
	end
	CT.mark(mem, tut.key, now)
	say(`{player.Name} tutorial {tut.key} ({why})`)
	o.remote:FireClient(player, { key = tut.key, title = tut.title, body = tut.body })
end

function Tutorials.start(o: Opts)
	if not T.enabled then
		return
	end
	opts = o
	Players.PlayerRemoving:Connect(function(player)
		memories[player] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(T.tickSeconds)
			for _, player in Players:GetPlayers() do
				task.spawn(Tutorials.poke, player)
			end
		end
	end)
end

return Tutorials
