--!strict
-- MatchService (lobby place) - copy to src/server/Services/MatchService.luau with
-- src/shared/Core/Matchmaking.luau and src/shared/Config/MatchConfig.luau (teleport.md), and add
-- "JoinQueue" to Net.luau. Queue tickets in a MemoryStore queue, form matches in whichever lobby
-- server reads the batch, hand each ticket its assignment through a MemoryStore hash map, and let
-- the lobby server that HOLDS the players teleport them (TeleportAsync only moves players in the
-- calling server). Proven only by the gates: no teleport or MemoryStore call has been run.

local HttpService = game:GetService("HttpService")
local MemoryStoreService = game:GetService("MemoryStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TeleportService = game:GetService("TeleportService")

local Knit = require(ReplicatedStorage.Packages.Knit)
local Config = require(ReplicatedStorage.Shared.Config.MatchConfig)
local Matchmaking = require(ReplicatedStorage.Shared.Core.Matchmaking)
local Net = require(ReplicatedStorage.Shared.Net)

type Ticket = Matchmaking.Ticket
type Assignment = { matchId: string }

local MatchService = Knit.CreateService({
	Name = "MatchService",
	_waiting = {} :: { [string]: Ticket }, -- tickets whose players are in THIS server
	_attempts = {} :: { [Player]: number },
})

local queue = MemoryStoreService:GetQueue(Config.QueueName, Config.InvisibleSeconds)
local assignments = MemoryStoreService:GetHashMap(Config.AssignmentMap)

local function guarded(name: string, seconds: number, body: () -> ())
	task.spawn(function()
		while true do
			local ok, err = xpcall(function(): string?
				body()
				return nil -- a value, so xpcall has two returns for luau-lsp
			end, debug.traceback)
			if not ok then
				warn(`[MatchService] {name} failed: {err}`)
			end
			task.wait(seconds)
		end
	end)
end

function MatchService:KnitInit()
	Net.server("JoinQueue").OnServerEvent:Connect(function(player: Player)
		self:_join(player)
	end)
	TeleportService.TeleportInitFailed:Connect(
		function(
			player: Player,
			result: Enum.TeleportResult,
			message: string,
			_placeId: number,
			options: TeleportOptions
		)
			self:_retry(player, result.Name, message, options)
		end
	)
	Players.PlayerRemoving:Connect(function(player: Player)
		self._attempts[player] = nil
		for id, ticket in self._waiting do
			if table.find(ticket.userIds, player.UserId) then
				self._waiting[id] = nil -- its match may arrive one short; the round server copes
			end
		end
	end)
end

function MatchService:KnitStart()
	guarded("match", Config.MatchEverySeconds, function()
		self:_formBatch()
	end)
	guarded("poll", Config.PollSeconds, function()
		self:_pollAssignments()
	end)
end

function MatchService:_join(player: Player)
	for _, ticket in self._waiting do
		if table.find(ticket.userIds, player.UserId) then
			return -- already queued: one ticket per player
		end
	end
	local rating = player:GetAttribute("Rating")
	local ticket: Ticket = {
		id = HttpService:GenerateGUID(false),
		userIds = { player.UserId }, -- a party ticket lists every member; all must be in this server
		rating = if type(rating) == "number" then rating else 1000,
		joinedAt = os.time(),
	}
	local ok, err = pcall(function()
		queue:AddAsync(ticket, Config.TicketSeconds)
	end)
	if ok then
		self._waiting[ticket.id] = ticket
	else
		warn(`[MatchService] queue add failed for {player.UserId}: {err}`)
	end
end

-- Any lobby server may run this: ReadAsync hides the batch from the others until RemoveAsync.
function MatchService:_formBatch()
	local items, batchId = queue:ReadAsync(100, false, 0)
	if type(items) ~= "table" or #items == 0 then
		return
	end
	local matches, leftover = Matchmaking.form(items :: { Ticket }, os.time(), Config.Match)
	for _, match in matches do
		local matchId = HttpService:GenerateGUID(false) -- doubles as the ReservedServerId
		assignments:SetAsync(`roster:{matchId}`, { userIds = match.userIds }, Config.RosterSeconds)
		for _, ticket in match.tickets do
			assignments:SetAsync(ticket.id, { matchId = matchId }, Config.AssignmentSeconds)
		end
	end
	for _, ticket in leftover do
		queue:AddAsync(ticket, Config.TicketSeconds, 1) -- priority 1: ahead of new tickets (0)
	end
	queue:RemoveAsync(batchId)
end

function MatchService:_pollAssignments()
	for id, ticket in self._waiting do
		local ok, found = pcall(function()
			return assignments:GetAsync(id)
		end)
		if not ok or type(found) ~= "table" then
			continue
		end
		local assignment = found :: Assignment
		self._waiting[id] = nil
		local party = {}
		for _, userId in ticket.userIds do
			local member = Players:GetPlayerByUserId(userId)
			if member then
				table.insert(party, member)
			end
		end
		local options = Instance.new("TeleportOptions")
		options.ReservedServerId = assignment.matchId
		options:SetTeleportData({ matchId = assignment.matchId }) -- a HINT; the roster is the truth
		self:_teleport(party, options, 1)
	end
end

function MatchService:_teleport(party: { Player }, options: TeleportOptions, attempt: number)
	if #party == 0 then
		return
	end
	for _, player in party do
		self._attempts[player] = attempt
	end
	local ok, err = pcall(function()
		TeleportService:TeleportAsync(Config.RoundPlaceId, party, options)
	end)
	if not ok then
		for _, player in party do
			self:_retry(player, "Error", tostring(err), options)
		end
	end
end

function MatchService:_retry(
	player: Player,
	result: string,
	message: string,
	options: TeleportOptions
)
	local attempt = self._attempts[player] or 1
	local delay = Matchmaking.retryDelay(result, attempt, Config.Retry)
	if not delay then
		warn(`[MatchService] teleport gave up for {player.UserId}: {result} {message}`)
		self._attempts[player] = nil
		return -- tell the player (a Net remote) and offer to queue again
	end
	task.delay(delay, function()
		if player.Parent == Players then
			self:_teleport({ player }, options, attempt + 1)
		end
	end)
end

return MatchService
