--!strict
-- ContextualTutorials - decides which contextual tutorial (if any) to show now.
-- (roblox-liveops template, stage 2; pure, no Instances, spec in
-- tests/ContextualTutorials.spec.luau)
--
-- The video's rule: teach the core loop in the first 90 seconds, then teach
-- everything else the moment the player first NEEDS it, one thing at a time.
-- So, for a given player state:
--   * at most ONE tutorial is returned, the first eligible one in list order;
--   * each tutorial fires once per player (memory.seen lives in the save);
--   * none fires until the onboarding is done (rules.afterStep reached);
--   * none fires within rules.minGapSeconds of the last one or of the session
--     start ("don't switch context too fast", as a number in Config);
--   * none fires while any rules.pauseWhen expression holds (a battle, a shop).
--
-- Triggers are DATA, never code: design/liveops.json writes "eggs >= 1 and
-- inBattle == false", liveops.py validates it against the declared state
-- variables and compiles it to { var, op, value } conditions in
-- Config/Liveops.luau. Nothing here parses a string or runs loadstring.

export type Cond = { var: string, op: string, value: any }
export type Tutorial = { key: string, when: { Cond }, title: string, body: string }
export type Rules = {
	enabled: boolean,
	minGapSeconds: number,
	afterStep: string,
	pauseWhen: { { Cond } }, -- pause while ANY of these expressions holds
	list: { Tutorial },
}
export type Memory = { seen: { [string]: boolean }, lastAt: number }

local ContextualTutorials = {}

--- A player's memory at session start: `saved` is the save's seen-set (nil the
--- first time). The session start counts as the last tutorial, so nothing pops
--- up the instant a player joins.
function ContextualTutorials.memory(saved: { [string]: boolean }?, now: number): Memory
	return { seen = saved or {}, lastAt = now }
end

--- Does one condition hold? A variable the state does not provide is false,
--- with the reason, so a wiring gap never fires a tutorial by accident.
function ContextualTutorials.holds(c: Cond, state: { [string]: any }): (boolean, string?)
	local v = state[c.var]
	if v == nil then
		return false, `state has no '{c.var}'`
	end
	local op, want = c.op, c.value
	if op == "==" then
		return v == want
	elseif op == "~=" then
		return v ~= want
	end
	if type(v) ~= "number" or type(want) ~= "number" then
		return false, `'{c.var}' {op} needs numbers`
	end
	if op == ">=" then
		return v >= want
	elseif op == "<=" then
		return v <= want
	elseif op == ">" then
		return v > want
	elseif op == "<" then
		return v < want
	end
	return false, `unknown operator '{op}'`
end

--- Do ALL conditions hold (an empty list holds)?
function ContextualTutorials.all(conds: { Cond }, state: { [string]: any }): (boolean, string?)
	for _, c in conds do
		local ok, why = ContextualTutorials.holds(c, state)
		if not ok then
			return false, why
		end
	end
	return true
end

--- The tutorial to show now, or nil and why not. `onboardingDone` says whether
--- the player has reached rules.afterStep (a legacy save counts as done).
--- Does NOT mark anything: call `mark` once the tutorial is actually sent.
function ContextualTutorials.pick(
	rules: Rules,
	state: { [string]: any },
	memory: Memory,
	now: number,
	onboardingDone: boolean
): (Tutorial?, string)
	if not rules.enabled then
		return nil, "disabled"
	end
	if not onboardingDone then
		return nil, "onboarding"
	end
	if now - memory.lastAt < rules.minGapSeconds then
		return nil, "gap"
	end
	for _, p in rules.pauseWhen do
		if ContextualTutorials.all(p, state) then
			return nil, "paused"
		end
	end
	for _, t in rules.list do
		if not memory.seen[t.key] and ContextualTutorials.all(t.when, state) then
			return t, "fire"
		end
	end
	return nil, "none"
end

--- Record that `key` was shown at `now`: never again, and the gap restarts.
function ContextualTutorials.mark(memory: Memory, key: string, now: number)
	memory.seen[key] = true
	memory.lastAt = now
end

return ContextualTutorials
