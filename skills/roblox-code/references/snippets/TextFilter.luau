--!strict
-- TextFilter - every piece of player-written text that another player can see goes through here
-- before it is displayed: pet names, plot and shop signs, nametags, notes, board posts. Copy to
-- src/server/Modules/TextFilter.luau (a server ModuleScript: Shared would replicate it, and
-- FilterStringAsync is server-only). Player-to-player CHAT does not come here: it goes through
-- TextChatService, which filters it per receiver (see text-filtering.md).
--
--   TextFilter.submit(author, slot, raw)      a NEW edit, shown to everyone. Rate-limited per slot.
--   TextFilter.broadcast(author, raw)         stored text shown to everyone (a saved pet name on join).
--   TextFilter.forViewer(author, raw, viewer) text exactly one player sees.
--
-- Every call FAILS CLOSED: nil means "display nothing" (or TextConfig.Placeholder), never the raw
-- text. Every call yields: re-check that the thing you are labelling still exists afterwards.
-- Facts: create.roblox.com TextService.FilterStringAsync, TextFilterResult, text-filtering and
-- chat/guidelines, checked 2026-12-02. Rules also in EL4CTEO/roblox-skills roblox-text-chat (MIT)
-- and TabooHarmony/roblox-brain roblox-text (MIT).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextService = game:GetService("TextService")

local TextConfig = require(ReplicatedStorage.Shared.Config.TextConfig)

type Cached = {
	result: TextFilterResult,
	at: number,
	everyone: string?,
	viewers: { [number]: string },
}

local TextFilter = {}

local cache: { [number]: { [string]: Cached } } = {} -- [authorUserId][raw]
local lastEdit: { [number]: { [string]: number } } = {} -- [authorUserId][slot] = os.clock()
local latest: { [number]: { [string]: number } } = {} -- [authorUserId][slot] = newest request number
local requestCount = 0

--- Validates and normalises raw input without yielding. nil + reason when it is not usable text.
function TextFilter.clean(raw: unknown): (string?, string)
	if type(raw) ~= "string" then
		return nil, "not a string"
	end
	if #raw > TextConfig.MaxBytes then
		return nil, "too long" -- checked before any pattern work on a hostile payload
	end
	local text = raw:gsub("%c", " "):gsub("%s+", " "):match("^%s*(.-)%s*$") or ""
	local length = utf8.len(text)
	if not length then
		return nil, "invalid utf-8"
	end
	if length == 0 then
		return nil, "empty"
	end
	if length > TextConfig.MaxLength then
		return nil, "too long"
	end
	return text, "ok"
end

-- One FilterStringAsync per (author, text). Never retried by hand: the docs say it retries
-- internally, and it throws when the author is not in this server.
local function filtered(author: Player, text: string): Cached?
	local perAuthor = cache[author.UserId]
	if not perAuthor then
		perAuthor = {}
		cache[author.UserId] = perAuthor
	end
	local hit = perAuthor[text]
	if hit and os.clock() - hit.at < TextConfig.CacheSeconds then
		return hit
	end
	local ok, result = pcall(function()
		return TextService:FilterStringAsync(text, author.UserId, Enum.TextFilterContext.PublicChat)
	end)
	if not ok then
		warn(`[TextFilter] filter failed for {author.UserId}: {result}`)
		return nil
	end
	local entry: Cached = { result = result, at = os.clock(), viewers = {} }
	-- Bound the cache per author: a player renaming in a loop must not grow server memory.
	local count = 0
	for _ in perAuthor do
		count += 1
	end
	if count >= TextConfig.CachePerAuthor then
		table.clear(perAuthor)
	end
	perAuthor[text] = entry
	return entry
end

local function forEveryone(author: Player, text: string): string?
	local entry = filtered(author, text)
	if not entry then
		return nil
	end
	if entry.everyone then
		return entry.everyone
	end
	local ok, out = pcall(function()
		return entry.result:GetNonChatStringForBroadcastAsync()
	end)
	if not ok then
		warn(`[TextFilter] broadcast string failed for {author.UserId}: {out}`)
		return nil
	end
	entry.everyone = out
	return out
end

--- A new edit by `author` to one editable thing (`slot`, e.g. "PetName:3" or "PlotSign"), shown to
--- everyone. Returns the text to display, or nil and why. A newer submit to the same slot that
--- arrives while this one is filtering wins; this one then returns nil, "superseded".
function TextFilter.submit(author: Player, slot: string, raw: unknown): (string?, string)
	local text, why = TextFilter.clean(raw)
	if not text then
		return nil, why
	end
	local edits = lastEdit[author.UserId]
	if not edits then
		edits = {}
		lastEdit[author.UserId] = edits
	end
	local now = os.clock()
	local previous = edits[slot]
	if previous and now - previous < TextConfig.MinSecondsBetweenEdits then
		return nil, "rate limited"
	end
	edits[slot] = now -- counted before filtering, so failures cannot be used to hammer the filter

	requestCount += 1
	local mine = requestCount
	local slots = latest[author.UserId]
	if not slots then
		slots = {}
		latest[author.UserId] = slots
	end
	slots[slot] = mine

	local out = forEveryone(author, text)
	if author.Parent ~= Players then
		return nil, "author left"
	end
	if slots[slot] ~= mine then
		return nil, "superseded"
	end
	if not out then
		return nil, "filter failed"
	end
	return out, "ok"
end

--- Stored text (loaded from a save) shown to everyone. Not rate-limited: it is not a new edit.
--- Filter again on every load; never save or trust a filtered string as the source of truth.
function TextFilter.broadcast(author: Player, raw: unknown): string?
	local text = TextFilter.clean(raw)
	if not text then
		return nil
	end
	return forEveryone(author, text)
end

--- Text exactly one player sees (filtered for THAT viewer's age and settings).
function TextFilter.forViewer(author: Player, raw: unknown, viewer: Player): string?
	local text = TextFilter.clean(raw)
	if not text then
		return nil
	end
	local entry = filtered(author, text)
	if not entry then
		return nil
	end
	local hit = entry.viewers[viewer.UserId]
	if hit then
		return hit
	end
	local ok, out = pcall(function()
		return entry.result:GetNonChatStringForUserAsync(viewer.UserId)
	end)
	if not ok then
		warn(`[TextFilter] viewer string failed for {author.UserId} -> {viewer.UserId}: {out}`)
		return nil
	end
	entry.viewers[viewer.UserId] = out
	return out
end

Players.PlayerRemoving:Connect(function(player: Player)
	-- Already-displayed broadcast strings stay on screen (a sign outlives its author). The cache
	-- goes now (FilterStringAsync needs the author in this server anyway); the edit clock is kept
	-- for one more limit window, so leaving and rejoining this server does not skip the limit.
	local userId = player.UserId
	cache[userId] = nil
	latest[userId] = nil
	task.delay(TextConfig.MinSecondsBetweenEdits, function()
		if not Players:GetPlayerByUserId(userId) then
			lastEdit[userId] = nil
		end
	end)
end)

return TextFilter
