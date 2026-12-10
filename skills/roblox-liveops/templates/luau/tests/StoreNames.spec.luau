--!strict
local StoreNames = require("../src/shared/Core/StoreNames")

local PLACE = { studioSuffix = "_studio", testSuffix = "_test" }
local LIVE = 111

return {
	["Studio always gets the studio store, even inside the live place"] = function()
		local w = StoreNames.where(true, LIVE, LIVE)
		assert(w == "studio", w)
		assert(StoreNames.name("Player_v1", w, PLACE) == "Player_v1_studio", "suffix")
	end,
	["only the registered live place opens the live store"] = function()
		local w = StoreNames.where(false, LIVE, LIVE)
		assert(w == "live", w)
		assert(StoreNames.name("Player_v1", w, PLACE) == "Player_v1", "no suffix")
	end,
	["any other place is a test place, registered or not"] = function()
		local w = StoreNames.where(false, 222, LIVE)
		assert(w == "test", w)
		assert(StoreNames.name("Player_v1", w, PLACE) == "Player_v1_test", "suffix")
	end,
	["an unset live id never matches, so nothing is live by accident"] = function()
		assert(StoreNames.where(false, 0, 0) == "test", "placeId 0 must not equal an unset live id")
	end,
}
