--!strict
-- FunnelLedger - decides which funnel steps get logged: each step once, in
-- order, never for a player who started before the funnels existed.
-- (roblox-liveops template; pure, no Instances, spec in tests/FunnelLedger.spec.luau)
--
-- Roblox already counts only the first instance of a step and treats a skipped
-- step as completed. That is exactly why this exists: a step the code forgot to
-- fire looks like a 100% conversion on the dashboard. Here a skip is COUNTED and
-- returned, so the debug mirror can shout about it in Studio.
--
-- The state lives in the player's save (`save.liveops`), so a rejoin does not
-- re-log step 1 and a session that ends mid-funnel resumes where it was.

export type State = {
	legacy: boolean, -- started before the funnels existed: log nothing, ever
	steps: { [string]: number }, -- funnel name -> last step logged
}

local FunnelLedger = {}

--- A brand-new player's ledger.
function FunnelLedger.fresh(): State
	return { legacy = false, steps = {} }
end

--- The ledger for a loaded save. `saved` is whatever was in the save (nil the
--- first time); `hasProgress` says whether this save already played without a
--- ledger. Such a player is LEGACY: half their onboarding happened unlogged, so
--- logging the rest would add players who skip straight to step 5.
function FunnelLedger.adopt(saved: any?, hasProgress: boolean): State
	if type(saved) == "table" and type(saved.steps) == "table" then
		return { legacy = saved.legacy == true, steps = saved.steps }
	end
	return { legacy = hasProgress, steps = {} }
end

--- Should step `step` of `funnel` be logged now? Returns (log, skipped): log is
--- false for a repeat, an earlier step or a legacy player; skipped is how many
--- steps between the last logged one and this one were never logged.
function FunnelLedger.advance(state: State, funnel: string, step: number): (boolean, number)
	if state.legacy then
		return false, 0
	end
	local last = state.steps[funnel] or 0
	if step <= last then
		return false, 0
	end
	state.steps[funnel] = step
	return true, step - last - 1
end

--- The last step logged for `funnel` (0 = none).
function FunnelLedger.last(state: State, funnel: string): number
	return state.steps[funnel] or 0
end

--- Whole minutes since `since` (os.time seconds), floored, never negative.
function FunnelLedger.minutes(since: number, now: number): number
	return math.max(0, math.floor((now - since) / 60))
end

return FunnelLedger
