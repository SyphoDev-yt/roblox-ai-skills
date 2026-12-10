--!strict
-- NpcConfig - every NPC and bot tunable. Copy to src/shared/Config/NpcConfig.luau, then tune.
-- Brain/Budget/Fill feed the pure NpcBrain (and its spec); Driver feeds NpcService only.
-- The numbers are STARTING POINTS from the sources in references/npc-ai.md, not measurements
-- of this game: profile (MicroProfiler, Script Profiler) at max NPCs before trusting them.

local NpcBrain = require(script.Parent.Parent.Core.NpcBrain)

local Brain: NpcBrain.Config = {
	SightRange = 60,
	ReactionTime = 0.4, -- players read 0.2-0.5 s as fair; 0 reads as an aimbot
	AwarenessDecay = 0.5,
	ChaseEnterRange = 40,
	ChaseExitRange = 55, -- the band between 40 and 55 is what stops the flicker
	AttackEnterRange = 5,
	AttackExitRange = 7,
	LoseSightTime = 1,
	MinStateTime = 0.4,
	SearchTime = 4,
	ArriveRadius = 3,
	WanderRadius = 40,
	IdleTime = 2,
	WanderTimeout = 15,
	MaxStuck = 3,
	RejectTime = 6,
}

local Budget: NpcBrain.BudgetConfig = {
	-- Distance to the NEAREST player -> seconds between thinks. Movement between thinks is
	-- event-driven (MoveToFinished), so a slow think does not make an NPC stop at waypoints.
	ThinkTiers = { { Within = 90, Interval = 0.1 }, { Within = 220, Interval = 0.5 } },
	FarInterval = 1,
	SleepBeyond = 400,
}

local Fill: NpcBrain.FillConfig = {
	MinPlayers = 6, -- the round needs this many bodies; bots make up the difference
	MaxBots = 5,
	FillMidRound = false, -- a bot appearing mid-round reads as fake; fill in the lobby
	LeaveMidRound = false, -- a bot vanishing mid-match empties the round under the players
}

local Driver = {
	TemplateFolder = "NpcTemplates", -- ServerStorage.NpcTemplates holds the rigs to clone
	BotTemplate = "Bot",
	BotSpawnTag = "BotSpawn", -- parts tagged this are bot spawn points
	BotNames = { "Ash", "Juno", "Pip", "Rook", "Tess", "Wren", "Milo", "Sage" },
	Tag = "Npc", -- every live NPC model carries this CollectionService tag
	MaxNpcs = 30, -- humanoid NPCs per server; past this, use a crowd rig (see npc-ai.md)

	SchedulerHz = 10, -- how often the scheduler looks for NPCs that are due a think
	MaxThinksPerStep = 15, -- time slice: at most this many thinks per scheduler step
	SleepCheck = 2, -- seconds between checks on a sleeping NPC
	MaxThinkDt = 2, -- clamp the dt handed to the brain after a long sleep

	WalkSpeed = 10, -- wander / search
	RunSpeed = 16, -- chase: match YOUR players' real speed for bots (16 is the Roblox default)
	ViewHalfAngle = 60, -- degrees; ignored once engaged (Chase/Attack track all round)
	EyeHeight = 1.5, -- studs above the root part

	RepathInterval = 0.5, -- at most one path request per NPC per this many seconds
	RepathDistance = 4, -- repath when the goal has moved this far
	MaxRepaths = 3, -- failed path requests in a row before the brain hears pathFailed
	WaypointReach = 4, -- a MoveToFinished further than this from the waypoint is stale
	LegTimeout = 6, -- re-issue MoveTo before the engine's 8 s timeout ends the walk
	StuckWindow = 2, -- seconds between progress samples
	StuckDistance = 1.5, -- moved less than this in a window while walking = stuck

	AttackCooldown = 1,
	AttackDamage = 10,
	CorpseTime = 3,
	LogTransitions = false, -- true while debugging: tagged "[Npc] npc3 Chase->Search" lines

	-- PathfindingService:CreatePath parameters. Defaults: radius 2, height 5, jump true,
	-- climb false, spacing 4. Costs keys are Enum.Material names or PathfindingModifier labels.
	Agent = {
		AgentRadius = 2,
		AgentHeight = 5,
		AgentCanJump = true,
		AgentCanClimb = false,
		WaypointSpacing = 4,
		Costs = { Water = 20 },
	},
}

return {
	Brain = Brain,
	Budget = Budget,
	Fill = Fill,
	Driver = Driver,
}
