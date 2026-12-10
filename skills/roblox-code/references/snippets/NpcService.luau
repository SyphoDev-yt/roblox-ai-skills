--!strict
-- NpcService - the thin Roblox side of NpcBrain. Copy to src/server/Services/NpcService.luau.
-- It measures the world into a Perception, asks the pure brain for an Intent, and turns that
-- into PathfindingService + Humanoid calls. It owns NO decisions: if you are adding an `if`
-- about WHEN to chase or flee, it belongs in NpcBrain and its spec.
--
-- What it does, and why (references/npc-ai.md has the detail):
--   * server owns every NPC assembly (SetNetworkOwner(nil)) - a client owner could teleport it;
--   * think rate by distance to the nearest player, sleep when nobody is near, a time slice cap;
--   * movement is event-driven (MoveToFinished), so a slow think never stalls a walk;
--   * MoveTo is re-issued before the engine's 8 s timeout; Path.Blocked only flags a repath
--     (never recomputes inside the handler) and only for blocks AHEAD of the NPC;
--   * no-progress stuck detection; failed paths are reported to the brain, which gives up;
--   * one Trove per NPC, one guarded think per NPC: one bad NPC costs one think, not the loop;
--   * bots fill a round up to Fill.MinPlayers and leave between rounds (SetRoundActive).
-- Adapted from TabooHarmony/roblox-brain (MIT) + EL4CTEO/roblox-skills (MIT), roblox-npc-ai,
-- and the PathfindingService guide on create.roblox.com.

local CollectionService = game:GetService("CollectionService")
local PathfindingService = game:GetService("PathfindingService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Trove = require(ReplicatedStorage.Packages.Trove)
local NpcBrain = require(ReplicatedStorage.Shared.Core.NpcBrain)
local NpcConfig = require(ReplicatedStorage.Shared.Config.NpcConfig)

local BRAIN = NpcConfig.Brain
local BUDGET = NpcConfig.Budget
local FILL = NpcConfig.Fill
local DRIVER = NpcConfig.Driver

type Target = { id: string, model: Model, root: BasePart, humanoid: Humanoid }

type Npc = {
	id: string,
	model: Model,
	humanoid: Humanoid,
	root: BasePart,
	brain: NpcBrain.Brain,
	isBot: boolean,
	homeX: number,
	homeZ: number,
	trove: typeof(Trove.new()),
	path: Path,
	rayParams: RaycastParams,
	waypoints: { PathWaypoint },
	wpIndex: number,
	goal: Vector3?,
	computing: boolean,
	pathGen: number,
	lastPathAt: number,
	repaths: number,
	needRepath: boolean,
	pathFailed: boolean,
	stuck: boolean,
	lastThinkAt: number,
	nextThinkAt: number,
	progressPos: Vector3,
	progressAt: number,
	legStartedAt: number,
	lastAttackAt: number,
	dead: boolean,
}

local NpcService = Knit.CreateService({
	Name = "NpcService",
	_npcs = {} :: { [string]: Npc },
	_botCount = 0,
	_nextId = 0,
	_roundActive = false,
	_accumulator = 0,
	-- Set by game code: what an attack DOES. Default: server-side TakeDamage.
	OnAttack = nil :: ((npc: Model, target: Model) -> ())?,
})

local function flatDistance(a: Vector3, b: Vector3): number
	local dx, dz = a.X - b.X, a.Z - b.Z
	return math.sqrt(dx * dx + dz * dz)
end

-- The brain thinks in x/z. Find the ground under a goal so ComputeAsync is not asked to walk
-- to a point in the air or underground.
local function groundAt(x: number, z: number, fallbackY: number, params: RaycastParams): Vector3
	local hit =
		workspace:Raycast(Vector3.new(x, fallbackY + 50, z), Vector3.new(0, -200, 0), params)
	return Vector3.new(x, if hit then hit.Position.Y else fallbackY, z)
end

local function serverOwn(root: BasePart)
	-- Errors on anchored parts; ask first. Re-run after anything unanchors the rig.
	local ok, reason = root:CanSetNetworkOwnership()
	if ok then
		root:SetNetworkOwner(nil)
	else
		warn(`[NpcService] cannot server-own {root:GetFullName()}: {reason}`)
	end
end

function NpcService:KnitInit()
	self._npcs = {}
end

function NpcService:KnitStart()
	RunService.Heartbeat:Connect(function(dt: number)
		self._accumulator += dt
		local step = 1 / DRIVER.SchedulerHz
		if self._accumulator < step then
			return
		end
		self._accumulator = 0
		self:_schedule()
	end)
	Players.PlayerAdded:Connect(function()
		task.defer(function()
			self:_reconcileBots()
		end)
	end)
	Players.PlayerRemoving:Connect(function()
		task.defer(function()
			self:_reconcileBots()
		end)
	end)
end

--- Spawn an NPC from ServerStorage[TemplateFolder][templateName] at `at`. Returns the model.
function NpcService:Spawn(templateName: string, at: CFrame, isBot: boolean?): Model?
	local count = 0
	for _ in self._npcs do
		count += 1
	end
	if count >= DRIVER.MaxNpcs then
		warn(`[NpcService] MaxNpcs ({DRIVER.MaxNpcs}) reached; not spawning {templateName}`)
		return nil
	end
	local folder = ServerStorage:FindFirstChild(DRIVER.TemplateFolder)
	local template = folder and folder:FindFirstChild(templateName)
	if not (template and template:IsA("Model")) then
		warn(`[NpcService] no template ServerStorage.{DRIVER.TemplateFolder}.{templateName}`)
		return nil
	end
	local model = template:Clone()
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	local root = model.PrimaryPart or model:FindFirstChild("HumanoidRootPart")
	if not (humanoid and root and root:IsA("BasePart")) then
		warn(`[NpcService] template {templateName} needs a Humanoid and a PrimaryPart`)
		model:Destroy()
		return nil
	end

	self._nextId += 1
	local id = `npc{self._nextId}`
	model.Name = id
	model:PivotTo(at)
	model.Parent = workspace -- must be in Workspace before ownership can be set
	serverOwn(root)
	CollectionService:AddTag(model, DRIVER.Tag)

	local rayParams = RaycastParams.new()
	rayParams.FilterType = Enum.RaycastFilterType.Exclude
	rayParams.FilterDescendantsInstances = { model }

	local now = os.clock()
	local trove = Trove.new()
	local npc: Npc = {
		id = id,
		model = model,
		humanoid = humanoid,
		root = root,
		brain = NpcBrain.new(self._nextId * 7919 + math.floor(now * 1000)),
		isBot = isBot == true,
		homeX = at.Position.X,
		homeZ = at.Position.Z,
		trove = trove,
		path = PathfindingService:CreatePath(DRIVER.Agent),
		rayParams = rayParams,
		waypoints = {},
		wpIndex = 1,
		goal = nil,
		computing = false,
		pathGen = 0,
		lastPathAt = 0,
		repaths = 0,
		needRepath = false,
		pathFailed = false,
		stuck = false,
		lastThinkAt = now,
		nextThinkAt = now + math.random() * 0.5, -- staggered phase: NPCs do not raycast in sync
		progressPos = root.Position,
		progressAt = now,
		legStartedAt = now,
		lastAttackAt = 0,
		dead = false,
	}
	self._npcs[id] = npc
	if npc.isBot then
		self._botCount += 1
	end

	trove:Add(model)
	trove:Add(function()
		self:_forget(npc)
	end)
	trove:Connect(npc.path.Blocked, function(blockedIndex: number)
		-- Fires for blocks BEHIND the NPC too. Flag only; the next think repaths, bounded.
		if blockedIndex >= npc.wpIndex then
			npc.needRepath = true
		end
	end)
	trove:Connect(humanoid.MoveToFinished, function(reached: boolean)
		self:_onLegFinished(npc, reached)
	end)
	trove:Connect(humanoid.Died, function()
		npc.dead = true
		task.delay(DRIVER.CorpseTime, function()
			local wasBot = npc.isBot
			npc.trove:Destroy()
			if wasBot then
				self:_respawnBot()
			end
		end)
	end)
	trove:Connect(model.AncestryChanged, function()
		if not model:IsDescendantOf(workspace) then
			npc.trove:Destroy()
		end
	end)
	return model
end

--- Rounds: bots join in the lobby and leave between rounds (Fill config). Call from the round
--- loop at every phase change.
function NpcService:SetRoundActive(active: boolean)
	self._roundActive = active
	self:_reconcileBots()
end

function NpcService:_forget(npc: Npc)
	if self._npcs[npc.id] ~= npc then
		return
	end
	self._npcs[npc.id] = nil
	npc.pathGen += 1 -- any ComputeAsync in flight is now stale
	if npc.isBot then
		self._botCount -= 1
	end
end

function NpcService:_botSpawnCFrame(): CFrame
	local spawns = CollectionService:GetTagged(DRIVER.BotSpawnTag)
	local pick = spawns[math.random(1, math.max(1, #spawns))]
	if pick and pick:IsA("BasePart") then
		return pick.CFrame + Vector3.new(0, 4, 0)
	end
	return CFrame.new(0, 5, 0)
end

function NpcService:_spawnBot()
	local model = self:Spawn(DRIVER.BotTemplate, self:_botSpawnCFrame(), true)
	local humanoid = model and model:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.DisplayName = DRIVER.BotNames[math.random(1, #DRIVER.BotNames)]
	end
end

function NpcService:_reconcileBots()
	local delta = NpcBrain.botFill(#Players:GetPlayers(), self._botCount, self._roundActive, FILL)
	for _ = 1, math.max(0, delta) do
		self:_spawnBot()
	end
	if delta < 0 then
		local removed = 0
		for _, npc in self._npcs do
			if removed >= -delta then
				break
			end
			if npc.isBot then
				npc.trove:Destroy()
				removed += 1
			end
		end
	end
end

function NpcService:_respawnBot()
	-- A dead bot comes back like a player would; it is not a mid-round JOIN, so ignore FillMidRound.
	if NpcBrain.botFill(#Players:GetPlayers(), self._botCount, false, FILL) > 0 then
		self:_spawnBot()
	end
end

function NpcService:_targets(): { Target }
	local list = {}
	for _, player in Players:GetPlayers() do
		local char = player.Character
		local humanoid = char and char:FindFirstChildOfClass("Humanoid")
		local root = char and char.PrimaryPart
		if char and humanoid and root and humanoid.Health > 0 then
			table.insert(
				list,
				{ id = tostring(player.UserId), model = char, root = root, humanoid = humanoid }
			)
		end
	end
	return list
end

function NpcService:_schedule()
	local now = os.clock()
	local targets = self:_targets()
	local thinks = 0
	for _, npc in self._npcs do
		if thinks >= DRIVER.MaxThinksPerStep then
			break -- the rest stay due and go first next step
		end
		if npc.dead or now < npc.nextThinkAt then
			continue
		end
		thinks += 1
		local ok, err = xpcall(function()
			self:_think(npc, targets, now)
		end, debug.traceback)
		if not ok then
			warn(`[NpcService] {npc.id} think failed: {err}`)
			npc.nextThinkAt = now + DRIVER.SleepCheck
		end
	end
end

function NpcService:_canSee(npc: Npc, target: Target, engaged: boolean): boolean
	local eye = npc.root.Position + Vector3.new(0, DRIVER.EyeHeight, 0)
	local toTarget = target.root.Position - eye
	if toTarget.Magnitude > BRAIN.SightRange then
		return false
	end
	if not engaged then
		local flat = Vector3.new(toTarget.X, 0, toTarget.Z)
		local look = npc.root.CFrame.LookVector
		if
			flat.Magnitude > 0.01
			and flat.Unit:Dot(Vector3.new(look.X, 0, look.Z).Unit)
				< math.cos(math.rad(DRIVER.ViewHalfAngle))
		then
			return false
		end
	end
	-- Head first, then chest: one ray from one height misses over low cover.
	for _, height in { 1.5, 0 } do
		local aim = target.root.Position + Vector3.new(0, height, 0)
		local hit = workspace:Raycast(eye, aim - eye, npc.rayParams)
		if not hit or hit.Instance:IsDescendantOf(target.model) then
			return true
		end
	end
	return false
end

function NpcService:_think(npc: Npc, targets: { Target }, now: number)
	local pos = npc.root.Position

	-- Budget: think rate from the nearest player; asleep when nobody is near.
	local nearest: Target? = nil
	local nearestDist = math.huge
	for _, target in targets do
		local d = (target.root.Position - pos).Magnitude
		if d < nearestDist then
			nearest, nearestDist = target, d
		end
	end
	local interval = NpcBrain.thinkInterval(nearestDist, BUDGET)
	if interval == nil then
		self:_stop(npc)
		npc.nextThinkAt = now + DRIVER.SleepCheck
		npc.lastThinkAt = now
		return
	end
	npc.nextThinkAt = now + interval

	-- Perception, as plain numbers.
	local engaged = npc.brain.state == "Chase" or npc.brain.state == "Attack"
	local perception: NpcBrain.Perception = {
		health = npc.humanoid.Health,
		x = pos.X,
		z = pos.Z,
		homeX = npc.homeX,
		homeZ = npc.homeZ,
		targetId = if nearest then nearest.id else nil,
		targetX = if nearest then nearest.root.Position.X else nil,
		targetZ = if nearest then nearest.root.Position.Z else nil,
		canSee = nearest ~= nil and self:_canSee(npc, nearest, engaged),
		stuck = npc.stuck,
		pathFailed = npc.pathFailed,
	}
	npc.stuck, npc.pathFailed = false, false

	local dt = math.min(now - npc.lastThinkAt, DRIVER.MaxThinkDt)
	npc.lastThinkAt = now
	local before = npc.brain.state
	local intent = NpcBrain.step(npc.brain, perception, dt, BRAIN)
	if DRIVER.LogTransitions and npc.brain.state ~= before then
		-- Read through LogService in play; more than ~2 per second for one NPC = thrash.
		print(
			`[Npc] {npc.id} {before}->{npc.brain.state} t={string.format("%.1f", npc.brain.clock)}`
		)
	end

	-- Act.
	npc.humanoid.WalkSpeed = if intent.run then DRIVER.RunSpeed else DRIVER.WalkSpeed
	if intent.kind == "Stand" or not intent.x or not intent.z then
		self:_stop(npc)
		return
	end
	if intent.kind == "Attack" and nearest and nearest.id == intent.targetId then
		npc.humanoid:MoveTo(nearest.root.Position) -- close range: no path needed
		npc.waypoints, npc.goal = {}, nil
		if now - npc.lastAttackAt >= DRIVER.AttackCooldown then
			npc.lastAttackAt = now
			if self.OnAttack then
				self.OnAttack(npc.model, nearest.model)
			else
				nearest.humanoid:TakeDamage(DRIVER.AttackDamage)
			end
		end
		return
	end

	-- MoveTo: path, repath when the goal moved / the path was blocked / it ran out short.
	local goal = groundAt(intent.x, intent.z, pos.Y, npc.rayParams)
	local moved = npc.goal == nil or flatDistance(npc.goal :: Vector3, goal) > DRIVER.RepathDistance
	local ranOut = npc.wpIndex > #npc.waypoints and flatDistance(pos, goal) > BRAIN.ArriveRadius
	if (moved or npc.needRepath or ranOut) and now - npc.lastPathAt >= DRIVER.RepathInterval then
		if moved then
			npc.repaths = 0
		end
		npc.needRepath = false
		self:_requestPath(npc, goal)
	end

	-- Keep the current leg alive past the engine's 8 s MoveTo timeout.
	local wp = npc.waypoints[npc.wpIndex]
	if wp and now - npc.legStartedAt > DRIVER.LegTimeout then
		npc.humanoid:MoveTo(wp.Position)
		npc.legStartedAt = now
	end

	-- Stuck: wanted to move, did not, over a whole window.
	if now - npc.progressAt >= DRIVER.StuckWindow then
		if flatDistance(pos, npc.progressPos) < DRIVER.StuckDistance then
			npc.stuck = true
			npc.needRepath = true
		end
		npc.progressPos, npc.progressAt = pos, now
	end
end

function NpcService:_stop(npc: Npc)
	if npc.goal ~= nil or #npc.waypoints > 0 then
		npc.humanoid:MoveTo(npc.root.Position)
	end
	npc.waypoints, npc.wpIndex, npc.goal = {}, 1, nil
	npc.progressPos, npc.progressAt = npc.root.Position, os.clock()
end

function NpcService:_requestPath(npc: Npc, goal: Vector3)
	if npc.computing then
		return
	end
	npc.computing = true
	npc.goal = goal
	npc.lastPathAt = os.clock()
	npc.pathGen += 1
	local gen = npc.pathGen
	local start = npc.root.Position
	task.spawn(function()
		local ok, err = pcall(function()
			npc.path:ComputeAsync(start, goal) -- yields
		end)
		npc.computing = false
		if gen ~= npc.pathGen or self._npcs[npc.id] ~= npc then
			return -- despawned, or a newer request replaced this one
		end
		if not ok or npc.path.Status ~= Enum.PathStatus.Success then
			if not ok then
				warn(`[NpcService] {npc.id} ComputeAsync failed: {err}`)
			end
			npc.repaths += 1
			if npc.repaths >= DRIVER.MaxRepaths then
				npc.pathFailed = true -- the brain gives up on this goal
				npc.repaths = 0
			end
			return
		end
		npc.repaths = 0
		npc.waypoints = npc.path:GetWaypoints()
		npc.wpIndex = 1 -- waypoint 1 is where the NPC already stands
		self:_advance(npc)
	end)
end

function NpcService:_advance(npc: Npc)
	npc.wpIndex += 1
	local wp = npc.waypoints[npc.wpIndex]
	if not wp then
		return
	end
	if wp.Action == Enum.PathWaypointAction.Jump then
		npc.humanoid.Jump = true
	end
	-- wp.Label carries PathfindingLink / modifier labels ("Climb", "UseBoat"...): handle the
	-- custom ones here before walking, or the NPC walks into the water it was meant to boat over.
	npc.humanoid:MoveTo(wp.Position)
	npc.legStartedAt = os.clock()
end

function NpcService:_onLegFinished(npc: Npc, reached: boolean)
	if not reached then
		return -- timeout or cancelled: the stuck window and LegTimeout handle it
	end
	local wp = npc.waypoints[npc.wpIndex]
	if wp and flatDistance(npc.root.Position, wp.Position) <= DRIVER.WaypointReach then
		self:_advance(npc)
	end
end

return NpcService
