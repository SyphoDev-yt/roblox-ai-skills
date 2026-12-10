--!strict
-- NpcBrain.spec - copy to tests/NpcBrain.spec.luau. It pins the behaviour a playtest argues
-- about: the reaction delay, the hysteresis band, that a pacing target does not make the NPC
-- flicker, that an unreachable target is dropped and not re-chased at once, the sleep tiers, and
-- that bots fill a round and leave only between rounds. Swap CFG for
-- require("../src/shared/Config/NpcConfig").Brain so a retune that breaks these fails here.
-- Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-ai.

local NpcBrain = require("../src/shared/Core/NpcBrain")

local CFG: NpcBrain.Config = {
	SightRange = 60,
	ReactionTime = 0.4,
	AwarenessDecay = 0.5,
	ChaseEnterRange = 10,
	ChaseExitRange = 14,
	AttackEnterRange = 4,
	AttackExitRange = 5,
	LoseSightTime = 1,
	MinStateTime = 0.4,
	SearchTime = 4,
	ArriveRadius = 2,
	WanderRadius = 30,
	IdleTime = 2,
	WanderTimeout = 12,
	MaxStuck = 3,
	RejectTime = 5,
}

local BUDGET: NpcBrain.BudgetConfig = {
	ThinkTiers = { { Within = 90, Interval = 0.1 }, { Within = 220, Interval = 0.5 } },
	FarInterval = 1,
	SleepBeyond = 400,
}

local FILL: NpcBrain.FillConfig = { MinPlayers = 6, MaxBots = 5, FillMidRound = false, LeaveMidRound = false }

local DT = 0.1

local function seeAt(dist: number, canSee: boolean?): NpcBrain.Perception
	return {
		health = 100,
		x = 0,
		z = 0,
		homeX = 0,
		homeZ = 0,
		targetId = "p1",
		targetX = dist,
		targetZ = 0,
		canSee = if canSee == nil then true else canSee,
		stuck = false,
		pathFailed = false,
	}
end

local function run(brain: NpcBrain.Brain, p: NpcBrain.Perception, seconds: number): NpcBrain.Intent
	local intent: NpcBrain.Intent = { kind = "Stand", run = false }
	for _ = 1, math.round(seconds / DT) do
		intent = NpcBrain.step(brain, p, DT, CFG)
	end
	return intent
end

local function chasing(): NpcBrain.Brain
	local brain = NpcBrain.new(7)
	run(brain, seeAt(8), 1)
	assert(brain.state == "Chase", `setup: expected Chase, got {brain.state}`)
	return brain
end

return {
	["death overrides every state, even inside MinStateTime"] = function()
		local brain = chasing()
		local p = seeAt(8)
		p.health = 0
		NpcBrain.step(brain, p, 0.01, CFG)
		assert(brain.state == "Dead")
		p.health = 100
		run(brain, p, 2)
		assert(brain.state == "Dead", "a dead brain stays dead; the driver makes a new one on respawn")
	end,

	["it does not react on the first frame it sees you"] = function()
		-- At the edge of sight the meter takes ReactionTime; a player-shaped bot is never instant.
		local brain = NpcBrain.new(1)
		run(brain, seeAt(9), 0.2)
		assert(brain.state == "Idle", `reacted after 0.2s: {brain.state}`)
		run(brain, seeAt(9), 0.6)
		assert(brain.state == "Chase", `never reacted: {brain.state}`)
	end,

	["a target pacing inside the hysteresis band keeps the chase"] = function()
		local brain = chasing()
		local before = brain.transitions
		for i = 1, 100 do
			NpcBrain.step(brain, seeAt(if i % 2 == 0 then 9.5 else 13.5), DT, CFG)
		end
		assert(brain.state == "Chase" and brain.transitions == before, `flickered: {brain.transitions - before}`)
	end,

	["a target pacing across the give-up line causes one exit, not a flicker"] = function()
		local brain = chasing()
		local left = false
		for i = 1, 100 do
			NpcBrain.step(brain, seeAt(if i % 2 == 0 then 13.9 else 14.1), DT, CFG)
			-- Re-entry needs ChaseEnterRange (10), so 13.9 cannot pull it back in.
			assert(not (left and brain.state == "Chase"), "re-entered Chase: the band is not holding")
			left = left or brain.state ~= "Chase"
		end
		assert(left, "never gave up a target beyond ChaseExitRange")
	end,

	["a short occlusion keeps the chase and heads for the last known position"] = function()
		local brain = chasing()
		local intent = run(brain, seeAt(8, false), 0.5)
		assert(brain.state == "Chase")
		assert(intent.kind == "MoveTo" and intent.x == 8, "moves to where it last saw the target")
		run(brain, seeAt(30, false), 1)
		assert(brain.state == "Search", `expected Search after LoseSightTime, got {brain.state}`)
	end,

	["search gives up after SearchTime, then wanders after IdleTime"] = function()
		local brain = chasing()
		local lost = seeAt(8, false)
		lost.targetId = nil
		run(brain, lost, 1.2)
		assert(brain.state == "Search")
		run(brain, lost, CFG.SearchTime)
		assert(brain.state == "Idle", `expected Idle, got {brain.state}`)
		local intent = run(brain, lost, CFG.IdleTime + 0.1)
		assert(brain.state == "Wander" and intent.kind == "MoveTo")
	end,

	["an unreachable target is dropped and ignored for RejectTime"] = function()
		local brain = chasing()
		local p = seeAt(8)
		p.pathFailed = true
		NpcBrain.step(brain, p, DT, CFG)
		assert(brain.state == "Wander", `expected Wander, got {brain.state}`)
		p.pathFailed = false
		run(brain, p, CFG.RejectTime - 0.5)
		assert(brain.state ~= "Chase", "re-chased a target it could not reach")
		run(brain, p, 2)
		assert(brain.state == "Chase", "never tried the target again")
	end,

	["wander goals stay inside the radius and repeat for the same seed"] = function()
		local a, b = NpcBrain.new(42), NpcBrain.new(42)
		local idle = seeAt(0, false)
		idle.targetId = nil
		idle.homeX, idle.homeZ = 100, -50
		for _ = 1, 20 do
			local ia = run(a, idle, CFG.IdleTime + 0.2)
			local ib = run(b, idle, CFG.IdleTime + 0.2)
			if ia.kind == "MoveTo" then
				local dx, dz = (ia.x :: number) - 100, (ia.z :: number) + 50
				assert(math.sqrt(dx * dx + dz * dz) <= CFG.WanderRadius + 1e-9, "goal outside radius")
				assert(ia.x == ib.x and ia.z == ib.z, "same seed, different goal")
			end
			run(a, idle, CFG.WanderTimeout)
			run(b, idle, CFG.WanderTimeout)
		end
	end,

	["stuck reports end a wander after MaxStuck"] = function()
		local brain = NpcBrain.new(3)
		local p = seeAt(0, false)
		p.targetId = nil
		run(brain, p, CFG.IdleTime + 0.2)
		assert(brain.state == "Wander")
		p.stuck = true
		run(brain, p, 1)
		assert(brain.state == "Idle", `expected Idle, got {brain.state}`)
	end,

	["no two voluntary transitions closer than MinStateTime under random input"] = function()
		local brain = NpcBrain.new(9)
		local seed, clock, lastAt, lastCount = 12345, 0, -1, brain.transitions
		local function roll(): number
			seed = (seed * 16807) % 2147483647
			return seed / 2147483647
		end
		for _ = 1, 3000 do
			local p = seeAt(roll() * 30, roll() > 0.3)
			p.stuck = roll() > 0.9
			p.pathFailed = roll() > 0.97
			NpcBrain.step(brain, p, DT, CFG)
			clock += DT
			if brain.transitions ~= lastCount then
				assert(brain.transitions - lastCount == 1, "two transitions in one think")
				if lastAt >= 0 then
					assert(clock - lastAt >= CFG.MinStateTime - 1e-9, `transitions {clock - lastAt}s apart`)
				end
				lastAt, lastCount = clock, brain.transitions
			end
		end
	end,

	["think rate falls with distance and sleeps when nobody is near"] = function()
		assert(NpcBrain.thinkInterval(30, BUDGET) == 0.1)
		assert(NpcBrain.thinkInterval(90, BUDGET) == 0.1, "tier edge is inclusive")
		assert(NpcBrain.thinkInterval(200, BUDGET) == 0.5)
		assert(NpcBrain.thinkInterval(300, BUDGET) == 1)
		assert(NpcBrain.thinkInterval(400, BUDGET) == nil)
		assert(NpcBrain.thinkInterval(math.huge, BUDGET) == nil, "no players: asleep")
		assert(NpcBrain.thinkInterval(0 / 0, BUDGET) == nil, "NaN: asleep")
	end,

	["bots fill a round, never play alone, and leave only between rounds"] = function()
		assert(NpcBrain.botFill(1, 0, false, FILL) == 5, "1 real player: fill to 6")
		assert(NpcBrain.botFill(0, 3, false, FILL) == -3, "nobody watching: all bots go")
		assert(NpcBrain.botFill(0, 3, true, FILL) == -3, "even mid-round")
		assert(NpcBrain.botFill(4, 5, true, FILL) == 0, "a real player joined mid-round: bots stay")
		assert(NpcBrain.botFill(4, 5, false, FILL) == -3, "between rounds: they make room")
		assert(NpcBrain.botFill(3, 0, true, FILL) == 0, "no mid-round fill unless allowed")
		assert(NpcBrain.botFill(8, 0, false, FILL) == 0, "full server: no bots")
		local noCap = { MinPlayers = 20, MaxBots = 5, FillMidRound = true, LeaveMidRound = false }
		assert(NpcBrain.botFill(1, 0, true, noCap) == 5, "MaxBots caps the fill")
	end,
}
