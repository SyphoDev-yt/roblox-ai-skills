--!strict
-- JuiceMath - pure maths for game feel and the gameplay camera: trauma shake, overlapping
-- hit-stop, FOV punch, flash rate limit, drift-free recoil, frame-rate independent smoothing,
-- radial stick deadzone, lock-on pick, and sanitised player feel options. Copy to
-- src/shared/Core/JuiceMath.luau unchanged. No Instances, no services, no yielding, so
-- JuiceMath.spec.luau runs under `lune run test`; Juice and GameCamera only call into it.
-- Ideas ported from gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0), game-feel and
-- camera-systems (Godot examples; no code copied).

local JuiceMath = {}

export type HitStop = { startedAt: number, endsAt: number }
export type LockCandidate = { angle: number, distance: number }
export type FeelOptions = { shake: number, flashes: boolean, motion: number }

local function isFinite(value: number): boolean
	return value == value and value ~= math.huge and value ~= -math.huge
end

-- Trauma ---------------------------------------------------------------------------------------

--- Add trauma from a hit, clamped to 0..1.
function JuiceMath.addTrauma(trauma: number, amount: number): number
	if not isFinite(amount) then
		return trauma
	end
	return math.clamp(trauma + amount, 0, 1)
end

--- Linear decay in REAL seconds (hit-stop does not pause it), never below 0.
function JuiceMath.decayTrauma(trauma: number, dt: number, perSecond: number): number
	return math.max(0, trauma - perSecond * math.max(dt, 0))
end

--- Shake angles in degrees: (pitch, yaw, roll) = max * trauma^exponent * noise(t) * scale.
--- Smooth summed sines, never per-frame random (that reads as jitter, not shake).
function JuiceMath.shake(
	trauma: number,
	t: number,
	scale: number,
	maxPitch: number,
	maxYaw: number,
	maxRoll: number,
	exponent: number,
	frequency: number
): (number, number, number)
	local amount = (math.clamp(trauma, 0, 1) ^ exponent) * math.clamp(scale, 0, 1)
	if amount <= 0 then
		return 0, 0, 0
	end
	local s = t * frequency
	local pitch = (math.sin(s * 1.7) + math.sin(s * 2.3 + 1.3)) * 0.5
	local yaw = (math.sin(s * 1.9 + 4.1) + math.sin(s * 2.9 + 0.7)) * 0.5
	local roll = (math.sin(s * 1.1 + 2.2) + math.sin(s * 1.6 + 5.4)) * 0.5
	return maxPitch * amount * pitch, maxYaw * amount * yaw, maxRoll * amount * roll
end

-- Hit-stop -------------------------------------------------------------------------------------

--- Resolve a new hit-stop request against the one running. A hit during a freeze EXTENDS it to
--- whichever ends later (a short hit never cuts a long one short), capped at `maxChain` seconds
--- from the start of the chain, so a flurry cannot freeze the game. Returns the new state; the
--- caller restores animation speed once, when `now >= endsAt` for the LATEST state.
function JuiceMath.hitStopRequest(
	state: HitStop?,
	now: number,
	duration: number,
	maxChain: number
): HitStop?
	if not isFinite(duration) or duration <= 0 then
		return state
	end
	if state == nil or now >= state.endsAt then
		return { startedAt = now, endsAt = now + math.min(duration, maxChain) }
	end
	local endsAt = math.min(math.max(state.endsAt, now + duration), state.startedAt + maxChain)
	return { startedAt = state.startedAt, endsAt = endsAt }
end

function JuiceMath.hitStopActive(state: HitStop?, now: number): boolean
	return state ~= nil and now < state.endsAt
end

-- FOV punch and flashes ------------------------------------------------------------------------

--- FOV offset in degrees `elapsed` seconds into a punch: linear out over `attack`, eased back over
--- `release`, exactly 0 before and after.
function JuiceMath.fovPunch(
	elapsed: number,
	amount: number,
	attack: number,
	release: number
): number
	if elapsed < 0 or elapsed >= attack + release then
		return 0
	end
	if elapsed < attack then
		return amount * elapsed / attack
	end
	local k = (elapsed - attack) / release
	return amount * (1 - k) * (1 - k)
end

--- Rate limit for bright flashes (WCAG 2.3.1: at most 3 a second). Returns whether this flash may
--- play and the pruned list of recent flash times to keep (append `now` yourself if allowed).
function JuiceMath.flashAllowed(
	recent: { number },
	now: number,
	maxPerSecond: number
): (boolean, { number })
	local kept = {}
	for _, t in recent do
		if now - t < 1 then
			table.insert(kept, t)
		end
	end
	return #kept < maxPerSecond, kept
end

-- Camera ---------------------------------------------------------------------------------------

--- Frame-rate independent smoothing factor: lerp(current, target, expAlpha(rate, dt)).
--- A fixed per-frame factor (lerp 0.1) feels different at 30 and 144 fps; this does not.
function JuiceMath.expAlpha(rate: number, dt: number): number
	return 1 - math.exp(-rate * math.max(dt, 0))
end

--- One step of a recoil offset returning to zero. The offset is a LAYER on top of the aim, never
--- added into it, and snaps to exactly 0 below `epsilon`, so the view comes back with no drift.
function JuiceMath.recoilStep(
	offset: number,
	dt: number,
	returnRate: number,
	epsilon: number
): number
	local v = offset * math.exp(-returnRate * math.max(dt, 0))
	if math.abs(v) < epsilon then
		return 0
	end
	return v
end

--- Radial stick deadzone, rescaled so output starts at 0 at the deadzone edge and caps at 1.
--- Per-axis clamping cuts a square hole and snaps diagonals to the axes; this does not.
function JuiceMath.radialDeadzone(x: number, y: number, deadzone: number): (number, number)
	local m = math.sqrt(x * x + y * y)
	if m <= deadzone or m ~= m then
		return 0, 0
	end
	local scaled = math.min(1, (m - deadzone) / (1 - deadzone))
	return x / m * scaled, y / m * scaled
end

--- Pick a lock-on target: inside the cone and range, lowest blend of angle (mostly) and distance.
--- `angle` is degrees from the camera's look direction. Returns the index or nil.
function JuiceMath.pickLockTarget(
	candidates: { LockCandidate },
	maxAngle: number,
	maxDistance: number
): number?
	local best: number? = nil
	local bestScore = math.huge
	for i, c in candidates do
		if c.angle <= maxAngle and c.distance <= maxDistance then
			local score = c.angle / maxAngle + 0.5 * c.distance / maxDistance
			if score < bestScore then
				best, bestScore = i, score
			end
		end
	end
	return best
end

-- Player options -------------------------------------------------------------------------------

--- Sanitise the player's feel settings (raw attribute values; anything may arrive). Reduce motion
--- turns shake AND camera motion (FOV punch) off; flashes are their own switch.
function JuiceMath.options(
	rawShake: unknown,
	rawFlashes: unknown,
	rawReduceMotion: unknown
): FeelOptions
	local shake = 1
	if typeof(rawShake) == "number" and isFinite(rawShake) then
		shake = math.clamp(rawShake, 0, 1)
	end
	local reduce = rawReduceMotion == true
	return {
		shake = if reduce then 0 else shake,
		flashes = rawFlashes ~= false,
		motion = if reduce then 0 else 1,
	}
end

return JuiceMath
