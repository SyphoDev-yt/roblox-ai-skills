--!strict
-- NpcBrain - pure decision core for NPCs and the bots that stand in for players. Copy to
-- src/shared/Core/NpcBrain.luau unchanged. No Instances, no services, no yielding, no Vector3:
-- the driver (NpcService) measures the world into a Perception of plain numbers, calls `step`,
-- and turns the returned Intent into PathfindingService and Humanoid calls. The spec
-- (NpcBrain.spec.luau beside this file) runs under `lune run test`, so every transition rule
-- below is proven before Studio is opened. Every number comes from Config/NpcConfig.
-- Adapted from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-ai, and
-- TabooHarmony/roblox-brain (MIT) + EL4CTEO/roblox-skills (MIT), roblox-npc-ai.

local NpcBrain = {}

export type StateName = "Idle" | "Wander" | "Chase" | "Attack" | "Search" | "Dead"

export type Config = {
	SightRange: number, -- the driver's perception radius; awareness fills faster inside it
	ReactionTime: number, -- seconds of sight at the edge of SightRange before acting (half at point blank)
	AwarenessDecay: number, -- awareness lost per second without sight
	ChaseEnterRange: number, -- start a chase only this close...
	ChaseExitRange: number, -- ...give it up only this far (> ChaseEnterRange: the hysteresis band)
	AttackEnterRange: number,
	AttackExitRange: number, -- > AttackEnterRange
	LoseSightTime: number, -- a chase survives this long without sight (corners, pillars)
	MinStateTime: number, -- no voluntary transition sooner than this after the last one
	SearchTime: number, -- linger at the last known position this long
	ArriveRadius: number,
	WanderRadius: number, -- wander goals are picked inside this disc around home
	IdleTime: number,
	WanderTimeout: number,
	MaxStuck: number, -- stuck reports in one state before that goal is abandoned
	RejectTime: number, -- an unreachable target is ignored this long
}

export type Perception = {
	health: number,
	x: number,
	z: number,
	homeX: number,
	homeZ: number,
	targetId: string?, -- nearest candidate the driver found this tick, seen or not
	targetX: number?,
	targetZ: number?,
	canSee: boolean, -- line of sight to that candidate this tick
	stuck: boolean, -- driver: wanted to move, made no progress over its stuck window
	pathFailed: boolean, -- driver: NoPath, or its repath budget is spent
}

export type Intent = {
	kind: "Stand" | "MoveTo" | "Attack",
	x: number?,
	z: number?,
	run: boolean,
	targetId: string?,
}

export type Brain = {
	state: StateName,
	timeInState: number,
	clock: number,
	awareness: number, -- 0..1; 1 = reacting
	targetId: string?,
	lastKnownX: number,
	lastKnownZ: number,
	unseenTime: number,
	goalX: number,
	goalZ: number,
	stuckCount: number,
	ignoreId: string?,
	ignoreUntil: number,
	transitions: number, -- lifetime count; the thrash check reads it
	seed: number,
}

export type BudgetConfig = {
	ThinkTiers: { { Within: number, Interval: number } }, -- ascending Within
	FarInterval: number, -- beyond the last tier but not asleep
	SleepBeyond: number, -- no player this close: the NPC sleeps
}

export type FillConfig = {
	MinPlayers: number, -- real players + bots the round wants
	MaxBots: number,
	FillMidRound: boolean,
	LeaveMidRound: boolean,
}

local MODULUS = 2147483647

local function isFinite(value: number): boolean
	return value == value and value ~= math.huge and value ~= -math.huge
end

-- Park-Miller: deterministic per seed, exact in doubles (16807 * 2^31 < 2^53).
local function random(brain: Brain): number
	brain.seed = (brain.seed * 16807) % MODULUS
	return (brain.seed - 1) / (MODULUS - 1)
end

local function enter(brain: Brain, state: StateName)
	brain.state = state
	brain.timeInState = 0
	brain.stuckCount = 0
	brain.unseenTime = 0
	brain.transitions += 1
end

local function pickWanderGoal(brain: Brain, p: Perception, cfg: Config)
	local angle = random(brain) * 2 * math.pi
	local radius = cfg.WanderRadius * math.sqrt(random(brain))
	brain.goalX = p.homeX + math.cos(angle) * radius
	brain.goalZ = p.homeZ + math.sin(angle) * radius
end

local function distance(ax: number, az: number, bx: number, bz: number): number
	local dx, dz = bx - ax, bz - az
	return math.sqrt(dx * dx + dz * dz)
end

local function stand(): Intent
	return { kind = "Stand", run = false }
end

local function moveTo(x: number, z: number, run: boolean): Intent
	return { kind = "MoveTo", x = x, z = z, run = run }
end

function NpcBrain.new(seed: number): Brain
	local s = math.floor(math.abs(seed)) % (MODULUS - 1) + 1
	return {
		state = "Idle",
		timeInState = 0,
		clock = 0,
		awareness = 0,
		targetId = nil,
		lastKnownX = 0,
		lastKnownZ = 0,
		unseenTime = 0,
		goalX = 0,
		goalZ = 0,
		stuckCount = 0,
		ignoreId = nil,
		ignoreUntil = 0,
		transitions = 0,
		seed = s,
	}
end

--- One think. `dt` is the time since this brain last thought (the driver's budgeted interval,
--- not a frame). Death overrides everything; every other transition waits for MinStateTime.
--- A Dead brain stays dead: the driver makes a new brain when the NPC respawns.
function NpcBrain.step(brain: Brain, p: Perception, dt: number, cfg: Config): Intent
	if not isFinite(dt) or dt < 0 then
		dt = 0
	end
	brain.timeInState += dt
	brain.clock += dt

	if brain.state == "Dead" then
		return stand()
	end
	if p.health <= 0 then
		enter(brain, "Dead")
		return stand()
	end

	-- Perception memory. Decisions below read these facts, never the live world.
	local dist: number? = nil
	local tx, tz = 0, 0
	local ignored = p.targetId ~= nil
		and p.targetId == brain.ignoreId
		and brain.clock < brain.ignoreUntil
	if p.targetId and p.targetX and p.targetZ and not ignored then
		tx, tz = p.targetX, p.targetZ
		dist = distance(p.x, p.z, tx, tz)
	end
	local seen = p.canSee and dist ~= nil
	if seen and dist then
		brain.targetId = p.targetId
		brain.lastKnownX, brain.lastKnownZ = tx, tz
		brain.unseenTime = 0
		local closeness = 1 - math.clamp(dist / cfg.SightRange, 0, 1)
		brain.awareness = math.min(1, brain.awareness + dt * (1 + closeness) / cfg.ReactionTime)
	else
		brain.unseenTime += dt
		brain.awareness = math.max(0, brain.awareness - dt * cfg.AwarenessDecay)
	end
	if p.stuck then
		brain.stuckCount += 1
	end

	local canAct = brain.timeInState >= cfg.MinStateTime
	local wantsChase = seen and brain.awareness >= 1 and (dist :: number) <= cfg.ChaseEnterRange
	local state = brain.state

	if state == "Idle" then
		if canAct and wantsChase then
			enter(brain, "Chase")
		elseif canAct and brain.timeInState >= cfg.IdleTime then
			enter(brain, "Wander")
			pickWanderGoal(brain, p, cfg)
		end
	elseif state == "Wander" then
		if canAct and wantsChase then
			enter(brain, "Chase")
		elseif canAct then
			local arrived = distance(p.x, p.z, brain.goalX, brain.goalZ) <= cfg.ArriveRadius
			if
				arrived
				or p.pathFailed
				or brain.timeInState >= cfg.WanderTimeout
				or brain.stuckCount >= cfg.MaxStuck
			then
				enter(brain, "Idle")
			elseif p.stuck then
				pickWanderGoal(brain, p, cfg) -- try somewhere else before giving up
			end
		end
	elseif state == "Chase" then
		if canAct then
			if p.pathFailed or brain.stuckCount >= cfg.MaxStuck then
				-- Unreachable (on a roof, behind glass): reject it for a while, or the NPC flips
				-- Chase -> Wander -> Chase against the same target forever.
				brain.ignoreId = brain.targetId
				brain.ignoreUntil = brain.clock + cfg.RejectTime
				brain.awareness = 0
				enter(brain, "Wander")
				pickWanderGoal(brain, p, cfg)
			elseif seen and (dist :: number) <= cfg.AttackEnterRange then
				enter(brain, "Attack")
			elseif
				(seen and (dist :: number) > cfg.ChaseExitRange)
				or brain.unseenTime >= cfg.LoseSightTime
			then
				-- Outran the band, or out of sight past the grace: go look where it was.
				enter(brain, "Search")
			end
		end
	elseif state == "Attack" then
		if canAct and (not seen or (dist :: number) > cfg.AttackExitRange) then
			enter(brain, "Chase")
		end
	elseif state == "Search" then
		if canAct and wantsChase then
			enter(brain, "Chase")
		elseif
			canAct
			and (
				brain.timeInState >= cfg.SearchTime
				or p.pathFailed
				or brain.stuckCount >= cfg.MaxStuck
			)
		then
			enter(brain, "Idle")
		end
	end

	-- Intent for the state we ended in.
	state = brain.state
	if state == "Wander" then
		return moveTo(brain.goalX, brain.goalZ, false)
	elseif state == "Chase" then
		-- Seen: the live position. Unseen: the last known one, never the live one.
		return moveTo(brain.lastKnownX, brain.lastKnownZ, true)
	elseif state == "Attack" then
		return {
			kind = "Attack",
			x = brain.lastKnownX,
			z = brain.lastKnownZ,
			run = true,
			targetId = brain.targetId,
		}
	elseif state == "Search" then
		if distance(p.x, p.z, brain.lastKnownX, brain.lastKnownZ) > cfg.ArriveRadius then
			return moveTo(brain.lastKnownX, brain.lastKnownZ, false)
		end
		return stand()
	end
	return stand()
end

--- Seconds until this NPC should think again, from the distance to the NEAREST player.
--- nil = asleep (no player within SleepBeyond, or no players at all): stop it and check rarely.
function NpcBrain.thinkInterval(nearestPlayerDistance: number, cfg: BudgetConfig): number?
	if
		nearestPlayerDistance ~= nearestPlayerDistance
		or nearestPlayerDistance >= cfg.SleepBeyond
	then
		return nil
	end
	for _, tier in cfg.ThinkTiers do
		if nearestPlayerDistance <= tier.Within then
			return tier.Interval
		end
	end
	return cfg.FarInterval
end

--- How many bots to add (+) or remove (-) now. Bots fill a round up to MinPlayers, never play
--- with nobody watching, and by default only leave between rounds so a match is not emptied
--- under the players in it.
function NpcBrain.botFill(
	realPlayers: number,
	bots: number,
	roundActive: boolean,
	cfg: FillConfig
): number
	local target = 0
	if realPlayers > 0 then
		target = math.clamp(cfg.MinPlayers - realPlayers, 0, cfg.MaxBots)
	end
	if bots < target then
		if roundActive and not cfg.FillMidRound then
			return 0
		end
		return target - bots
	elseif bots > target then
		if roundActive and not cfg.LeaveMidRound and realPlayers > 0 then
			return 0
		end
		return target - bots
	end
	return 0
end

return NpcBrain
