--!strict
-- StoreNames - which copy of the save data a server may touch.
-- (roblox-liveops template; pure, spec in tests/StoreNames.spec.luau)
--
-- Every place in one Roblox experience shares the same DataStores, and Studio
-- with API access on writes the real ones too. So "is this the live game?" is
-- decided ONCE, here, from the place id - and the answer defaults to NOT LIVE.
-- A brand-new test place, or a copy nobody registered, lands on the test stores
-- without anyone remembering to configure it. Only the one registered live
-- place id ever opens the live store names.

export type Where = "studio" | "live" | "test"

local StoreNames = {}

function StoreNames.where(isStudio: boolean, placeId: number, livePlaceId: number): Where
	if isStudio then
		return "studio"
	end
	if livePlaceId ~= 0 and placeId == livePlaceId then
		return "live"
	end
	return "test"
end

--- The real store name for `base` here. `place` is Config.Liveops.Place.
function StoreNames.name(
	base: string,
	where: Where,
	place: { studioSuffix: string, testSuffix: string }
): string
	if where == "studio" then
		return base .. place.studioSuffix
	elseif where == "test" then
		return base .. place.testSuffix
	end
	return base
end

return StoreNames
