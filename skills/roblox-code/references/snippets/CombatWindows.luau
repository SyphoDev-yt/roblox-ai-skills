--!strict
-- CombatWindows - a move's timing contract as data, and the server's checks against it:
-- which phase a move is in, whether a claimed hit falls in the active window (with a jitter
-- allowance), whether the next move may start (finished, or inside a cancel window), and the
-- playback speed that makes the animation span exactly the data. Copy to
-- src/shared/Core/CombatWindows.luau unchanged. Pure: CombatWindows.spec.luau runs under Lune.
-- The anticipation / active / recovery / cancel contract is the standard engine-neutral one.

local CombatWindows = {}

export type Cancel = { From: number, To: number, Into: { string } }
export type Move = {
	Startup: number,
	Active: number,
	Recovery: number,
	Cancel: Cancel?,
	HitStop: number?,
}
export type Allowance = { Base: number, PerPing: number, Max: number }
export type Phase = "anticipation" | "active" | "recovery" | "done"

local function isFinite(value: number): boolean
	return value == value and value ~= math.huge and value ~= -math.huge
end

function CombatWindows.total(move: Move): number
	return move.Startup + move.Active + move.Recovery
end

--- Which phase `t` seconds of MOVE time (wall time minus any hit-stop) falls in.
function CombatWindows.phase(move: Move, t: number): Phase
	if t < move.Startup then
		return "anticipation"
	elseif t < move.Startup + move.Active then
		return "active"
	elseif t < CombatWindows.total(move) then
		return "recovery"
	end
	return "done"
end

--- Reject data that cannot be a move: negative or non-finite times, no active window, a cancel
--- window outside the move or one that opens before the hit could land.
function CombatWindows.validate(move: Move): (boolean, string?)
	for _, key in { "Startup", "Active", "Recovery" } do
		local v = (move :: any)[key]
		if typeof(v) ~= "number" or not isFinite(v) or v < 0 then
			return false, `{key} must be a finite number >= 0`
		end
	end
	if move.Active <= 0 then
		return false, "Active must be > 0: a move with no active window can never hit"
	end
	local c = move.Cancel
	if c then
		if
			c.From < move.Startup + move.Active
			or c.To > CombatWindows.total(move)
			or c.From > c.To
		then
			return false, "Cancel must sit inside recovery: [Startup + Active, total]"
		end
		if #c.Into == 0 then
			return false, "Cancel.Into is empty"
		end
	end
	return true, nil
end

--- Seconds of slack on each window edge for this player's connection.
function CombatWindows.allowance(cfg: Allowance, ping: number): number
	local p = if isFinite(ping) and ping > 0 then ping else 0
	return math.clamp(cfg.Base + cfg.PerPing * p, 0, cfg.Max)
end

--- Move time on the server: wall time since the server accepted the start, minus the hit-stop
--- this move has been frozen for (the client's animation was paused that long, so its windows
--- arrive that much later).
function CombatWindows.moveTime(startedAt: number, now: number, frozen: number): number
	return now - startedAt - math.max(frozen, 0)
end

--- Add one landed hit's hit-stop to a swing's frozen total. Freezes that overlap count once
--- (their union), the same way Juice extends one freeze instead of stacking two. Returns the new
--- (frozen, freezeEnds); start a swing at (0, 0).
function CombatWindows.addFreeze(
	frozen: number,
	freezeEnds: number,
	now: number,
	duration: number
): (number, number)
	if not isFinite(duration) or duration <= 0 then
		return frozen, freezeEnds
	end
	local from = math.max(freezeEnds, now)
	local to = math.max(freezeEnds, now + duration)
	return frozen + (to - from), to
end

--- Is a hit claimed at move time `t` inside the active window, give or take `slack`?
function CombatWindows.hitAccepted(move: Move, t: number, slack: number): (boolean, string)
	if t ~= t then
		return false, "bad time"
	end
	if t < move.Startup - slack then
		return false, "early"
	end
	if t > move.Startup + move.Active + slack then
		return false, "late"
	end
	return true, "ok"
end

--- May `nextName` start while `current` is `t` seconds in? Yes when nothing is running, when the
--- current move is over (within slack), or inside its cancel window into a listed move.
function CombatWindows.canStart(
	current: Move?,
	t: number,
	nextName: string,
	slack: number
): (boolean, string)
	if current == nil then
		return true, "idle"
	end
	if t >= CombatWindows.total(current) - slack then
		return true, "done"
	end
	local c = current.Cancel
	if c and t >= c.From - slack and t <= c.To + slack and table.find(c.Into, nextName) ~= nil then
		return true, "cancel"
	end
	return false, "busy"
end

--- Animation speed that makes a clip of `clipLength` seconds span the move exactly, so its Hit
--- marker lands where the data says. Length is 0 until the clip loads: that returns 1, not inf.
function CombatWindows.playbackSpeed(clipLength: number, move: Move): number
	local total = CombatWindows.total(move)
	if not isFinite(clipLength) or clipLength <= 0 or total <= 0 then
		return 1
	end
	return clipLength / total
end

return CombatWindows
