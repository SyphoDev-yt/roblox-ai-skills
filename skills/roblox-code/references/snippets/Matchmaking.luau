--!strict
-- Matchmaking - the pure core of a lobby -> round-server queue. Copy to
-- src/shared/Core/Matchmaking.luau unchanged; spec in Matchmaking.spec.luau beside this file.
--   form(tickets, now, cfg)         which queued tickets make a match: parties never split, oldest
--                                   first, a rating window that widens the longer a ticket waits
--   window(waited, cfg)             that window
--   retryDelay(result, attempt, cfg) how long to wait before retrying a failed teleport, nil = stop
-- No MemoryStore, no TeleportService, no Enum: the service passes plain tables and result NAMES
-- (`result.Name` of an Enum.TeleportResult, or "Error" when TeleportAsync threw).
-- Retry rule from create.roblox.com/docs/projects/teleport (retry Flooded and Failure only),
-- with the attempt cap that EL4CTEO/roblox-skills (MIT) teleport-matchmaking lacked.

local Matchmaking = {}

export type Ticket = {
	id: string, -- one per party (a solo player is a party of one)
	userIds: { number }, -- all in the same lobby server; the party's size is #userIds
	rating: number,
	joinedAt: number, -- server clock (os.time) when the ticket was queued
}

export type Match = { tickets: { Ticket }, userIds: { number } }

export type Cfg = {
	MatchSize: number, -- players per round server
	BaseWindow: number, -- rating difference accepted at once
	WindowGrowthPerSecond: number,
	MaxWindow: number,
}

export type RetryCfg = {
	MaxAttempts: number,
	BaseDelay: number,
	MaxDelay: number,
	FloodDelay: number,
}

function Matchmaking.window(waited: number, cfg: Cfg): number
	local grown = cfg.BaseWindow + math.max(0, waited) * cfg.WindowGrowthPerSecond
	return math.min(grown, cfg.MaxWindow)
end

local function older(a: Ticket, b: Ticket): boolean
	if a.joinedAt ~= b.joinedAt then
		return a.joinedAt < b.joinedAt
	end
	return a.id < b.id
end

-- 0/1 subset sum over party sizes, preferring older candidates: returns the indexes (into
-- `candidates`) whose sizes add up to exactly `target`, or nil.
local function pick(candidates: { Ticket }, target: number): { number }?
	if target == 0 then
		return {}
	end
	local reach: { [number]: boolean } = { [0] = true }
	local via: { [number]: { item: number, from: number } } = {}
	for i, ticket in candidates do
		local size = #ticket.userIds
		for s = target, size, -1 do
			if reach[s - size] and not reach[s] then
				reach[s] = true
				via[s] = { item = i, from = s - size }
			end
		end
		if reach[target] then
			break
		end
	end
	if not reach[target] then
		return nil
	end
	local out = {}
	local s = target
	while s > 0 do
		local step = via[s]
		table.insert(out, step.item)
		s = step.from
	end
	return out
end

--- Forms as many full matches as the batch allows. Each anchor (oldest first) gathers tickets
--- within ITS window, so the longest wait decides how wide the search is. Returns the matches and
--- the tickets left over, which the service puts back in the queue unchanged (same joinedAt).
function Matchmaking.form(tickets: { Ticket }, now: number, cfg: Cfg): ({ Match }, { Ticket })
	local order = table.clone(tickets)
	table.sort(order, older)
	local used: { [Ticket]: boolean } = {}
	local matches: { Match } = {}

	for _, anchor in order do
		local size = #anchor.userIds
		if used[anchor] or size == 0 or size > cfg.MatchSize then
			continue
		end
		local reach = Matchmaking.window(now - anchor.joinedAt, cfg)
		local candidates: { Ticket } = {}
		for _, other in order do
			if
				other ~= anchor
				and not used[other]
				and math.abs(other.rating - anchor.rating) <= reach
			then
				table.insert(candidates, other)
			end
		end
		local chosen = pick(candidates, cfg.MatchSize - size)
		if chosen then
			local match: Match = { tickets = { anchor }, userIds = table.clone(anchor.userIds) }
			used[anchor] = true
			for _, index in chosen do
				local ticket = candidates[index]
				used[ticket] = true
				table.insert(match.tickets, ticket)
				for _, userId in ticket.userIds do
					table.insert(match.userIds, userId)
				end
			end
			table.insert(matches, match)
		end
	end

	local leftover: { Ticket } = {}
	for _, ticket in order do
		if not used[ticket] then
			table.insert(leftover, ticket)
		end
	end
	return matches, leftover
end

local RETRY: { [string]: boolean } = { Failure = true, Flooded = true, Error = true }

--- Seconds to wait before teleport attempt `attempt + 1`, or nil to give up and tell the player.
--- `attempt` counts attempts already made (1 after the first failure).
function Matchmaking.retryDelay(result: string, attempt: number, cfg: RetryCfg): number?
	if not RETRY[result] or attempt >= cfg.MaxAttempts then
		return nil
	end
	if result == "Flooded" then
		return cfg.FloodDelay
	end
	return math.min(cfg.BaseDelay * 2 ^ (attempt - 1), cfg.MaxDelay)
end

return Matchmaking
