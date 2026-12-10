--!strict
-- FeedbackRules - the pure half of the in-game feedback mailbox: what counts as
-- a note, how often a player may leave one, and the key it is stored under.
-- (roblox-liveops template; spec in tests/FeedbackRules.spec.luau)
--
-- No user id is stored with a note. A note keyed or tagged by user id is
-- personal data the game would have to find and erase on a Roblox
-- right-to-erasure request; a note without one is not.

local FeedbackRules = {}

--- Tidy a note: strip control characters, collapse runs of whitespace, trim.
--- Returns (text, nil) when it is a note, or (nil, reason) when it is not.
function FeedbackRules.clean(raw: unknown, minChars: number, maxChars: number): (string?, string?)
	if type(raw) ~= "string" then
		return nil, "not text"
	end
	local s = (raw :: string):gsub("%c", " ")
	s = s:gsub("%s+", " ")
	s = s:match("^%s*(.-)%s*$") or ""
	if utf8.len(s) == nil then
		return nil, "not valid text"
	end
	local n = utf8.len(s) :: number
	if n < minChars then
		return nil, "too short"
	end
	if n > maxChars then
		return nil, "too long"
	end
	return s, nil
end

--- May a player who last sent a note at `last` (nil = never) send one at `now`?
function FeedbackRules.allow(last: number?, now: number, cooldown: number): boolean
	return last == nil or now - last >= cooldown
end

--- The DataStore key: "fb-" + 14-digit zero-padded milliseconds + "-" + nonce.
--- Zero-padded so keys sort by time as plain strings, which is what lets the
--- report read "everything after the last key I saw". Under 50 characters.
function FeedbackRules.key(nowSeconds: number, nonce: number): string
	local ms = math.floor(nowSeconds * 1000)
	return string.format("fb-%014d-%04d", ms, nonce % 10000)
end

--- The stored record. `context` is whatever the game knows about where the
--- player was (funnel step, minute in session); it is copied, never trusted.
function FeedbackRules.entry(
	text: string,
	nowSeconds: number,
	placeVersion: number,
	context: { [string]: any }
): { [string]: any }
	local e: { [string]: any } = {
		text = text,
		time = math.floor(nowSeconds),
		placeVersion = placeVersion,
	}
	for k, v in context do
		if type(v) == "number" or type(v) == "string" or type(v) == "boolean" then
			e[k] = v
		end
	end
	return e
end

return FeedbackRules
