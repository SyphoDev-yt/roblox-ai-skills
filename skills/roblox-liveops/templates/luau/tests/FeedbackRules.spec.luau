--!strict
local FeedbackRules = require("../src/shared/Core/FeedbackRules")

return {
	["whitespace and control characters are tidied"] = function()
		local s = FeedbackRules.clean("  the  boss\n\tis   too hard  ", 3, 300)
		assert(s == "the boss is too hard", `got {s}`)
	end,
	["too short and too long are refused with a reason"] = function()
		local a, why1 = FeedbackRules.clean("ok", 3, 300)
		local b, why2 = FeedbackRules.clean(string.rep("x", 301), 3, 300)
		assert(a == nil and why1 == "too short", "2 chars is too short")
		assert(b == nil and why2 == "too long", "301 chars is too long")
	end,
	["a non-string is refused"] = function()
		local s, why = FeedbackRules.clean({}, 3, 300)
		assert(s == nil and why == "not text", "a table is not a note")
	end,
	["the length limit counts characters, not bytes"] = function()
		local s = FeedbackRules.clean(string.rep("é", 10), 3, 10)
		assert(s ~= nil, "10 accented characters fit a 10-character limit")
	end,
	["the cooldown"] = function()
		assert(FeedbackRules.allow(nil, 100, 300), "first note is allowed")
		assert(not FeedbackRules.allow(100, 399, 300), "299 s later is refused")
		assert(FeedbackRules.allow(100, 400, 300), "300 s later is allowed")
	end,
	["keys sort by time as strings and stay under 50 characters"] = function()
		local a = FeedbackRules.key(1760000000.5, 7)
		local b = FeedbackRules.key(1760000001, 3)
		assert(a < b, `{a} should sort before {b}`)
		assert(#a < 50, "DataStore keys are at most 50 characters")
		assert(a == "fb-01760000000500-0007", `got {a}`)
	end,
	["an entry copies plain context and drops the rest"] = function()
		local e =
			FeedbackRules.entry("hi there", 10.9, 42, { step = "FirstCatch", minute = 3, bad = {} })
		assert(e.text == "hi there" and e.time == 10 and e.placeVersion == 42, "core fields")
		assert(e.step == "FirstCatch" and e.minute == 3, "plain context kept")
		assert(e.bad == nil, "tables dropped")
		assert(e.userId == nil, "no user id is ever stored")
	end,
}
