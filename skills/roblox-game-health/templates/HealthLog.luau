--!strict
-- HealthLog - a copy of every save as it is written, kept in a few shared keys that the health check reads in a minute
-- (built to make the full save read at least 5x faster).
--
-- The health check read every save one GetAsync at a time inside Studio's budget (about 165 a minute): 6,400 saves
-- took 40 minutes and the count grows every day, and Open Cloud is capped at 300 reads a minute a game. So each
-- server keeps the saves it wrote this UTC hour in ONE key of its own store, h<yyyymmddhh>-<JobId>[-<part>], written
-- every FLUSH_SECONDS and at shutdown. roblox-game-health's `saves.py --log` reads the keys from the hour of its last
-- full read on and lays them over that read, the newest copy of each save winning: a day is a few hundred keys.
--
-- One key per server and hour, so no two servers ever write the same key (a key takes one write every 6 s). Its own
-- store through StoreNames (Liveops.Stores.Health), so Studio and a test place write their own copy and nothing here
-- can touch a save. The copy is the save as ProfileService wrote it: { data = profile, c = firstSeen, u = os.time() }.
--
-- KEPT KEEP_DAYS DAYS, then deleted (checked against Roblox's data rules). Every data store of an experience
-- shares one storage limit (100 MB + 1 MB per lifetime player), and a copy per player per hour played would fill it
-- within weeks. And a right-to-erasure request asks for a user's data to go from everything: Roblox's own deletion
-- templates can remove a per-player save key, never one player out of a key holding many. So each server, at its start
-- and at every new hour, deletes the keys of the days just past KEEP_DAYS: a player's copies are gone within about a
-- week. The health check needs only the days since its last full read, which runs about weekly.

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Liveops = require(ReplicatedStorage.Shared.Config.Liveops)
local StoreNames = require(ReplicatedStorage.Shared.Core.StoreNames)

local FLUSH_SECONDS = 120
local MAX_BYTES = 3_500_000 -- a key holds 4 MB; past this the hour goes on in a new part
local KEEP_DAYS = 7
local PRUNE_DAYS = 3 -- the days past KEEP_DAYS each sweep checks, so a day no server was up for is still caught
local SAVE_RESERVE = 20 -- deletes wait while the write budget is below this, so a player's save never waits for them

local HealthLog = {}

local store: DataStore? = nil
local rows = {} :: { [string]: { data: any, c: number?, u: number } } -- this hour's saves, by save key
local hour, part, dirty = "", 1, false
local server = if game.JobId ~= "" then game.JobId else "studio"
local pruning = false

local function hourNow(): string
	return os.date("!%Y%m%d%H") :: string
end

local function keyName(): string
	return `h{hour}-{server}` .. (if part > 1 then `-{part}` else "")
end

--- Writes this hour's copies, if anything changed since the last write.
function HealthLog.flush()
	if not dirty or not store or hour == "" then
		return
	end
	dirty = false
	local ok, json = pcall(function()
		return HttpService:JSONEncode(rows)
	end)
	if ok and #json > MAX_BYTES then
		-- too big for one key: the next saves start a new part (the ones since the last write wait for their next save)
		warn(`[HealthLog] {keyName()} reached {#json} bytes; starting part {part + 1}`)
		part += 1
		rows = {}
		return
	end
	local key = keyName()
	local wrote, err = pcall(function()
		(store :: DataStore):SetAsync(key, rows)
	end)
	if not wrote then
		dirty = true -- tried again at the next flush
		warn("[HealthLog] write failed:", err)
	end
end

--- Deletes the keys of the days just past KEEP_DAYS (h<yyyymmdd>...). Other servers may sweep the same days at the same
--- time; deleting a key twice is harmless. Slow on purpose: it waits on the write budget the saves share.
local function prune()
	if pruning or not store then
		return
	end
	pruning = true
	for back = KEEP_DAYS + 1, KEEP_DAYS + PRUNE_DAYS do
		local day = os.date("!%Y%m%d", os.time() - back * 86400)
		local ok, pages = pcall(function()
			return (store :: DataStore):ListKeysAsync("h" .. day)
		end)
		if not ok then
			break
		end
		while true do
			for _, k in (pages :: DataStoreKeyPages):GetCurrentPage() do
				while
					DataStoreService:GetRequestBudgetForRequestType(
						Enum.DataStoreRequestType.SetIncrementAsync
					) < SAVE_RESERVE
				do
					task.wait(5)
				end
				pcall(function()
					(store :: DataStore):RemoveAsync((k :: DataStoreKey).KeyName)
				end)
			end
			if (pages :: DataStoreKeyPages).IsFinished then
				break
			end
			local more = pcall(function()
				(pages :: DataStoreKeyPages):AdvanceToNextPageAsync()
			end)
			if not more then
				break
			end
		end
	end
	pruning = false
end

--- ProfileService calls this as it writes a save (an autosave or the one at leaving).
function HealthLog.note(key: string, profile: any)
	if not store then
		return
	end
	local now = hourNow()
	if now ~= hour then -- a new hour: the last one's key is finished, a new one starts
		HealthLog.flush()
		rows, hour, part = {}, now, 1
		task.spawn(prune)
	end
	local first = profile.firstSeen
	rows[key] = {
		data = profile,
		c = if type(first) == "number" and first > 0 then first else nil,
		u = os.time(),
	}
	dirty = true
end

function HealthLog.start()
	local ok, opened = pcall(function()
		return DataStoreService:GetDataStore(
			StoreNames.name(
				Liveops.Stores.Health,
				StoreNames.where(RunService:IsStudio(), game.PlaceId, Liveops.Place.livePlaceId),
				Liveops.Place
			)
		)
	end)
	if not ok then
		warn("[HealthLog] no DataStore:", opened)
		return
	end
	store = opened
	task.spawn(prune)
	task.spawn(function()
		while true do
			task.wait(FLUSH_SECONDS)
			HealthLog.flush()
		end
	end)
end

return HealthLog
