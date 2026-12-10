--!strict
-- Matchmaking.spec - copy to tests/Matchmaking.spec.luau. Swap CFG for the game's
-- MatchConfig when there is one, so a retune that strands parties fails here.

local Matchmaking = require("../src/shared/Core/Matchmaking")

type Ticket = Matchmaking.Ticket

local CFG: Matchmaking.Cfg = { MatchSize = 4, BaseWindow = 100, WindowGrowthPerSecond = 10, MaxWindow = 500 }
local RETRY: Matchmaking.RetryCfg = { MaxAttempts = 4, BaseDelay = 1, MaxDelay = 8, FloodDelay = 15 }

local nextUser = 0
local function ticket(id: string, size: number, rating: number, joinedAt: number): Ticket
	local userIds = {}
	for _ = 1, size do
		nextUser += 1
		table.insert(userIds, nextUser)
	end
	return { id = id, userIds = userIds, rating = rating, joinedAt = joinedAt }
end

local function ids(match: Matchmaking.Match): string
	local out = {}
	for _, t in match.tickets do
		table.insert(out, t.id)
	end
	table.sort(out)
	return table.concat(out, ",")
end

return {
	["the rating window widens with waiting and stops at the cap"] = function()
		assert(Matchmaking.window(0, CFG) == 100)
		assert(Matchmaking.window(10, CFG) == 200)
		assert(Matchmaking.window(3600, CFG) == 500, "an hour in the queue must not match anyone with anyone")
	end,

	["a party is never split, even when a greedy fill would strand it"] = function()
		-- Oldest is the trio: 3 + nothing of size 1 = no match. The two duos fill 4 exactly.
		local matches, leftover = Matchmaking.form({
			ticket("trio", 3, 1000, 0),
			ticket("duoA", 2, 1000, 1),
			ticket("duoB", 2, 1000, 2),
		}, 2, CFG)
		assert(#matches == 1 and ids(matches[1]) == "duoA,duoB", "expected the two duos together")
		assert(#leftover == 1 and leftover[1].id == "trio", "the trio waits, whole")
		assert(#matches[1].userIds == CFG.MatchSize)
	end,

	["the oldest tickets are matched first"] = function()
		local matches, leftover = Matchmaking.form({
			ticket("new", 1, 1000, 50),
			ticket("old1", 1, 1000, 1),
			ticket("old2", 1, 1000, 2),
			ticket("old3", 1, 1000, 3),
			ticket("old4", 1, 1000, 4),
		}, 50, CFG)
		assert(#matches == 1 and ids(matches[1]) == "old1,old2,old3,old4")
		assert(leftover[1].id == "new")
	end,

	["far-apart ratings wait until the window has grown"] = function()
		local batch = { ticket("a", 2, 1000, 0), ticket("b", 2, 1300, 0) }
		local early = Matchmaking.form(batch, 0, CFG)
		local later = Matchmaking.form(batch, 20, CFG) -- window 300 after 20 s
		assert(#early == 0, "300 apart must not match at once")
		assert(#later == 1, "after 20 s the window covers 300")
	end,

	["nobody is placed in two matches"] = function()
		local batch = {}
		for i = 1, 40 do
			table.insert(batch, ticket(`t{i}`, (i % 3) + 1, 1000 + (i % 7) * 30, i))
		end
		local matches = Matchmaking.form(batch, 100, CFG)
		local seen: { [number]: boolean } = {}
		for _, match in matches do
			assert(#match.userIds == CFG.MatchSize, `a match of {#match.userIds}`)
			for _, userId in match.userIds do
				assert(not seen[userId], `user {userId} placed twice`)
				seen[userId] = true
			end
		end
		assert(#matches > 0)
	end,

	["a party bigger than a match is left over, not forced in"] = function()
		local matches, leftover = Matchmaking.form({ ticket("huge", 5, 1000, 0) }, 0, CFG)
		assert(#matches == 0 and #leftover == 1)
	end,

	["teleport retries: Flooded waits long, Failure backs off, both stop at the cap"] = function()
		assert(Matchmaking.retryDelay("Flooded", 1, RETRY) == 15)
		assert(Matchmaking.retryDelay("Failure", 1, RETRY) == 1)
		assert(Matchmaking.retryDelay("Failure", 3, RETRY) == 4)
		assert(Matchmaking.retryDelay("Error", 2, RETRY) == 2, "a thrown TeleportAsync retries like Failure")
		assert(Matchmaking.retryDelay("Failure", 4, RETRY) == nil, "uncapped retries loop forever")
	end,

	["teleport results that cannot succeed on retry are never retried"] = function()
		for _, result in { "Unauthorized", "GameNotFound", "GameEnded", "GameFull", "IsTeleporting" } do
			assert(Matchmaking.retryDelay(result, 1, RETRY) == nil, `{result} was retried`)
		end
	end,
}
